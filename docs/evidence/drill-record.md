# 时间点恢复演练记录（test 环境）

本文件由 `scripts/pg_native_drill.py` 的真实执行输出汇总；主证据是 PostgreSQL 16
原生 WAL PITR，SQLite 仅作无 PG 环境的离线复跑。时间均为北京时间。AC3 的控制面接口桩见
`72-cloud-api.log`/`73-ac3-cloud-sg.png`，真实实例的 pg_hba 取证见 `78-ac3-live-whitelist.log`。

## 基本信息（主演练：PostgreSQL 16 原生 PITR）

| 项目 | 值 |
| --- | --- |
| 演练日期 | 2026-12-12 |
| 环境 | test |
| 后端 | PostgreSQL 16.4，物理基础备份 + 归档 WAL 回放 |
| 目标时间点 | 2026-12-12T10:29:56.268249+08:00 |
| 目标时间点（UTC） | 2026-12-12T02:29:56.268249Z |
| 临时实例 | pgdrill-022958（独立 data 目录，initdb 自动建源、端口 5434） |
| 基础备份 | base-20261212T022950Z（pg_basebackup -X stream） |
| 基础备份耗时/体积 | 3.234 秒 / 49857955 字节 / 1302 个文件（`pg-native-summary.json` 的 `base_backup_seconds`；21 号外层 4.599 秒） |
| 恢复动作分段 | 复制 `copy_seconds` 1.969 + 启动 `start_seconds` 2.109 + 等 promote `promote_wait_seconds` 0.172 = `total_seconds` 4.25 秒；`replay_seconds` 2.281 = 2.109 + 0.172，不重复计入（`pg-pitr-summary.json` 的 `recovery.*`） |
| 恢复耗时（进程端到端） | 6.283 秒 = `duration_seconds` 5.909（= 4.25 + 1.659 的 provider/进程开销：manifest/TOC、provider 记账、Python 启动等） + 24 号外层 `ELAPSED_SECONDS` 0.374 包装开销（不含 26-pg-verify 的 0.948 秒） |
| RTO 目标 | 不超过 2 小时；这里的 4.25 秒只是**恢复动作**实测（同机、同 PG 版本、备份已在本地），不是生产 RTO |
| 校验结果 | PASS（8/8 张表通过） |
| 白名单 | 仅堡垒机网段 10.20.5.0/24（`pg-pitr-summary.json`、`24-pg-pitr-restore.log`） |
| 失败演示 | 删除 1 行后 FAIL，指出表名 audit_events |

### 恢复分段的可推导字段

下表全部直接取自 `docs/evidence/pg-pitr-summary.json`，不靠人工估算：

| 字段 | 实测值 | 关系 |
| --- | --- | --- |
| `recovery.copy_seconds` | 1.969 | 复制基础备份 |
| `recovery.start_seconds` | 2.109 | 启动新实例到可连 |
| `recovery.promote_wait_seconds` | 0.172 | 等到 promote 完成 |
| `recovery.replay_seconds` | 2.281 | = 2.109 + 0.172 |
| `recovery.total_seconds` | 4.25 | = 1.969 + 2.109 + 0.172 |
| `duration_seconds` | 5.909 | provider 记录的端到端 = 4.25 + 1.659；24 号外层 `ELAPSED_SECONDS=6.283` |

`25-pg-recovery.log` 的 redo/promote 段为 10:30:04.409 到 10:30:04.752，可核对 promote
发生在目标点 10:29:56 之后、且只回放到目标点。两个计时口径见下表，不能相加。

### 两个计时口径（不是同一量级）

| 口径 | 值 | 组成 | 来源 |
| --- | --- | --- | --- |
| ① 编排墙钟（10 步合计） | 28.275 秒（进程外再含约 1.5 秒 Python/包装开销，实测墙钟 29.81 秒） | 20 建源 8.448 + 21 基础备份 4.599 + 22 快照 0.803 + 23 漂移 2.908 + 24 恢复 6.283 + 26 校验 0.948 + 27 删行 0.897 + 28 FAIL 校验 1.036 + 29 删实例 1.241 + 30 停源 1.112 | 每步日志末行 `ELAPSED_SECONDS=`；同时记在 `pg-native-summary.json` 的 `steps[].elapsed` |
| ② 恢复动作（复制/启动/promote） | 4.25 秒 | `copy_seconds` 1.969 + `start_seconds` 2.109 + `promote_wait_seconds` 0.172（`replay_seconds` 2.281 = 2.109 + 0.172，已含在 start→promote，不重复计） | `pg-pitr-summary.json` 的 `recovery.*` |
| ③ 恢复进程端到端 | 6.283 秒 | ② 4.25 + 1.659 provider/进程开销（manifest/TOC、provider 记账、Python 启动） | 24 号 `DURATION_SECONDS: 5.909`（= 4.25 + 1.659）+ 24 号外层 `ELAPSED_SECONDS=6.283`（= 5.909 + 0.374） |

②③ 都只是 ① 里 24 号那一步的细分；把 28.275 与 4.25 相加没有意义，两者相差一个编排量级。
对外报“整轮演练耗时”用 ①，“恢复动作耗时”用 ②，“恢复进程耗时”用 ③。

### 演练实测与生产 RTO 的关系

