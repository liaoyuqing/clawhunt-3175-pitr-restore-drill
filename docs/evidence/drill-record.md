# 时间点恢复演练记录（test 环境）

本文件由 `ops/restore/pg_native_drill.py` 与 `scripts/run_evidence.py` 的真实执行输出汇总
（`scripts/` 下同名文件是转调薄封装）。**默认入口是云 API**（控制面接口桩 +
真实 PostgreSQL 16 数据面，见下文“默认云 API 路径”）；本机 `pg_native_drill.py` 的
PG16 原生 WAL PITR 记录保留为同一数据面的主机级复核，SQLite 仅作无 PG 环境的离线复跑。
时间均为北京时间。AC3 的安全组来自 API 响应（83/85/86），实例内 pg_hba 取证见 78/84。

## 基本信息（主演练：PostgreSQL 16 原生 PITR）

| 项目 | 值 |
| --- | --- |
| 演练日期 | 2026-12-12 |
| 环境 | test |
| 后端 | PostgreSQL 16.4，物理基础备份 + 归档 WAL 回放 |
| 目标时间点 | 2026-12-12T15:41:19+08:00 |
| 目标时间点（UTC） | 2026-12-12T07:41:19Z |
| 临时实例 | pgdrill-074122（独立 data 目录，initdb 自动建源、端口 5434；pg_hba 由 pitr_restore 在启动前写入） |
| 基础备份 | base-20261212T074111Z（pg_basebackup -X stream） |
| 基础备份耗时/体积 | 7.047 秒 / 49857855 字节 / 1302 个文件（`pg-native-summary.json` 的 `base_backup_seconds`；21 号外层 7.887 秒） |
| 恢复动作分段 | 复制 `copy_seconds` 1.922 + 启动 `start_seconds` 4.938 + 等 promote `promote_wait_seconds` 1.453 = `total_seconds` 8.313 秒；`replay_seconds` 6.391 = 4.938 + 1.453，不重复计入（`pg-pitr-summary.json` 的 `recovery.*`） |
| 恢复耗时（进程端到端） | 10.516 秒 = 24 号外层 `ELAPSED_SECONDS`（= `duration_seconds` 10.209 + 0.307 包装开销）；`duration_seconds` 10.209 = 8.313 + 1.896 的 provider/进程开销（manifest/TOC、provider 记账、Python 启动等；不含 26-pg-verify 的 0.638 秒） |
| RTO 目标 | 不超过 2 小时；这里的 8.313 秒只是**恢复动作**实测（同机、同 PG 版本、备份已在本地），不是生产 RTO |
| 校验结果 | PASS（8/8 张表通过） |
| 白名单 | 仅堡垒机网段 10.20.5.0/24；由 `pitr_restore --bastion-cidr` 在实例启动**前**写入 `pg_hba.conf`（全 scram-sha-256，无 trust/hostnossl）并自检，启动后由服务端 `pg_hba_file_rules` 复核（`24-pg-pitr-restore.log`、`78-ac3-live-whitelist.log`）；生成文件 0600/属主专属且无口令赋值（`81`/`82` 号日志） |
| 失败演示 | 删除 1 行后 FAIL，指出表名 audit_events |

### 恢复分段的可推导字段

下表全部直接取自 `docs/evidence/pg-pitr-summary.json`，不靠人工估算：

| 字段 | 实测值 | 关系 |
| --- | --- | --- |
| `recovery.copy_seconds` | 1.922 | 复制基础备份 |
| `recovery.start_seconds` | 4.938 | 启动新实例到可连 |
| `recovery.promote_wait_seconds` | 1.453 | 等到 promote 完成 |
| `recovery.replay_seconds` | 6.391 | = 4.938 + 1.453 |
| `recovery.total_seconds` | 8.313 | = 1.922 + 4.938 + 1.453 |
| `duration_seconds` | 10.209 | provider 记录的端到端 = 8.313 + 1.896；24 号外层 `ELAPSED_SECONDS=10.516` |

