# 会员空间平台 · 时间点恢复演练工具包（PITR Restore Drill Kit）

把生产数据库按任意时间点恢复到一个**新的临时实例**，然后逐表比对恢复结果与
演练前快照，输出 PASS / FAIL 报告。原实例永远不会被覆盖。

```bash
bash ops/restore/pitr_restore.sh --env test \
    --target-time 2026-12-11T13:33:17+08:00 \
    --new-instance-name drill-20261211
python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance drill-20261211
bash ops/restore/delete_instance.sh --instance drill-20261211
```

最小的零前置验证（不需要 PostgreSQL、不需要云账号、不需要任何已有状态，
只依赖 Python 标准库；`tables.yml` 可选）：

```bash
cd <仓库根目录>
python examples/quickstart.py
# QUICKSTART source_rows=8 snapshot_ok=1 verdict_pass=PASS verdict_fail=FAIL failed_table=audit_events cleanup=1
# QUICKSTART_EXIT=0
```

它只 import 仓库自带的 `ops/restore/rlib`（脚本自己把 `ops/restore` 插到 `sys.path`），
所以从仓库根执行即可：不需要 `PYTHONPATH=.`，不需要 `pip install`，也不需要先建 `var/`。

另有一个**不启动 PostgreSQL 的编排层自检**，同样只依赖 Python 标准库（秒级）：

```bash
python ops/restore/offline_pitr_selftest.py
# OFFLINE_PITR_SELFTEST: PASS
# ASSERT_COUNT: 35  ASSERT_PASSED: 35  ASSERT_FAILED: 0
```

`scripts/` 下保留了同名薄封装（`runpy` 转调 `ops/restore/` 里的实现），旧命令仍可用。

`source_rows=8` 表示 8 张表都建表并写入，`TABLES_CHECKED` 也恒为 8（**不是 4 表**；
若看到 4 说明没有加载表清单，不是本工具行为）：有 `ops/restore/tables.yml` 时优先用它，
没有时用 `rlib/tables.py` 内置的同一份 8 表清单，不读外部文件、不需要 PyYAML。quickstart
与 PG 原生演练共用同一套校验口径。

清理是确定性的，不是碰运气：所有 SQLite 句柄显式关闭，临时目录由
`rlib/fsutil.py` 的 `remove_tree` 删除（Windows 上文件仍被占用时重试），
`cleanup=1` 表示两个临时实例和临时目录都已清空。连跑 10 次的实测结果见
`docs/evidence/quickstart-repeat.log`。

完整的季度演练步骤见 [docs/restore-drill.md](docs/restore-drill.md)，
最近一次演练记录见 [docs/evidence/drill-record.md](docs/evidence/drill-record.md)。

## 目录结构

