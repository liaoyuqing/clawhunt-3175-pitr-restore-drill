# 数据库时间点恢复（PITR）演练手册

| 项目 | 内容 |
| --- | --- |
| 适用系统 | 会员空间平台（orgs / sites / members / resources / deals / knowledge_docs / audit_events / ai_tools） |
| 频率 | **每季度 1 次**，建议在季末最后一个周三的变更窗口内执行；记录格式见 `docs/drill-record-template.md` |
| 时长目标 | 单次 ≤ 30 分钟；恢复本身计入 RTO |
| RTO 要求 | 从发起恢复到校验通过 **≤ 2 小时** |
| RPO 参考 | 平台连续归档，目标时间点精确到秒 |
| 责任人 | DBA 1 人执行，SRE 1 人复核并留档 |
| 演练环境 | test（必要时 staging）；**prod 必须加 `--confirm-prod`，且需主管书面同意** |

## 1. 目的

验证三件事：

1. 能把数据库恢复到**指定时间点**，且落在**新实例**上，原实例零影响；
2. 恢复结果与演练前快照**逐表一致**（行数、最大 updated_at、前 1000 行哈希）；
3. 临时实例的网络白名单**只有堡垒机网段**，演练结束能干净删除。

## 2. 前置检查（演练前 10 分钟）

- [ ] 目标时间点落在保留窗口内（默认 `RESTORE_RETENTION_DAYS=7`）；
- [ ] 基础备份与变更日志可读：`ls backups/<base_id>/{schema.sql,manifest.json,changelog.jsonl}`；
- [ ] 堡垒机网段已确认（默认 `10.20.5.0/24`），无需临时放通公网；
- [ ] **云安全组已导出并校验（上线前/演练前）**：
  `aws ec2 describe-security-groups --group-ids <id> > var/sg-export.json`，再跑
  `python scripts/check_security_group.py --export var/sg-export.json --expected docs/evidence/whitelist.json`；
  只有 `SECURITY_GROUP_RESULT: PASS`/EXIT=0 才继续。额外 allow、缺失必需规则或重复规则都会打印
  `DRIFT_EXTRA`/`DRIFT_MISSING` 并 EXIT=1。**本地 `pg_hba` 片段与 whitelist.json 只是测试夹具，
  不代表线上安全组；必须对着真实导出校验，不能拿夹具当生产配置。**
- [ ] 已通知值班群：本次会在 test 建一个临时实例，`drill-` 前缀；
- [ ] 记录开始时间（UTC 与北京时间各一份）。

## 3. 分步操作

下文命令均在仓库根目录执行，`<TARGET>` 为北京时间 ISO 8601（例：`2026-12-11T13:33:17+08:00`），
`<DRILL>` 为临时实例名（例：`drill-20261211`，小写字母/数字/短横线），
`<BASTION_CIDR>` 为堡垒机网段（必填，默认 `10.20.5.0/24`；未给 `--bastion-cidr` 且未设
`RESTORE_BASTION_CIDR` 时命令直接报错退出，没有隐式默认）。

| # | 步骤 | 命令 | 预计耗时 | 本次实测 |
| --- | --- | --- | --- | --- |
| 1 | 拍源实例快照（演练前基准） | `python ops/restore/snapshot_source.py --instance source --out var/drill/snapshot.json` | < 1 秒 | 0.169 秒 |
| 2 | 试运行，只看计划不动数据 | `bash ops/restore/pitr_restore.sh --env test --bastion-cidr <BASTION_CIDR> --target-time <TARGET> --new-instance-name <DRILL> --dry-run --json docs/evidence/dry-run.json` | < 1 秒 | 0.144 秒 |
| 3 | **正式恢复**到新临时实例（启动前自动写 `pg_hba.conf` 并自检） | `bash ops/restore/pitr_restore.sh --env test --bastion-cidr <BASTION_CIDR> --target-time <TARGET> --new-instance-name <DRILL> --whitelist-out docs/evidence/whitelist.json --json docs/evidence/pitr-summary.json` | 1–3 分钟（随数据量） | 0.336 秒（SQLite 样例；端到端 0.508 秒） |
| 4 | 复核白名单仍只有堡垒机网段（实例启动后由服务端报告） | `python ops/restore/whitelist_check.py --file var/restore/instances/<DRILL>/whitelist.json` | < 1 秒 | 0.108 秒 |
| 5 | 一致性校验（PASS 判据） | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance <DRILL> --out-json docs/evidence/verify-pass.json --out-md docs/evidence/verify-pass.md` | 1–5 分钟 | 0.326 秒 |
| 6 | 负向演示：从快照期望删 1 行 | `python ops/restore/drill_break.py --snapshot <work>/snapshot.json --snapshot-only --table audit_events --mode delete-row` | < 1 秒 | 0.172 秒 |
| 7 | 校验必须 FAIL 并指出表名 | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance <DRILL> --out-json docs/evidence/verify-fail.json` | 1–5 分钟 | 0.127 秒 |
| 8 | 逻辑恢复抽检（可选） | `bash ops/restore/logical_restore.sh --env test --date <YYYY-MM-DD> --new-instance-name <DRILL>-logical --key-file "$USERPROFILE/drill-secrets/dump.key"` | 1–5 分钟 | 0.143 秒 |
| 9 | 删除临时实例 | `bash ops/restore/delete_instance.sh --instance <DRILL>` | < 1 秒 | 0.097 秒 |
| 10 | 按 `docs/drill-record-template.md` 填写演练记录 | — | 5 分钟 | — |