`25-pg-recovery.log` 的 redo/promote 段为 15:41:31.116 到 15:41:32.143，可核对 promote
发生在目标点 15:41:19.843 之后、且只回放到目标点（`recovery stopping before commit ... time
2026-12-12 15:41:20.136915+08`）。三个计时口径见下表，不能相加。

### 三个计时口径（不是同一量级）

| 口径 | 值 | 组成 | 来源 |
| --- | --- | --- | --- |
| ① 编排墙钟（11 步合计） | 42.398 秒（进程外再含 Python/包装开销） | 20 建源 6.795 + 21 基础备份 7.887 + 22 快照 0.721 + 23 漂移 3.348 + 24 恢复 10.516 + 78 白名单取证 6.423 + 26 校验 0.638 + 27 删行 0.599 + 28 FAIL 校验 0.626 + 29 删实例 1.281 + 30 停源 3.564 | 每步日志末行 `ELAPSED_SECONDS=`；同时记在 `pg-native-summary.json` 的 `steps[].elapsed` |
| ② 恢复动作（复制/启动/promote） | 8.313 秒 | `copy_seconds` 1.922 + `start_seconds` 4.938 + `promote_wait_seconds` 1.453（`replay_seconds` 6.391 = 4.938 + 1.453，已含在 start→promote，不重复计） | `pg-pitr-summary.json` 的 `recovery.*` |
| ③ 恢复进程端到端 | 10.516 秒 | ② 8.313 + 1.896 provider/进程开销（manifest/TOC、provider 记账、Python 启动） | 24 号 `DURATION_SECONDS: 10.209`（= 8.313 + 1.896）+ 24 号外层 `ELAPSED_SECONDS=10.516`（= 10.209 + 0.307） |

②③ 都只是 ① 里 24 号那一步的细分；把 42.398 与 8.313 相加没有意义，两者相差一个编排量级。
对外报“整轮演练耗时”用 ①，“恢复动作耗时”用 ②，“恢复进程耗时”用 ③。

### 演练实测与生产 RTO 的关系

`recovery.total_seconds` 8.313 秒 = `copy_seconds` 1.922 + `start_seconds` 4.938 + `promote_wait_seconds` 1.453（`pg-pitr-summary.json` 的 `recovery.*`），三项相加严格等于 8.313；`replay_seconds` 6.391 只是启动到 promote 的区间（25 号），不参与这次加总。`duration_seconds` 10.209 = 8.313 + 1.896 的 provider/进程开销；24 号外层 `ELAPSED_SECONDS` 10.516 = 10.209 + 0.307 包装开销。它**不含**审批、从备份库取回、目标实例/网络准备、DNS/连接切换、业务验收，也不含单独的 0.638 秒一致性校验。生产 RTO ≤2 小时按下列预算表计时，不能拿 8.313 秒直接对比：

| 生产 RTO 分项 | 预算 |
| --- | --- |
| 审批与变更窗口确认 | 10 分钟 |
| 备份从备份库取回/校验 | 15 分钟 |
| 目标实例与网络准备 | 20 分钟 |
| 恢复回放（含启动/promote） | 10 分钟 |
| 一致性校验 | 10 分钟 |
| DNS/连接切换 | 5 分钟 |
| 业务验收 | 10 分钟 |
| 余量 | 40 分钟 |
| **合计** | **120 分钟（2 小时，含 40 分钟余量）** |

演练实测只验证恢复动作本身；按生产口径演练时，必须按这张预算表从“发起恢复”计到“业务验收通过”。

## 执行步骤与耗时（原生演练）