```text
ops/restore/
  pitr_restore.sh        # 入口：恢复到新临时实例（--env / --target-time / --new-instance-name）
  verify_restore.py     # 一致性校验：行数 / max(updated_at) / 前 1000 行哈希；默认只读会话（--allow-write 才允许写）
  logical_restore.sh    # 入口：下载并解密逻辑 dump，恢复到临时库
  delete_instance.sh    # 入口：删除临时实例
  snapshot_source.py    # 演练前拍源实例快照
  whitelist_check.py    # 断言白名单只含堡垒机网段
  drill_break.py        # 演练用：从快照期望删 1 行（不动只读实例），验证 FAIL 路径
  make_demo_data.py     # 生成虚构数据集 / 基础备份 / 变更日志 / 源实例
  tables.yml            # 参与比对的目标表与主键、时间列、哈希行数
  rlib/                 # 全部逻辑（provider 层、回放、快照、报告、加密、文件清理）
docs/
  restore-drill.md      # 演练手册（每季度一次）
  evidence/             # 最近一次演练的全部日志与报告
examples/quickstart.py  # 零前置最小样例（临时目录自建库，独立入口）
scripts/run_evidence.py # 一键复跑整场演练并重建证据
scripts/preflight_pg.py         # PG16 六二进制/版本/env 预检，缺失非 0
ops/restore/pg_native_drill.py     # AC1 一键原生演练（建源→备份→漂移→恢复→校验→删源；scripts/ 同名薄封装转调）
ops/restore/offline_pitr_selftest.py # 秒级编排层自检（无 PG/Docker，非物理回放证据；scripts/ 同名薄封装转调）
ops/restore/offline_cloud_cli.py   # 零依赖端到端：cloud CLI（underlying=sqlite）创建→PASS→FAIL→删除
docs/docker/pg16-drill/Dockerfile # PG16 容器（镜像 digest 固定）
scripts/pg16_in_docker.sh      # 容器内真实 PG16 演练（Docker 一键复跑 AC1）
scripts/mock_cloud_api.py      # AC3 云 API 接口桩（POST/GET/DELETE /instances）
scripts/cloud_api_demo.py      # 创建→回读 SG→断言→删除，可拍 73 截图
scripts/capture_whitelist.py    # headless 浏览器把真实白名单与真实校验输出拍成 PNG
scripts/capture_live_whitelist.py # 读 pitr_restore --bastion-cidr 写入的 pg_hba，起真实 PG16 实例拍 78 号取证
scripts/check_dump_container.py # 解封 RSTOR4 信封，确认内层是 pg_dump -Fc 并跑 pg_restore --list
scripts/check_key_file.py       # 验证口令文件仅属主可读、放宽权限后会被拒绝
scripts/security_selfcheck.py   # 密钥/实例隔离、gitignore、0700/0600 与 cleanup 自检
scripts/check_security_group.py # 云安全组导出对 whitelist 的 PASS/DRIFT 校验
tests/                  # pytest 用例
```

## 后端

provider 层把「云控制面」与「数据面」分开，同一套校验逻辑可用于三种后端：

| 后端 | 用途 | 临时实例是什么 |
| --- | --- | --- |
| `cloud`（默认） | **AC1 主路径**：调用云 API 建临时实例；`RESTORE_CLOUD_UNDERLYING=postgres` 数据面是真实 PG16 回放，`=sqlite` 是同一 CLI 链的零依赖数据面 | API 响应里的 endpoint + 新 data 目录 / 新 SQLite 库 |
| `local` / `postgres` | 不上控制面，直接在本机 PG16 上恢复（同一条 `_provision()`） | 新 data 目录 + 新端口，`pg_basebackup` 副本 + 归档 WAL 回放 |
| `sqlite` | 直接 `--backend sqlite` 的离线 demo；零依赖端到端请用 `cloud` + `RESTORE_CLOUD_UNDERLYING=sqlite` | `var/restore/instances/<name>/instance.db` |

选择方式：默认 `cloud`；`--backend local` 走本机 PG16；`--backend sqlite` 只做离线 demo；
或环境变量 `RESTORE_BACKEND`。控制面接口桩要求 `--allow-simulated`：
`RESTORE_CLOUD_UNDERLYING=postgres` 挂真实 PG16 数据面，`=sqlite` 挂零依赖 SQLite 数据面
（同一条 cloud CLI 链，任何机器可跑）。

**恢复机制（照实写）**：`postgres` 后端走**原生物理 PITR**——`pg_basebackup -X stream` 拍源集群，
把副本放进新 data 目录，写 `restore_command`（从 `RESTORE_PG_ARCHIVE_DIR` 取归档 WAL）、
`recovery_target_time`、`recovery_target_action = pause` 后在新端口启动；服务器回放到目标
时间点后**暂停在 archive recovery**（`pg_is_in_recovery()=t`，写由 PostgreSQL 本身拒绝），
再做一致性校验。源集群只读不写。实现见 `rlib/providers/local_pg.py` 的 `_provision()`
与 `rlib/pgcluster.py`。

`sqlite` 后端没有 WAL，仍用「基础备份 + 变更日志回放」（`rlib/replay.py` 的 `materialize()`），
只用于无 PostgreSQL 环境的离线复跑；云后端仍是控制面契约，见「诚实声明」。
删除临时库时脚本会先看服务器版本：13 及以上用 `DROP DATABASE ... WITH (FORCE)`，
更老的服务器先 `pg_terminate_backend` 再普通 `DROP`（10.x 没有 `WITH (FORCE)`）。