`recovery.total_seconds` 4.25 秒 = `copy_seconds` 1.969 + `start_seconds` 2.109 + `promote_wait_seconds` 0.172（`pg-pitr-summary.json` 的 `recovery.*`），三项相加严格等于 4.25；`replay_seconds` 2.281 只是启动到 promote 的区间（25 号），不参与这次加总。`duration_seconds` 5.909 = 4.25 + 1.659 的 provider/进程开销；24 号外层 `ELAPSED_SECONDS` 6.283 = 5.909 + 0.374 包装开销。它**不含**审批、从备份库取回、目标实例/网络准备、DNS/连接切换、业务验收，也不含单独的 0.948 秒一致性校验。生产 RTO ≤2 小时按下列预算表计时，不能拿 4.25 秒直接对比：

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
| 20-pg-source | `python scripts/pg_native_source.py --work var/drill/native --archive-dir var/drill/native/wal`（不传 --port，initdb 后自动挑 5434；源集群是本次新建，不是预置实例） | 8.448 秒 | docs/evidence/20-pg-source.log |
| 21-pg-base-backup | `python ops/restore/base_backup.py --env test --backup-dir var/drill/native/backups --json docs/evidence/pg-base-backup.json` | 4.599 秒 | docs/evidence/21-pg-base-backup.log |
| 22-pg-snapshot-source | `python ops/restore/snapshot_source.py --instance source --backend postgres --out var/drill/native/snapshot.json --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.803 秒 | docs/evidence/22-pg-snapshot-source.log |
| 23-pg-target-and-drift | `python scripts/pg_native_drift.py --work var/drill/native --port 5434 --archive-dir var/drill/native/wal` | 2.908 秒 | docs/evidence/23-pg-target-and-drift.log |
| 24-pg-pitr-restore | `python ops/restore/pitr_restore.py --env test --backend postgres --target-time 2026-12-12T10:29:56.268249+08:00 --new-instance-name pgdrill-022958 --json docs/evidence/pg-pitr-summary.json --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 6.283 秒 | docs/evidence/24-pg-pitr-restore.log |
| 26-pg-verify | `python ops/restore/verify_restore.py --snapshot var/drill/native/snapshot.json --instance pgdrill-022958 --backend postgres --out-json docs/evidence/pg-verify.json --out-md docs/evidence/pg-verify.md --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.948 秒 | docs/evidence/26-pg-verify.log |
| 27-pg-break | `python ops/restore/drill_break.py --instance pgdrill-022958 --backend postgres --table audit_events --mode delete-row --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.897 秒 | docs/evidence/27-pg-break.log |
| 28-pg-verify-fail | `python ops/restore/verify_restore.py --snapshot var/drill/native/snapshot.json --instance pgdrill-022958 --backend postgres --out-json docs/evidence/pg-verify-fail.json --out-md docs/evidence/pg-verify-fail.md --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 1.036 秒 | docs/evidence/28-pg-verify-fail.log |
| 29-pg-delete | `python ops/restore/delete_instance.py --instance pgdrill-022958 --backend postgres --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 1.241 秒 | docs/evidence/29-pg-delete.log |
| 30-pg-stop-source | `python scripts/pg_native_stop.py --work var/drill/native --port 5434`（停止后删除 source.auth） | 1.112 秒 | docs/evidence/30-pg-stop-source.log |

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
bash ops/restore/delete_instance.sh --instance pgdrill-022958
```

删除实测 `docs/evidence/29-pg-delete.log`：`existed=true`、`status=deleted`、`EXIT=0`；
创建时脚本把同一条命令写进实例的 `meta.json`（`delete_command` 字段）。

## AC3 真实实例取证（非 mock）

`scripts/capture_live_whitelist.py` 从本轮 base backup `base-20261212T022950Z` 起真实 PG16 临时实例 `live78-024257`（端口 5434），
先以临时回环管理规则打开一个 psql 会话，再把 `pg_hba.conf` 改成仅堡垒机网段并 reload；
同一个已打开的会话查询 `pg_hba_file_rules`，得到唯一的 host 规则：

```
1|host|{all}|{all}|10.20.5.0|255.255.255.0|scram-sha-256
```

日志 `docs/evidence/78-ac3-live-whitelist.log` 保留实例名、端口、查询原文、psql 输出与
5 项断言（`RULE_COUNT 1`、`ASSERT_ADDRESS_BASTION`、`ASSERT_NETMASK_BASTION`、
`ASSERT_AUTH_METHOD`、`ASSERT_NO_WORLD_OPEN`）及 `INSTANCE_DELETED 1`；截图
`docs/evidence/screenshots/78-ac3-live-instance.png`（22252 字节，sha256
`31dbcc0e4f3d287b2be4fcda51970f86b0535a7eeb50d4cbda8369dadea740e6`）是该真实输出的渲染，页头明确写
“真实 PG16 临时实例 pg_hba_file_rules（非 mock）”。它证明的是真实数据面的 HBA 规则；
控制面接口桩仍见 `72-cloud-api.log`/`73-ac3-cloud-sg.png`，不替代本节。

## 附：SQLite 离线复跑（次要，不是主证据）

无 PostgreSQL 的机器可执行 `python scripts/run_evidence.py`，同一套校验口径会跑
`drill-022805`：恢复 1.49 秒（脚本内）/1.66 秒（端到端），PASS 8/8，删 1 行后
FAIL 并点名 `audit_events`。日志见 `docs/evidence/03-pitr-restore.log`、
`docs/evidence/verify-pass.log`、`docs/evidence/verify-fail.log`。

## 附：加密对象内层的 -Fc 归档在真实 PostgreSQL 上恢复

| 项目 | 值 |
| --- | --- |
| 桶对象 | `var/drill/fc-backups/bucket/test/pg-dump-2026-12-12.dump.enc` |
| 解封后格式 | pg_dump 自定义归档（PGDMP），见 32-fc-dump-container.log |
| 恢复到的临时库 | fc-logical-022833（RSTOR4 信封，KEY_ID local:72572313） |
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
| docs/evidence/79-readonly-verify.log | 校验连接只读：只发 SELECT，DML 被 ReadOnlySqlTransaction 拒绝 |