| 步骤 | 命令 | 耗时 | 日志 |
| --- | --- | --- | --- |
| 20-pg-source | `python scripts/pg_native_source.py --work var/drill/native --archive-dir var/drill/native/wal`（不传 --port，initdb 后自动挑 5434；源集群是本次新建，不是预置实例） | 6.795 秒 | docs/evidence/20-pg-source.log |
| 21-pg-base-backup | `python ops/restore/base_backup.py --env test --backup-dir var/drill/native/backups --json docs/evidence/pg-base-backup.json` | 7.887 秒 | docs/evidence/21-pg-base-backup.log |
| 22-pg-snapshot-source | `python ops/restore/snapshot_source.py --instance source --backend postgres --out var/drill/native/snapshot.json --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.721 秒 | docs/evidence/22-pg-snapshot-source.log |
| 23-pg-target-and-drift | `python scripts/pg_native_drift.py --work var/drill/native --port 5434 --archive-dir var/drill/native/wal` | 3.348 秒 | docs/evidence/23-pg-target-and-drift.log |
| 24-pg-pitr-restore | `python ops/restore/pitr_restore.py --env test --backend postgres --bastion-cidr 10.20.5.0/24 --target-time 2026-12-12T15:41:19+08:00 --new-instance-name pgdrill-074122 --whitelist-out docs/evidence/whitelist-postgres.json --json docs/evidence/pg-pitr-summary.json --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 10.516 秒 | docs/evidence/24-pg-pitr-restore.log |
| 78-ac3-live-whitelist（apply-whitelist） | `python scripts/capture_live_whitelist.py --instance pgdrill-074122 --state-dir var/drill/native/state --backup-dir var/drill/native/backups`（读 pitr_restore 启动前写入的 pg_hba，查服务端 `pg_hba_file_rules` 并实拍） | 6.423 秒 | docs/evidence/78-ac3-live-whitelist.log |
| 26-pg-verify | `python ops/restore/verify_restore.py --snapshot var/drill/native/snapshot.json --instance pgdrill-074122 --backend postgres --out-json docs/evidence/pg-verify.json --out-md docs/evidence/pg-verify.md --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.638 秒 | docs/evidence/26-pg-verify.log |
| 27-pg-break | `python ops/restore/drill_break.py --instance pgdrill-074122 --backend postgres --table audit_events --mode delete-row --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.599 秒 | docs/evidence/27-pg-break.log |
| 28-pg-verify-fail | `python ops/restore/verify_restore.py --snapshot var/drill/native/snapshot.json --instance pgdrill-074122 --backend postgres --out-json docs/evidence/pg-verify-fail.json --out-md docs/evidence/pg-verify-fail.md --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.626 秒 | docs/evidence/28-pg-verify-fail.log |
| 29-pg-delete | `python ops/restore/delete_instance.py --instance pgdrill-074122 --backend postgres --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 1.281 秒 | docs/evidence/29-pg-delete.log |
| 30-pg-stop-source | `python scripts/pg_native_stop.py --work var/drill/native --port 5434`（停止后删除 `var/drill/pgpass/source.pgpass`） | 3.564 秒 | docs/evidence/30-pg-stop-source.log |

恢复日志摘录见 `docs/evidence/25-pg-recovery.log`（只保留 redo/recovery/promote 行，
本机回环地址替换为 `<local>`）；机器可读汇总见 `docs/evidence/pg-native-summary.json`。

## 校验输出（PASS）

```
VERDICT: PASS
READONLY: 1
TABLES_CHECKED: 8
TABLES_FAILED: 0
FAILED_TABLES: -
```

逐表输出见 `docs/evidence/26-pg-verify.log`；`pg-verify.json` 含每张表的
row_count、max_updated_at、head_hash 三组 expected/actual。校验连接是**只读会话**
（PostgreSQL `default_transaction_read_only=on`），只发 SELECT 与只读 PRAGMA，
任何 DML 都被服务端拒绝；实测见 `docs/evidence/79-readonly-verify.log`。

## 失败演示（人为删 1 行）

```
VERDICT: FAIL
READONLY: 1
FAILED_TABLES: audit_events
TABLE audit_events row_count expected=1200 actual=1199 FAIL
```

完整输出见 `docs/evidence/28-pg-verify-fail.log`；删除后行数从 1200 变成 1199，
其余 7 张表仍 PASS，证明校验不是整体误报。

## 删除临时实例

```bash
bash ops/restore/delete_instance.sh --instance pgdrill-074122
```