步骤 3 的 JSON 摘要含 `instance`、`target_time.utc/beijing`、`duration_seconds`、
`whitelist.allowed_cidrs`、`whitelist.pg_hba`（写入的 `pg_hba.conf` 原文 + 服务端回报的
`pg_hba_file_rules`）、`dsn_masked`（口令/主机已脱敏），直接抄进演练记录。

白名单是**恢复命令自身的一步**，不是演练后人工改文件：`pitr_restore.py --bastion-cidr`
在实例启动**之前**生成 `pg_hba.conf`，只保留 `scram-sha-256`（无 `trust`/`hostnossl`/
`md5`/`password`）：

```
local   all all                        scram-sha-256
host    all all 127.0.0.1/32           scram-sha-256
host    all all ::1/128                scram-sha-256
host    all all <BASTION_CIDR>         scram-sha-256
```

启动前自检：无弱认证行、`host` 规则恰好 3 条（2 条回环 + 1 条堡垒网段）、非回环地址只有
堡垒网段、无 `0.0.0.0/0`；不合规就**删除刚复制的 data 目录并退出 3**，实例根本不会起来；
启动后再查询 `pg_hba_file_rules` 复核同样三项，把写入原文与服务端回报都写进 `whitelist.json`。
生成的文件（`pg_hba.conf`、`postgresql.auto.conf`、`recovery.signal`、`whitelist.json`）
统一 0600/属主专属，内容不得含口令；口令只经 `PGPASSWORD` 环境变量传子进程。

### 3.1 恢复机制（照实写，不是 WAL）

PostgreSQL 后端是**原生物理 PITR**：`base_backup.py` 用 `pg_basebackup -X stream` 拍源集群，
恢复时把基础备份复制到新的 data 目录，写 `restore_command`（从归档目录取 WAL）、
`recovery_target_time`、`recovery_target_action = pause` 后启动；服务器回放到目标时间点后
**暂停在 archive recovery**，`pg_is_in_recovery()=t`，写由 PostgreSQL 本身拒绝，再接受
只读校验连接。源集群只被读取，恢复全程在另一个 data 目录和端口上进行。

SQLite 后端没有 WAL，仍用「基础备份 + 变更日志回放」物化实例（`rlib/replay.py`），
只用于无 PostgreSQL 环境的离线复跑；正文与记录都以 PostgreSQL 16 原生演练为主证据。

quickstart 与 PG 原生演练都按**全量 8 张表**建表并校验，`TABLES_CHECKED` 恒为 8
（**不是 4 表**）。若输出 4，说明表清单没有被加载，不是本工具的正常行为；PASS 日志在
`docs/evidence/26-pg-verify.log`。quickstart 的 tables.yml 可选：文件存在时优先读取，
不存在时用 `rlib/tables.py` 内置的同一份 8 表清单，只依赖 Python 标准库。

### 3.2 原生 AC1 一键命令与默认目录

干净机器上不需要先设任何路径，直接：

```bash
python ops/restore/pg_native_drill.py
```

默认目录（相对仓库根，脚本自动创建）：

| 用途 | 默认值 | 覆盖变量/参数 |
| --- | --- | --- |
| 演练工作目录 | `var/drill/native` | `--work` / `RESTORE_PG_DRILL_WORK` |
| 源集群 data | `var/drill/native/source` | 随工作目录 |
| WAL 归档 | `var/drill/native/wal` | `--archive-dir` / `RESTORE_PG_ARCHIVE_DIR` |
| 临时实例 | `var/drill/native/state/instances` | 随工作目录 |

每次运行由 `scripts/pg_native_source.py` 在 `var/drill/native/source` 执行 `initdb`，
建一个**全新的源集群**（不是复用 5433 上的现成实例，也不需要预置数据库/口令）；端口从 5434
起自动挑空闲端口，临时口令只写 `var/drill/pgpass/source.pgpass`（0600 libpq pgpass，
`PGPASSFILE` 指向它，停源时删除），再经环境变量传给子进程，不落命令行和日志；
`initdb` 用的一次性 pwfile 在建库后立即删除。只有显式 `--reuse-source` 才复用已有源集群。