## WAL 级 PITR（`postgres` 后端已启用）

`postgres` 后端已实跑物理 WAL 恢复：`Provider.supports_wal_recovery()` 返回 `True`，
`manifest_kind()` 为 `pg_basebackup`，`create()` 通过 `_provision()` 复制基础备份并等待 recovery pause。
下表保留云后端仍待接入的改动面：

| 位置 | 现在做什么 | 换成 WAL 恢复时改成 |
| --- | --- | --- |
| `ops/restore/rlib/providers/local_pg.py` `_provision()` | 复制基础备份、写 `restore_command`/`recovery_target_time`、pause（已启用，实例物理只读） | 云后端换成托管服务的按时间点恢复接口 |
| `ops/restore/rlib/providers/base.py` `create()` | 物理备份走 `_provision()`，逻辑后端仍 `materialize()` | 云后端返回托管恢复结果，跳过本地 `materialize()` |
| `ops/restore/rlib/providers/base.py` `supports_wal_recovery()` | `postgres` 返回 `True`，默认 `False` | 云后端同样返回 `True`，记录写「WAL 恢复」 |
| `ops/restore/rlib/providers/cloud_stub.py` `_create_backend()` | 记录 `rds:RestoreDBInstanceToPointInTime` 请求/响应、安全组与 endpoint；underlying=postgres 时同时拉起真实数据面 | 换成厂商 SDK 的按时间点恢复调用 |
| `_delete_backend()` / `delete_command()` | 删数据面实例 + 删 API 记录 / 打印删除命令 | 删托管实例 / 打印厂商删除命令 |
| `scripts/cloud_sg_check.py` | 校验 whitelist 的 SG 与 API 响应逐字一致，并导出 AWS 形状 | 不改，直接对真实导出用 |

本地已验证：`ops/restore/pg_native_drill.py` 用 PG16 的 `pg_basebackup` + 归档 WAL + `recovery_target_time`
跑通整条链（主台账见 `docs/evidence/drill-record.md`）。云控制面仍无凭据与 API，故云后端只留契约。

`pg_native_drill.py` 在干净机器上不设路径即可运行，默认工作目录 `var/drill/native`、源
`var/drill/native/source`、归档 `var/drill/native/wal`（自动创建）、实例
`var/drill/native/state/instances`；PG16 bin 按 `RESTORE_PG_BIN_DIR` → `PATH` →
`C:\pgsql16\bin` → `/usr/lib/postgresql/16/bin` 探测。找不到时转 `preflight_pg.py` 输出安装
指引并非 0 退出，**不会静默退回逻辑回放**；只有 `--allow-logical` 或
`RESTORE_DRILL_ALLOW_LOGICAL=1` 才跑并用日志标题标注“逻辑演示，非 AC1 证据”。

白名单是恢复命令自身的一步：`pitr_restore.sh --bastion-cidr <CIDR>`（或 env
`RESTORE_BASTION_CIDR`，未给则报错退出）在实例启动前写 `pg_hba.conf`——只允许
`local` + 回环 IPv4 + 回环 IPv6 + `host all all <CIDR> scram-sha-256` 共 4 行，全部
`scram-sha-256`（无 `trust`/`hostnossl`/`md5`/`password`）；启动前自检不过就删掉刚复制的
data 目录并退出 3，实例不会起来。生成的 `pg_hba.conf`/`postgresql.auto.conf`/
`recovery.signal`/`whitelist.json`/`*.pgpass` 一律 0600/属主专属且不含口令赋值，
口令只经环境变量或 libpq pgpass 传递。`--whitelist-out` 输出实际片段与服务端回报的
`pg_hba_file_rules`。

## 诚实声明（mock 面）

* 默认入口已经改成云 API：`pitr_restore.sh --env test ...` 走
  `ops/restore/rlib/providers/cloud_stub.py` 的控制面适配器；控制面契约、真实数据面与
  安全组回读见证据 83–87。API 响应同时记录 `publicly_accessible: false`、
  `public_ip: null`；安全组只有堡垒机网段 `tcp/5432` 一条 ingress、egress 空，
  “只含堡垒机网段”是唯一放行来源，不是不监听端口。