删除实测 `docs/evidence/29-pg-delete.log`：`existed=true`、`status=deleted`、`EXIT=0`；
创建时脚本把同一条命令写进实例的 `meta.json`（`delete_command` 字段）。

## AC3 真实实例取证（非 mock）

白名单不是演练后人工改文件：第 24 步 `pitr_restore.py --bastion-cidr 10.20.5.0/24` 在实例**启动前**
把 `pg_hba.conf` 写成只含 `scram-sha-256` 的 4 行（`local` + 回环 IPv4 + 回环 IPv6 +
`host all all 10.20.5.0/24 scram-sha-256`，无 `trust`/`hostnossl`/`md5`/`password`），先做
启动前自检（无弱认证行、`host` 规则恰好 3 条、非回环地址只有堡垒网段、无 `0.0.0.0/0`），
不合格就删掉刚复制的 data 目录并退出 3，实例不会起来；启动后再查 `pg_hba_file_rules` 复核，
两份结果都写进实例的 `whitelist.json`。第 78 步 `apply-whitelist` 用
`scripts/capture_live_whitelist.py --instance pgdrill-074122` 读回该 JSON 与运行中服务端规则，
得到 3 条 host 规则（2 条回环 + 唯一堡垒网段）：

```
1|host|{all}|{all}|127.0.0.1|255.255.255.255|scram-sha-256
2|host|{all}|{all}|::1||scram-sha-256
3|host|{all}|{all}|10.20.5.0|255.255.255.0|scram-sha-256
```

日志 `docs/evidence/78-ac3-live-whitelist.log` 保留实例名、端口、`HBA_WRITTEN_BY`、
启动前/启动后自检、查询原文、psql 输出与 7 项断言（`RULE_COUNT 3`、
`ASSERT_ONE_NON_LOOPBACK_HOST_RULE`、`ASSERT_ADDRESS_BASTION`、`ASSERT_NETMASK_BASTION`、
`ASSERT_AUTH_METHOD`、`ASSERT_ALL_HOST_RULES_SCRAM`、`ASSERT_NO_WORLD_OPEN`、
`ASSERT_WHITELIST_JSON_AGREES`）；截图 `docs/evidence/screenshots/78-ac3-live-instance.png`
（24417 字节，sha256 `726e43e3410d7f51101c6846a8e097b4c54c66e1dcfe22f3f2342a8f99237574`）是该真实
输出的渲染，页头写“pitr_restore --bastion-cidr 自动写入的 pg_hba_file_rules（真实 PG16 实例）”。
它证明的是真实数据面的 HBA 规则；控制面接口桩仍见 `72-cloud-api.log`/`73-ac3-cloud-sg.png`，
不替代本节。

## 默认云 API 路径（AC1/AC3 主路径）

`pitr_restore.sh --env test ...` 不指定 `--backend` 时走 `cloud`：
调用 `ops/restore/rlib/providers/cloud_stub.py` 的 `rds:RestoreDBInstanceToPointInTime`
控制面接口桩建临时实例；本环境设 `RESTORE_CLOUD_UNDERLYING=postgres`，数据面由同版本
PG16 真实 `pg_basebackup` + 归档 WAL 回放，不是模拟。请求与响应原文见
`docs/evidence/83-cloud-default-restore.log` 与 `cloud-api.json`：