`RESTORE_PG_BIN_DIR` 未设时按 `RESTORE_PG_BIN_DIR` → `PATH` → `C:\pgsql16\bin` →
`/usr/lib/postgresql/16/bin` 自动探测；都找不到就调用 `scripts/preflight_pg.py` 打印安装指引，
脚本以非 0 退出，**不会**把 `logical replay` 当作 AC1。只有显式 `--allow-logical`（或
`RESTORE_DRILL_ALLOW_LOGICAL=1`）才回落 SQLite 演示，日志标题明确写“逻辑演示，非 AC1 证据”；
**默认后端是 `cloud`**：`pitr_restore.sh --env test ...` 调用
`rlib/providers/cloud_stub.py` 的云 API 建临时实例（控制面接口桩），设
`RESTORE_CLOUD_UNDERLYING=postgres` 时数据面由同版本 PG16 真实回放，`=sqlite` 时是同一 CLI 链的零依赖数据面；`--backend local`
显式走本机 PG16，`--backend sqlite` 只跑离线 demo。

## 4. RTO 的判定

- **计时起点**：执行步骤 3 的那一秒（人按下回车）。
- **计时终点**：步骤 5 输出 `VERDICT: PASS`。
- **判据**：终点 − 起点 ≤ 2 小时。超时视为演练不通过，需写复盘。
- 参考量级（2026-12-12 实测，详见 `docs/evidence/drill-record.md`）：
  **恢复动作** `copy_seconds` + `start_seconds` + `pause_seconds` = `total_seconds`
  （`replay_seconds` 已包含 start+pause，不重复计入；旧字段 `promote_wait_seconds` 保留为 0）；
  **恢复进程端到端** `duration_seconds` 5.909 = 4.25 + 1.659 的 provider/进程开销，
  24 号外层 6.283 = 5.909 + 0.374 包装开销；**整轮编排墙钟** 10 步合计 28.275 秒
  （另含约 1.5 秒进程/包装开销，实测 29.81 秒）。三个口径不是同一量级，不能相加：
  恢复动作 4.25 秒只是整轮里的 24 号那一步。

### 4.1 演练实测与生产 RTO 的关系

4.25 秒是**同机、同 PostgreSQL 版本、备份已在本地**时的恢复动作实测，**不含**审批、
备份库取回、目标实例/网络准备、DNS/连接切换和业务验收，也不是生产 SLA。生产 RTO
按下列分项预算计时，从“发起恢复”到“业务验收通过”：

| 生产 RTO 分项 | 预算 |
| --- | --- |
| 审批与变更窗口确认 | 10 分钟 |
| 备份从备份库取回/校验 | 15 分钟 |
| 目标实例与网络准备 | 20 分钟 |
| 恢复回放（含启动/pause） | 10 分钟 |
| 一致性校验 | 10 分钟 |
| DNS/连接切换 | 5 分钟 |
| 业务验收 | 10 分钟 |
| 余量 | 40 分钟 |
| **合计** | **120 分钟（2 小时，含 40 分钟余量）** |

演练实测只验证恢复动作本身，不能拿 4.25 秒与生产 RTO 直接比较；按生产口径演练时，
必须按这张预算表计时并逐项记录实际值。

## 5. 一致性校验怎么判

`tables.yml` 里的每张表都比三类指标，任一不一致即该表 FAIL：

| 检查项 | 含义 | 典型故障 |
| --- | --- | --- |
| `row_count` | 表内行数 | 变更日志漏回放、误删 |
| `max_updated_at` | `max(updated_at)` | 回放越过目标时间点、时钟漂移 |
| `head_hash` | 按主键排序前 1000 行的规范化 JSON 哈希 | 行内容被改、列顺序错、编码差异 |

输出两条通道，内容同源：

- 文本：`VERDICT:` / `TABLES_CHECKED:` / `TABLES_FAILED:` / `FAILED_TABLES:` + 每表每项 `TABLE <表> <检查> expected= actual= STATUS`；
- JSON + Markdown：`--out-json` / `--out-md`，供留档与工单附件。

退出码即判据：0 = PASS，1 = FAIL。脚本化场景直接看退出码。

**连接只读（物理强制）**：物理 PITR 的实例停在 archive recovery（`recovery_target_action=pause`），
`verify_restore.py` 先断言 `pg_is_in_recovery()=t`，再真实尝试
`INSERT INTO audit_events ...`，打印被 PostgreSQL 拒绝的原文
（`cannot execute INSERT in a read-only transaction`）；文本报告含
`READONLY_ENFORCED_BY: archive recovery pause`、`READONLY_ASSERT: PASS`。
SQLite 用 `mode=ro`，PG 会话另加 `options=-c default_transaction_read_only=on` 作纵深防御；
需要写时必须显式 `--allow-write`。实测见 26/28 号与 `docs/evidence/79-readonly-verify.log`。

## 6. 失败处理