* 另有真实阿里云 OpenAPI 取证（账号 1087093180530105，cn-chengdu）：实际创建 VPC/交换机/
  安全组，`DescribeSecurityGroupAttribute` 回读 ingress 唯一来源为堡垒段，随后删除资源；
  但该账号余额不足（`InvalidAccountStatus.NotEnoughBalance`），未能开实例，故安全组
  未绑定实例。原文见 `docs/evidence/cloudapi-20261212/`，截图 `screenshots/92-cloudapi-sg.png`；
  这是账户额度限制，不是实现限制。
* `RESTORE_CLOUD_UNDERLYING=postgres` 时，接口桩在 `_create_backend()` 里调用同一个
  `LocalPgProvider._provision()` 拉起真实 PG16 实例并回放 WAL；生产只替换
  `cloud_stub` 的 `_create_backend`/`_delete_backend`/`delete_command` 三处为厂商 SDK，
  调用形状（`--bastion-cidr`、`--cloud-endpoint`、返回的安全组）不变。
* 主证据仍是真实 PostgreSQL 16 上的演练（`docs/evidence/83-*`~`87-*`）；
  `RESTORE_CLOUD_UNDERLYING=sqlite` 给「没有 PostgreSQL 的机器」复跑**同一条 cloud CLI 链**
  （创建→PASS→删行 FAIL→删除，88 号），是可复现的编排证据，不是物理回放证据。
* 对象存储同样是本地替身：`backups/bucket/` 代替 backups 桶，
  `logical_restore.py` 从该目录取 `<日期>` 的对象；换成真实对象存储时只替换取对象那一步。
* 数据集是虚构的（`make_demo_data.py`，固定随机种子），不含任何真实用户数据。

## 环境变量

```text
RESTORE_BACKEND=cloud|local|postgres|sqlite
RESTORE_CLOUD_UNDERLYING=postgres   # 接口桩的数据面：postgres=真实 PG16，sqlite=零依赖
RESTORE_CLOUD_ENDPOINT=https://rds.example.invalid
RESTORE_STATE_DIR=var/restore          # 临时实例落盘位置
RESTORE_BACKUP_DIR=backups             # 基础备份与桶镜像
RESTORE_BASTION_CIDRS=10.20.5.0/24     # 允许的堡垒机网段（逗号分隔）
RESTORE_RETENTION_DAYS=7               # 可恢复窗口
RESTORE_HEAD_ROWS=1000                 # 每表哈希行数
RESTORE_PG_HOST / RESTORE_PG_PORT / RESTORE_PG_USER / RESTORE_PG_PASSWORD / RESTORE_PG_ADMIN_DB
RESTORE_PG_DB_PREFIX=restore_drill_
RESTORE_PG_BIN_DIR=C:\pgsql16\bin       # 可省略；未设自动探测
RESTORE_PG_ARCHIVE_DIR=var/drill/native/wal  # 可省略；drill 默认此目录并自动创建
RESTORE_PG_DRILL_WORK=var/drill/native # 可省略；pg_native_drill 工作目录
RESTORE_DRILL_ALLOW_LOGICAL=1          # 只有显式设为 1 才允许 SQLite 逻辑演示
RESTORE_DUMP_KEY=...                   # dump 口令，或改用仓库外的 --key-file
RESTORE_KEK_FILE=%USERPROFILE%/drill-secrets/kek.key  # 本地 KEK 必须显式且仓库外；或配 KMS
```

凭据只从环境变量或仓库外的 `--key-file` 读取；仓库与工作目录不存任何密钥，也不出现在日志里。

## 逻辑 dump 容器与口令

桶里的 `pg-dump-<日期>.dump.enc` 默认是 RSTOR4 信封（随机 DEK + AES-256-GCM，DEK 由本地 KEK 或 KMS 命令包裹；头部含 key_id/wrapped_dek 并作为 AEAD 关联数据）。旧 RSTOR3/RSTOR2/RSTOR1 仍可解。**信封只包一层，不改内层字节**：