| 项目 | 值 |
| --- | --- |
| 实例 | cloud-073921 |
| 目标时间点 | 2026-12-12T15:39:19+08:00（UTC 07:39:19Z） |
| 基础备份 | base-20261212T073912Z |
| 数据面 | postgres16-native（真实 PG16.4） |
| 安全组（API 响应） | `sg-cloud-073921`，policy `bastion-only`，ingress 仅 `tcp/5432 10.20.5.0/24`，egress 空 |
| 恢复动作 | 7.281 秒 = `copy_seconds` 3.875 + `start_seconds` 2.641 + `promote_wait_seconds` 0.765（`replay_seconds` 3.406 = 2.641 + 0.765） |
| 脚本内 | `duration_seconds` 9.619 秒 |
| 恢复耗时分解（provider recovery: copy/start/promote，秒） | `copy_seconds` 3.875 + `start_seconds` 2.641 + `promote_wait_seconds` 0.765 = `total_seconds` 7.281；`duration_seconds` 9.619（接口桩 + 本机 PG16 数据面编排，**非云恢复耗时、不用于 RTO**） |
| 云控制台/Provider 证据链接（截图或 API 响应 id） | 本环境无云控制台；API 响应 id `cloud-073921` 见 `cloud-api.json`，安全组帧 `screenshots/85-cloud-whitelist-sg.png`；接入真实云后补控制台截图与 provider recovery 秒数 |
| 创建到删除（83 创建 31.002 秒 + 87 收尾 3.34 秒，含源/备份/校验/删除） | 34.342 秒 |
| 校验 | 创建后 `VERDICT: PASS` 8/8；删 1 行后 `VERDICT: FAIL`，`FAILED_TABLES: audit_events` |
| 删除 | `DELETE_INSTANCE instance=cloud-073921 backend=cloud existed=true status=deleted`，`CLOUD_DELETE_EXIT: 0` |

安全组不是本地手写的：`cloud-whitelist.json` 的 `security_group` 直接来自 API 响应
（`WHITELIST_SG_SOURCE: cloud API response (POST /instances)`），`85-cloud-sg-equal.log`
的 `SG_EQUAL: 1` 证明两者逐字相等；`86-cloud-sg-check.log` 再对 AWS
`describe-security-groups` 形状的导出做漂移校验（`SECURITY_GROUP_RESULT: PASS`、
`DRIFT_COUNT: 0`）。同一 SG 响应的可视化帧见 `85-cloud-sg-frame.log` / `screenshots/85-cloud-whitelist-sg.png`（1180x1188、43675 字节、sha256 `6be1a1e7f5f7ccfd058e83d1f9022df0c075fb31a1d57e220ba7cc734de8b2b9`）。实例内 `pg_hba_file_rules` 作为主机层纵深防御见
`84-cloud-pg-hba.log`：`RULE_COUNT: 3`（回环 2 + 唯一堡垒 1），7 项断言全 PASS，
截图 `screenshots/84-cloud-pg-hba.png`（1180x490、24560 字节、sha256
`ef27a8add5ffcbcd438b72ba161418186b54f5435eb2400863e00edfdd64d276`）。

对接真实云只改 `cloud_stub.py` 三处：`_create_backend()`（调厂商按时间点恢复 API）、
`_delete_backend()`（删实例）、`delete_command()`（打印厂商删除命令）；调用形状
`--bastion-cidr`、`--cloud-endpoint` 与返回的安全组字段不变。本环境无云账号凭证，
所以没有云控制台截图；控制面以接口桩契约取证，数据面与实例内 HBA 是真实的。

## 附：SQLite 离线复跑（次要，不是主证据）

无 PostgreSQL 的机器可执行 `python scripts/run_evidence.py`，同一套校验口径会跑
`drill-073821`：恢复 1.206 秒（脚本内），白名单同样由 `--bastion-cidr`
写入，PASS 8/8，删 1 行后
FAIL 并点名 `audit_events`。日志见 `docs/evidence/03-pitr-restore.log`、
`docs/evidence/verify-pass.log`、`docs/evidence/verify-fail.log`。

## 附：加密对象内层的 -Fc 归档在真实 PostgreSQL 上恢复

| 项目 | 值 |
| --- | --- |
| 桶对象 | `var/drill/fc-backups/bucket/test/pg-dump-2026-12-12.dump.enc` |
| 解封后格式 | pg_dump 自定义归档（PGDMP），见 32-fc-dump-container.log |
| 恢复到的临时库 | fc-logical-081038（RSTOR4 信封，KEY_ID local:647076a1） |
| 恢复后校验 | PASS（8/8 张表通过） |

`pg_restore --list` 的原始输出见 `docs/evidence/pg-restore-list.log`。

## 演练记录模板（复制后填写）