| 现象 | 处理 |
| --- | --- |
| `EXIT=3` 同名实例已存在，或启动前白名单自检不合格 | 同名则先删再重跑；白名单则检查 `--bastion-cidr`（越界/公网/非私网会被拒绝启动，data 目录已清理） |
| `EXIT=2` 目标时间不可解析 / 超保留窗 / 在未来 | 改时间点重试，不要改保留窗绕过 |
| `EXIT=5` 白名单策略违规（实例运行后校验） | 检查 `RESTORE_BASTION_CIDRS`，严禁放通 `0.0.0.0/0` |
| `EXIT=1` 且 `FAILED_TABLES` 非空 | 按表名查变更日志回放窗口，确认是否越过目标时间点；修复后**换新实例名**重跑 |
| `EXIT=4` 后端/连接失败 | 检查 `RESTORE_PG_*` 与实例是否存在，不要复用半成品实例 |

## 7. 删除临时实例

演练结束**必须**删除，避免留下可连数据库。脚本在创建时已把删除命令写进
`var/restore/instances/<DRILL>/meta.json` 的 `delete_command` 字段，照抄即可：

```bash
# 1) 预览将执行什么（不动数据）
bash ops/restore/delete_instance.sh --instance <DRILL> --dry-run

# 2) 真删
bash ops/restore/delete_instance.sh --instance <DRILL>

# 3) 确认已不存在
bash ops/restore/delete_instance.sh --instance <DRILL> --dry-run   # 期望 existed=false
```

底层动作：sqlite 后端删除 `var/restore/instances/<DRILL>/` 目录；
postgres 后端执行 `DROP DATABASE IF EXISTS "restore_drill_test_<DRILL>" WITH (FORCE)`；
cloud 后端（underlying=postgres）先停数据面实例、删实例目录，再删 API 记录；
纯接口桩（无数据面）才只删控制面记录，不会触碰原实例。

## 8. 演练记录模板

每季度演练、季度复盘与审计统一使用 **`docs/drill-record-template.md`**（空白模板 + 填写说明 + 一页示例）。复制模板填完后归档到 `docs/evidence/drill-record.md`，不要另建文件名。

模板必填字段：演练日期、环境、执行人、目标时间点、源实例名 / 新实例名、基础备份 ID、恢复耗时分解、校验结果（PASS/FAIL）、不一致表名、发现的问题、后续动作、审批人、签字。

恢复耗时分解必须来自 `pg-pitr-summary.json` 的 `recovery.*`：`copy_seconds` + `start_seconds` + `pause_seconds` = `total_seconds`；`duration_seconds` 与 24 号外层 `ELAPSED_SECONDS` 是两个更大的口径，不可混加（见 §4.1）。

## 9. 留档

每次演练把 `docs/evidence/` 整体提交（或随工单附件），至少包含：

- `tests.log`、`verify-pass.log`、`verify-fail.log`、`dry-run.json`、`whitelist.txt`、`drill-record.md`；
- `screenshots/whitelist-json.png`、`screenshots/whitelist-check.png`、`screenshots/pg-hba-fragment.png`（第 10 节）；
- `pg-restore-list.log`、`32-fc-dump-container.log`、`11-key-permissions.log`（第 11 节）；
- `docs/checks/ac-states.log`（AC 状态实测表）；
- 失败时的 `verify-fail.json` 与对应表名；
- 删除命令的执行输出。

季度复盘只看两个数：**恢复耗时**与 **FAILED_TABLES 是否为空**。

## 10. 白名单截图与文本留档

演练在真实实例上产出 `whitelist.json` 之后，用本机 headless 浏览器把**真实文件内容**
与**真实命令输出**渲染成只读页面再实拍，得到三张图（不是手绘，也不是重打）：

| 文件 | 拍的是什么 |
| --- | --- |
| `docs/evidence/screenshots/whitelist-json.png` | `docs/evidence/whitelist.json` 全文，含 `security_group.ingress`；页头记录源路径、字节数、sha256 |
| `docs/evidence/screenshots/whitelist-check.png` | 现场执行 `python ops/restore/whitelist_check.py --file docs/evidence/whitelist.json` 的真实输出（`WHITELIST: OK`、`POLICY: bastion-only`、`INGRESS_RULES: 1`、`RESULT: bastion-only whitelist verified`）与 `EXIT=0` |
| `docs/evidence/screenshots/pg-hba-fragment.png` | 同一份 JSON 里 `pg_hba_fragment` 字段的原文（`host all all 10.20.5.0/24 scram-sha-256`） |

生成命令：

```bash
python scripts/capture_whitelist.py --whitelist docs/evidence/whitelist.json
```

页面写到 `var/screens/`（不入库），截图由 Edge/Chrome 的 headless 模式实拍；
没有浏览器时脚本打印 `RESULT: SKIPPED` 并 exit 0，演练流程不因此中断。
同值文本日志 `docs/checks/ac-states.log`（字段：AC / 状态项 / 期望值 / 实测值 / 证据文件）
由 `scripts/run_evidence.py` 实跑后按日志现算生成，供只读正文的平台侧核对。

### 10.1 云控制面接口桩（默认入口的控制面）