- `postgres` 后端的内层是标准 `pg_dump --format=custom`（-Fc）归档（明文以 `PGDMP` 开头），
  由 `make_demo_data.py --emit-dump --dump-format custom` 直接调 `pg_dump` 产出；
- 恢复时 `logical_restore.py` 解密后把字节原样流式写入 `pg_restore` 的 stdin
  （`subprocess.Popen(..., stdin=PIPE)`），全程不生成 `.dump`/明文临时文件，强杀也不留
  明文；结束断言 `var/drill/tmp` 不存在或为空，输出 `TEMP_PLAINTEXT_ON_DISK 0`；威胁模型只防其他本机用户；
- `sqlite` 后端的内层是数据库文件本身，`sql` 后端的内层是 `INSERT` 语句。

```bash
# 解封 + 逐字节比对 + pg_restore --list（原始输出落 docs/evidence/pg-restore-list.log）
python scripts/check_dump_container.py --dump var/drill/pg-backups/bucket/test/pg-dump-<日期>.dump.enc \
    --key-file "$USERPROFILE/drill-secrets/dump.key" --list-log docs/evidence/pg-restore-list.log
```

口令文件必须仅属主可读（0600 / Windows 单 ACE）：`rlib/keys.py` 的 `write_key_file` 创建时
即收紧权限，`read_key_file` 读前先断言，权限放宽就抛 `UsageError`（exit 2）。口令不上命令行、
不进日志、不进正文，输出里只有来源和 `sha256:<16 位>` 指纹；`python scripts/check_key_file.py`
会先证明合规文件可读，再放宽权限证明会被拒绝。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 成功 / 校验 PASS |
| 1 | 校验 FAIL（数据不一致）或操作失败 |
| 2 | 用法或参数错误（含目标时间不可解析、超保留窗、未来时间） |
| 3 | 同名临时实例已存在（幂等拒绝，绝不复用），或启动前白名单自检不合格（data 目录已清理） |
| 4 | 后端 / 连接问题 |
| 5 | 白名单含堡垒机网段以外的地址 |

## 复现整场演练

```bash
pip install -r requirements.txt
python examples/quickstart.py           # 零前置最小样例（脚本内约 0.1 秒）
python ops/restore/offline_pitr_selftest.py # ① 编排层自检（无 PG/Docker，秒级）
python ops/restore/offline_cloud_cli.py   # ①b 零依赖端到端 cloud CLI 链（创建→PASS→FAIL→删除）
sh scripts/pg16_in_docker.sh            # ② 容器内 PG16 真实演练（需 Docker + 拉一次镜像）
python ops/restore/pg_native_drill.py   # ③ 有 PG16 二进制的机器：自动 initdb 建源、随机端口，不预置集群/凭据
python scripts/run_evidence.py          # 重建 docs/evidence/ 下的全部日志与截图
# 可选：额外在可达的 PostgreSQL 上复跑（设置 RESTORE_PG_*），并在本机归档机上产真 -Fc：
# RESTORE_FC_PG_PORT=55433 python scripts/run_evidence.py
python -m pytest tests -ra              # 63 个用例，62 passed + 1 skipped（带 RESTORE_PG_*）
```

`scripts/run_evidence.py` 会依次执行：生成数据 → 拍快照 → dry-run → 恢复 →
白名单检查 → 白名单截图 → 口令权限自检 → 校验 PASS → 删 1 行 → 校验 FAIL → 逻辑恢复 →
删除临时实例；若设置了 `RESTORE_PG_*`，再在真 PostgreSQL 上复跑一遍，并额外产出
`-Fc` 归档、解封校验与逻辑恢复（`32-fc-dump-container.log`、`pg-restore-list.log`、
`33-fc-logical-restore.log`、`34-fc-verify.log`）。每步真实输出写入
`docs/evidence/`（首行是实际命令，末行是 `EXIT=n`），最后按日志现算生成
`docs/checks/ac-states.log`。