```markdown
| 项目 | 值 |
| --- | --- |
| 日期 | YYYY-MM-DD |
| 执行人 | 姓名 |
| 环境 | test / staging / prod |
| 目标时间点 | 北京时间 ISO 8601 |
| 实际耗时 | 秒（从发起恢复到校验结束） |
| 校验结果 | PASS / FAIL（FAIL 列出表名） |
| 临时实例名 | pgdrill-YYYYMMDD-HHMMSS |
| 删除确认 | 已删除 / 未删除 |
| 发现的问题 | 逐条记录，附日志路径 |
```

## 证据清单（原生演练）

| 文件 | 内容 |
| --- | --- |
| docs/evidence/20-pg-source.log | 一次性 PG16 源集群与 1337 行虚构数据 |
| docs/evidence/21-pg-base-backup.log | pg_basebackup 物理基础备份 |
| docs/evidence/23-pg-target-and-drift.log | 目标时间点与归档 WAL |
| docs/evidence/24-pg-pitr-restore.log | 新 data 目录、restore_command、promote |
| docs/evidence/25-pg-recovery.log | recovery.log 摘录 |
| docs/evidence/26-pg-verify.log / pg-verify.json | 一致性校验 PASS |
| docs/evidence/27-pg-break.log / 28-pg-verify-fail.log | 删 1 行 FAIL |
| docs/evidence/29-pg-delete.log | 删除临时实例 |
| docs/evidence/70-security-selfcheck.log | 密钥/实例隔离、权限与 cleanup 自检 |
| docs/evidence/74-kek-policy.log | 无默认 KEK、仓库内路径拒绝、KMS 优先 |
| docs/evidence/71-sg-drift.log | 云安全组导出漂移校验（PASS/DRIFT 反例） |
| docs/evidence/72-cloud-api.log | 云控制面接口桩：创建/回读/删除与 SG 断言 |
| docs/evidence/screenshots/73-ac3-cloud-sg.png | mock 云 API 响应截图（接口桩） |
| docs/evidence/78-ac3-live-whitelist.log | 真实 PG16 实例 pg_hba_file_rules 原文与断言 |
| docs/evidence/screenshots/78-ac3-live-instance.png | 真实实例 psql 输出截图（非 mock） |
| docs/evidence/83-cloud-default-restore.log | 默认云 API：请求/响应、安全组回读、真实 PG16 回放与 PASS |
| docs/evidence/84-cloud-pg-hba.log | 云 API 实例内 pg_hba_file_rules（主机层纵深防御） |
| docs/evidence/screenshots/84-cloud-pg-hba.png | 云 API 实例 pg_hba 截图（非 mock 数据面） |
| docs/evidence/85-cloud-sg-equal.log | whitelist.json 的 SG 与 API 响应逐字一致（SG_EQUAL: 1） |
| docs/evidence/85-cloud-sg-frame.log | 安全组响应帧：三个输入 sha256、像素、字节与帧 sha256 |
| docs/evidence/screenshots/85-cloud-whitelist-sg.png | AC3 首图：云 API security_group 响应帧（非云控制台截图） |
| docs/evidence/86-cloud-sg-check.log | AWS 导出漂移校验 PASS / DRIFT_COUNT: 0 |
| docs/evidence/87-cloud-finish.log | 删行后 FAIL（audit_events）→ 删除实例 EXIT0 |
| docs/evidence/88-cloud-offline-cli.log | 零依赖云 CLI 链（SQLite 数据面）：创建→PASS→删行 FAIL→删除 |
| docs/evidence/79-readonly-verify.log | 校验连接只读：只发 SELECT，DML 被 ReadOnlySqlTransaction 拒绝 |
| docs/evidence/81-config-perms.log | 生成的配置（auto.conf/recovery.signal/pg_hba.conf/whitelist.json/pgpass）全部 0600/属主专属 |
| docs/evidence/82-no-secret-in-config.log | 配置文件口令赋值扫描：`GREP_PASSWORD_HITS: 0`、`SECRET_HITS_TOTAL: 0` |