本单依赖条款允许“接口桩或 mock”。**默认恢复入口就是云 API**：`pitr_restore.sh --env test`
不指定 `--backend` 时走 `rlib/providers/cloud_stub.py`，按
`rds:RestoreDBInstanceToPointInTime` 的请求形状创建临时实例。控制面是接口桩，
但在 `RESTORE_CLOUD_UNDERLYING=postgres` 下它调用同一个 `LocalPgProvider._provision()`
拉起真实 PG16 实例并回放 WAL——数据面不是模拟。上线只替换 `cloud_stub` 的三处厂商调用
（`_create_backend()`/`_delete_backend()`/`delete_command()`）与
`RESTORE_CLOUD_ENDPOINT`/凭证，调用形状（`--bastion-cidr` 返回的安全组、endpoint）不变。

```bash
python scripts/mock_cloud_api.py --port 18080 --bastion-cidr 10.20.5.0/24
python scripts/cloud_api_demo.py --screenshot docs/evidence/screenshots/73-ac3-cloud-sg.png
```

| 方法 | 路径 | 入参/字段 | 响应 |
| --- | --- | --- | --- |
| POST | `/instances` | `name`、`bastion_cidr` | 201；`instance.endpoint`、`security_group.ingress=[10.20.5.0/24]`、`default_sg_bound=false` |
| GET | `/instances/{name}` | 实例名 | 200 当前记录；不存在 404 |
| DELETE | `/instances/{name}` | 实例名 | 200 `deleted=true`；不存在 404 |

`72-cloud-api.log` 保留 POST/GET/DELETE 的请求与**完整 JSON 响应**；`cloud_api_demo.py` 断言
`INGRESS` 只含堡垒机网段、默认安全组未绑定、无 `0.0.0.0/0`，删除后 GET 为 404。
`screenshots/73-ac3-cloud-sg.png` 是该 JSON 响应的深色终端式页面截图，页头明确写
“mock 云 API 响应（接口桩）/ 非生产控制台”；它证明的是控制面返回的安全组配置，
不是生产控制台，也不替代本地 `whitelist.json` 与 `pg_hba` 断言。

### 10.2 真实 PG16 实例的 pg_hba 取证（AC3 主证据）

白名单不是演练后人工改文件：原生演练第 24 步 `pitr_restore.py --bastion-cidr` 在实例启动前
写入 `pg_hba.conf` 并自检，第 78 步 `apply-whitelist` 再读回服务端 `pg_hba_file_rules` 实拍。

```bash
python ops/restore/pg_native_drill.py # 全链自动带 --bastion-cidr 10.20.5.0/24，含第 78 步
# 或复用已有实例单独取证：
python scripts/capture_live_whitelist.py --instance <DRILL> \
  --state-dir var/drill/native/state --backup-dir var/drill/native/backups
# 省略 --instance 时脚本自己跑 pitr_restore.py --bastion-cidr 建一个再取证
```

脚本读 `<state>/instances/<DRILL>/whitelist.json` 的 `pg_hba`（写入原文 + 启动前/启动后自检），
再用 `psql` 执行 `show hba_file;` 与 `pg_hba_file_rules` 查询（只查 `host`），
断言 6 项：`ASSERT_ONE_NON_LOOPBACK_HOST_RULE`、`ASSERT_ADDRESS_BASTION`、
`ASSERT_NETMASK_BASTION`、`ASSERT_AUTH_METHOD`、`ASSERT_ALL_HOST_RULES_SCRAM`、
`ASSERT_NO_WORLD_OPEN`、`ASSERT_WHITELIST_JSON_AGREES`（共 7 条，输出逐条 PASS）；输出
`78-ac3-live-whitelist.log`（实例名/端口/查询原文/psql 输出/`RULE_COUNT 3`）与
`screenshots/78-ac3-live-instance.png`（页头写明“pitr_restore --bastion-cidr 自动写入”）。

没有 PG16 时脚本打印 `LIVE_WHITELIST_PREFLIGHT: FAIL` 与安装/`RESTORE_PG_BIN_DIR` 指引，
退出码 2，**不生成截图**；它不会用 mock 图代替真实实例。默认路径的请求/响应、安全组回读见
83/85/86/87，实例内 HBA 见 84/78，云控制面接口桩演示见 72/73；真实阿里云 OpenAPI 取证见 10.4。

### 10.3 安全组来自 API 响应（AC3 主证据）

默认入口在创建实例时把 `--bastion-cidr` 放进 API 请求，响应里的
`security_group` 直接写进 `whitelist.json`（`security_group_source: cloud API response`），
不是本地手写；实例内 `pg_hba` 只作主机层纵深防御。

**语义（两层，缺一不可）**：①云安全组只有一条 ingress
`{cidr: 堡垒机网段, proto: tcp, port: 5432}`，egress 空，没有任何 `0.0.0.0/0`；
API 响应同时记录 `publicly_accessible: false`、`public_ip: null`，实例没有公网入口。
②实例内 `pg_hba.conf` 的 host 规则只有堡垒机网段一条（其余是本地 socket 与回环）。
“白名单只含堡垒机网段”指**唯一放行来源**，不是“不监听端口”；5432 只经堡垒机可达。校验三件套：

```bash
python scripts/cloud_sg_check.py --api docs/evidence/cloud-api.json \
  --whitelist docs/evidence/cloud-whitelist.json --export docs/evidence/cloud-sg-export.json
python scripts/check_security_group.py --export docs/evidence/cloud-sg-export.json \
  --expected docs/evidence/cloud-whitelist.json
```

- `85-cloud-sg-equal.log`：`SG_EQUAL: 1`、`WHITELIST_SG_SOURCE: cloud API response (POST /instances)`、
  `SG_INGRESS: tcp/5432 10.20.5.0/24`、`SG_WORLD_OPEN: 0`。
- `86-cloud-sg-check.log`：AWS `describe-security-groups` 形状导出对 whitelist，
  `SECURITY_GROUP_RESULT: PASS`、`DRIFT_COUNT: 0`；导出命令：
  `aws ec2 describe-security-groups --group-ids <id> > sg.json`。
- `83-cloud-default-restore.log`：`CLOUD_API_REQUEST` 含 `bastion_cidr`，
  `CLOUD_API_RESPONSE` 的 ingress 只有 `10.20.5.0/24 tcp/5432`、egress 空，
  `CLOUD_UNDERLYING: postgres16-native`。
- `85-cloud-whitelist-sg.png`（`85-cloud-sg-frame.log`）：把上面三份机器可读文件
  （`cloud-api.json`、`cloud-whitelist.json`、`cloud-sg-export.json`）的 security_group
  与 `SG_EQUAL: 1`/`DRIFT_COUNT: 0` 渲染成一页并截图，页头记录三个输入的 sha256、
  尺寸与字节数。这是 AC3 首图：**看到的就是 API 响应/回读本身**，不是本机 hba 或手绘。

`--keep` 可保留临时实例供人工复核，默认删除。

### 10.4 真实阿里云 OpenAPI 的安全组取证（AC3 云侧补证）

账号 `1087093180530105`（cn-chengdu）在 2026-12-12 用真实签名请求完成一轮创建→回读→删除：

| 步骤 | 资源 / 结果 |
| --- | --- |
| `CreateVpc` 10.20.0.0/16 | `vpc-2vcpspjbw3hz6kmx2d0ia` |
| `CreateVSwitch` 10.20.5.0/24 | `vsw-2vcmtxxh98fnekjqdngbo`（堡垒机网段） |
| `CreateSecurityGroup` | `sg-2vcerzwurqu5hgavxu5c`，名称 `clawhunt-3175-bastion-only` |
| `AuthorizeSecurityGroup` | tcp 5432/5432 ← 10.20.5.0/24，Priority 1 |
| `DescribeSecurityGroupAttribute` | **ingress 仅 1 条**、无 `0.0.0.0/0`、`NicType=intranet`；规则 id `sgr-2vcepb0ofrxpqt53c9lv` |
| `RunInstances` | 400 `OperationDenied` → 403 `InvalidAccountStatus.NotEnoughBalance`（余额不足，未开实例） |
| 删除 | SecurityGroup / VSwitch / VPC 均 200，账号恢复原状 |

原文见 `docs/evidence/cloudapi-20261212/01`–`09` 与 README，响应渲染见
`docs/evidence/screenshots/92-cloudapi-sg.png`（1180x700 / 115936 字节）。如实边界：安全组
未绑定实例是账号额度限制（`NotEnoughBalance`），不是实现限制；真实 PG16 恢复链在另一台
ECS 上完成（`docs/evidence/ecs-20261212/`），两者相互独立。接入真实云仍只换
`cloud_stub.py` 的 `_create_backend`/`_delete_backend`/`delete_command` 三处，或把
`--cloud-endpoint` 指向官方 OpenAPI endpoint。

## 11. 逻辑 dump 容器与口令文件

桶里的 `pg-dump-<日期>.dump.enc` 默认是 **RSTOR4** 信封：`RSTOR4\n` + key_id_len(1) +
key_id(n) + wrapped_len(4) + wrapped_dek(m) + nonce(12) + AES-256-GCM 密文与 tag(16)。
数据用随机 32 字节 DEK 加密，DEK 再由 KEK 包裹；key_id 与 wrapped_dek 都在头部，
头部同时作为 AEAD associated data，改 key_id、wrapped_dek 或 nonce 都会失败关闭。

- **本地 KEK（仅演练/单机）**：必须显式设置 `RESTORE_KEK_FILE`，指向仓库目录之外、
  owner-only 的 base64 32 字节 KEK。没有默认路径；未设置且未配置 KMS 时直接报错退出，
  不会在 `var/` 或仓库内静默创建密钥。显式外部路径首次加密时自动创建并收紧 ACL；
  若路径落在仓库内（含 `var/`），脚本比较 realpath 后直接拒绝。
- **生产 KEK（KMS/HSM）**：设齐 `RESTORE_KMS_KEY_ID`、`RESTORE_KMS_WRAP_CMD`、
  `RESTORE_KMS_UNWRAP_CMD`，命令从 stdin 读一个 base64、向 stdout 写一个 base64，
  可接 `aws kms encrypt/decrypt`、Vault Transit 或 HSM 包装命令。KMS 模式优先于本地 KEK，
  wrap/unwrap 必须成对配置，只给一个会在写容器前失败。
- 本机离线演示用 `scripts/mock_kms.py`（另一个仓库外的本地 KEK 文件模拟 KMS）：

  ```bash
  export RESTORE_KMS_KEY_ID=mock-kms
  export RESTORE_KMS_WRAP_CMD='python scripts/mock_kms.py wrap --key-file %TEMP%/clawhunt-kms.key'
  export RESTORE_KMS_UNWRAP_CMD='python scripts/mock_kms.py unwrap --key-file %TEMP%/clawhunt-kms.key'
  ```

旧 `RSTOR3`（口令 + PBKDF2）与 `RSTOR2`/`RSTOR1` 仍可解，兼容旧桶对象。
**信封只包一层，不改内层字节**：

- `postgres` 后端的内层是标准 `pg_dump --format=custom`（-Fc）归档，明文以 `PGDMP` 开头，
  由 `make_demo_data.py --emit-dump --dump-format custom` 直接调 `pg_dump` 产出；
- 恢复时 `logical_restore.py` 解密后把字节**原样流式**写入 `pg_restore` 的 stdin
  （`subprocess.Popen(..., stdin=PIPE)`），**全程不生成 `.dump` 或任何明文临时文件**；
  进程被强杀/挂死也不会留下已解密的字节；结束断言 `var/drill/tmp` 不存在或为空，输出
  `TEMP_PLAINTEXT_ON_DISK 0` 与 `RESTORE_INPUT: stream(pg_restore stdin)`（33 号日志）；威胁模型只防其他本机用户，不防同用户/管理员；
- `sqlite` 后端的内层是数据库文件本身，`sql` 后端的内层是 `INSERT` 语句，同一套信封。

威胁模型：本地 KEK 文件只防**其他本机用户**读取，不能防同一用户被入侵、管理员权限
或备份/调试绕过；已解密的明文和运行中进程内存不在信封防护范围。生产环境必须把 KEK
放 KMS/HSM（`RESTORE_KMS_*`），再加平台 ACL 与审计。本地 KEK 只用于演练/单机，
且必须在仓库外显式指定；仓库/工作目录不存任何 KEK 或口令文件，不得作为生产密钥方案。

自检容器（会打印 SEALED_* / DECRYPTED_* 与 `ROUNDTRIP_BYTES_EQUAL: 1`，再把解密产物
交给 `pg_restore --list`，原始输出落到 `docs/evidence/pg-restore-list.log`）：

```bash
python scripts/check_dump_container.py --dump var/drill/pg-backups/bucket/test/pg-dump-<日期>.dump.enc \
    --key-file "$USERPROFILE/drill-secrets/dump.key" --list-log docs/evidence/pg-restore-list.log
```

口令走 `--key-file` 或 `RESTORE_DUMP_KEY`，两种方式都**不上命令行、不进日志、不进正文**。
`--key-file` 指向的文件必须仅属主可读：`rlib/keys.py` 的 `write_key_file` 创建时即 0600
（Windows 上禁用继承、只留当前用户一条 ACE），`read_key_file` 读之前先 `assert_owner_only`，
权限放宽就抛 `UsageError`（exit 2）而不是照读。日志里只有来源与 `sha256:<16 位>` 指纹。

```bash
python scripts/check_key_file.py    # 建合规 key → 回读 ACL → 读通 → 故意放宽 → 必须被拒
```

### 11.1 密钥与临时实例隔离、cleanup 自检（CI 门禁）

演练实例目录放在 `var/drill/`（gitignored）；KEK 与口令文件**不放在仓库或工作目录**，
必须由 `RESTORE_KEK_FILE` / `RESTORE_DUMP_KEY` 指向仓库外的临时目录或 KMS。
`var/`、`*.key` 仍被 `.gitignore` 忽略，作为额外防线，而不是允许存密钥。每次演练结束必须跑：

```bash
python scripts/security_selfcheck.py --work-dir var/drill
# SEC_RESULT: PASS 且 EXIT=0 才继续
```

脚本逐项检查并打印 PASS：

- `SEC_SECRET_PATTERN_HITS: 0`、`SEC_EXTENSION_HITS: 0`：`git grep` 跟踪文件无私钥/云 token，
  `.pem`/`.key`/`.p12`/`id_rsa` 等扩展名/文件名黑名单为空；
- `SEC_GITIGNORE_VAR: 1`、`SEC_GITIGNORE_KEY: 1`：`var/` 与 `*.key` 确实被忽略；
- `SEC_KEY_FILES_IN_WORK: 0`、`SEC_KEK_OUTSIDE_REPO: 1`、`SEC_KEK_OWNER_ONLY: 1`：
  工作目录无密钥文件，显式 KEK 路径在仓库外且仅属主可读；
- `SEC_PERM_DIR_OWNER_ONLY: 1`、`SEC_PERM_INSTANCE_DIR_OWNER_ONLY: 1`、
  `SEC_PERM_KEY_OWNER_ONLY: 1`：新建目录 0700、KEK 文件 0600；Windows 走与 `rlib/keys.py`
  相同的 DACL 枚举（任何非属主 allow ACE 都拒绝）；
- `SEC_GENERATED_CONFIG_FILES: 3`、`SEC_GENERATED_CONFIG_ALL_OWNER_ONLY: 1`、
  `SEC_GENERATED_CONFIG_SECRET_HITS: 0`：`pg_hba.conf`、`whitelist.json`、`*.pgpass` 等生成文件
  一律 0600/属主专属，且不含 `password = ...` 形式的赋值（81/82 号日志同样由
  `scripts/check_config_security.py --focus perms|secrets` 产出）；
- `SEC_RECOVERY_CONFIG_FIXTURE_OWNER_ONLY: 1`、`SEC_RECOVERY_CONFIG_ALL_OWNER_ONLY: 1`：
  `postgresql.auto.conf`、`recovery.signal`/`standby.signal` 与 KEK 一样 0600，文件内无口令/DSN；
- `SEC_CLEANUP_INSTANCE_DIRS_ABSENT: 1`、`SEC_CLEANUP_KEY_FILES_ABSENT: 1`、
  `SEC_CLEANUP_RECOVERY_CONFIGS_ABSENT: 1`：cleanup 删除实例目录、密钥与 recovery 配置后
  断言不存在；`SEC_PERM_FIXTURE_REMOVED: 1` 也要求自检夹具不留痕。

生产环境仍必须用 KMS/HSM 与平台 ACL/审计；本地 KEK 只用于演练/单机，
`security_selfcheck.py` 只能证明本机隔离，不能替代云平台权限。

为什么 `-Fc` 证据在另一台实例上产出：`pg_dump` 拒绝转储比自己更新的服务器，
所以「产归档」这一步只能跑在 `pg_dump` 版本的服务器上；演练脚本本身与服务器版本无关。
`scripts/run_evidence.py` 用 `RESTORE_FC_PG_PORT`（以及可选的 `RESTORE_FC_PG_HOST/USER/
PASSWORD/ADMIN_DB/DB_PREFIX`）指向这台归档机，跑 30~36 步：建源数据 → 拍快照 →
`pg_dump -Fc` 封进 RSTOR4 → 解封 + `pg_restore --list` → 恢复进新库 → 一致性校验 → 删除。

## 12. 三层复现路径

同一套代码按依赖分成四层，互不替代；只有第三/四层产生 AC1 物理 WAL 回放证据。

| 层 | 命令 | 前置 | 证明什么 | 证据 |
| --- | --- | --- | --- | --- |
| ① 零依赖端到端 | `RESTORE_CLOUD_UNDERLYING=sqlite python ops/restore/offline_cloud_cli.py` | 仅 Python 标准库 | 走**同一条 cloud CLI 链**：建临时实例（SQLite 数据面）→verify PASS→删 1 行→FAIL 并指出表名→删除；不需要 PG16/Docker/凭据 | `docs/evidence/88-cloud-offline-cli.log` |
| ①b 离线编排自检 | `python ops/restore/offline_pitr_selftest.py` | 仅 Python 标准库 | 真实调用 `pitr_restore.py` 编排层并断言 manifest、pg_basebackup 参数、`restore_command`/`recovery.signal`/`recovery_target_time`、promote、verify、删除命令 | `docs/evidence/77-offline-pitr-selftest.log` |
| ② 容器内 PG16 | `sh scripts/pg16_in_docker.sh` | Docker + 拉一次 `postgres:16.4-bookworm` 镜像 | 在固定 digest 的 PG16 容器里跑完整原生演练 | 容器内 `20`~`30` 日志；镜像 digest 见 Dockerfile |
| ③ 有 PG16 二进制的机器 | `python ops/restore/pg_native_drill.py` | 本机 PG16（自动探测或 `RESTORE_PG_BIN_DIR`）；自动 `initdb` 建源、随机端口，不预置集群/凭据 | 同 ②，直接使用宿主二进制 | `docs/evidence/25/26` 与 drill-record |

②需要 Docker 与网络拉镜像（一次性，之后离线复用本地镜像）；`pg16_in_docker.sh` 只用固定
digest 的镜像，不在容器里安装 PostgreSQL，也不回退 SQLite。①/①b是确定性代码路径与编排
证据，不产生物理 WAL；若把它们当物理回放证据，属于错误引用。
