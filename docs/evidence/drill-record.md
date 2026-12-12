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
| 目标时间点 | 2026-12-12T11:13:15+08:00 |
| 目标时间点（UTC） | 2026-12-12T03:13:15Z |
| 临时实例 | pgdrill-031317（独立 data 目录，initdb 自动建源、端口 5434；pg_hba 由 pitr_restore 在启动前写入） |
| 基础备份 | base-20261212T031313Z（pg_basebackup -X stream） |
| 基础备份耗时/体积 | 1.328 秒 / 49857955 字节 / 1302 个文件（`pg-native-summary.json` 的 `base_backup_seconds`；21 号外层 1.885 秒） |
| 恢复动作分段 | 复制 `copy_seconds` 0.891 + 启动 `start_seconds` 1.063 + 等 promote `promote_wait_seconds` 0.078 = `total_seconds` 2.032 秒；`replay_seconds` 1.141 = 1.063 + 0.078，不重复计入（`pg-pitr-summary.json` 的 `recovery.*`） |
| 恢复耗时（进程端到端） | 3.745 秒 = 24 号外层 `ELAPSED_SECONDS`（= `duration_seconds` 3.523 + 0.222 包装开销）；`duration_seconds` 3.523 = 2.032 + 1.491 的 provider/进程开销（manifest/TOC、provider 记账、Python 启动等；不含 26-pg-verify 的 0.404 秒） |
| RTO 目标 | 不超过 2 小时；这里的 2.032 秒只是**恢复动作**实测（同机、同 PG 版本、备份已在本地），不是生产 RTO |
| 校验结果 | PASS（8/8 张表通过） |
| 白名单 | 仅堡垒机网段 10.20.5.0/24；由 `pitr_restore --bastion-cidr` 在实例启动**前**写入 `pg_hba.conf` 并自检，启动后由服务端 `pg_hba_file_rules` 复核（`24-pg-pitr-restore.log`、`78-ac3-live-whitelist.log`） |
| 失败演示 | 删除 1 行后 FAIL，指出表名 audit_events |

### 恢复分段的可推导字段

下表全部直接取自 `docs/evidence/pg-pitr-summary.json`，不靠人工估算：

| 字段 | 实测值 | 关系 |
| --- | --- | --- |
| `recovery.copy_seconds` | 0.891 | 复制基础备份 |
| `recovery.start_seconds` | 1.063 | 启动新实例到可连 |
| `recovery.promote_wait_seconds` | 0.078 | 等到 promote 完成 |
| `recovery.replay_seconds` | 1.141 | = 1.063 + 0.078 |
| `recovery.total_seconds` | 2.032 | = 0.891 + 1.063 + 0.078 |
| `duration_seconds` | 3.523 | provider 记录的端到端 = 2.032 + 1.491；24 号外层 `ELAPSED_SECONDS=3.745` |

`25-pg-recovery.log` 的 redo/promote 段为 11:13:20.749 到 11:13:20.918，可核对 promote
发生在目标点 11:13:15 之后、且只回放到目标点（`recovery stopping before commit ... time
2026-12-12 11:13:15.745317+08`）。三个计时口径见下表，不能相加。

### 两个计时口径（不是同一量级）

| 口径 | 值 | 组成 | 来源 |
| --- | --- | --- | --- |
| ① 编排墙钟（11 步合计） | 19.243 秒（进程外再含约 0.8 秒 Python/包装开销，实测墙钟 20.01 秒） | 20 建源 5.57 + 21 基础备份 1.885 + 22 快照 0.422 + 23 漂移 2.062 + 24 恢复 3.745 + 78 白名单取证 3.441 + 26 校验 0.404 + 27 删行 0.358 + 28 FAIL 校验 0.399 + 29 删实例 0.566 + 30 停源 0.391 | 每步日志末行 `ELAPSED_SECONDS=`；同时记在 `pg-native-summary.json` 的 `steps[].elapsed` |
| ② 恢复动作（复制/启动/promote） | 2.032 秒 | `copy_seconds` 0.891 + `start_seconds` 1.063 + `promote_wait_seconds` 0.078（`replay_seconds` 1.141 = 1.063 + 0.078，已含在 start→promote，不重复计） | `pg-pitr-summary.json` 的 `recovery.*` |
| ③ 恢复进程端到端 | 3.745 秒 | ② 2.032 + 1.491 provider/进程开销（manifest/TOC、provider 记账、Python 启动） | 24 号 `DURATION_SECONDS: 3.523`（= 2.032 + 1.491）+ 24 号外层 `ELAPSED_SECONDS=3.745`（= 3.523 + 0.222） |

②③ 都只是 ① 里 24 号那一步的细分；把 19.243 与 2.032 相加没有意义，两者相差一个编排量级。
对外报“整轮演练耗时”用 ①，“恢复动作耗时”用 ②，“恢复进程耗时”用 ③。

### 演练实测与生产 RTO 的关系

`recovery.total_seconds` 2.032 秒 = `copy_seconds` 0.891 + `start_seconds` 1.063 + `promote_wait_seconds` 0.078（`pg-pitr-summary.json` 的 `recovery.*`），三项相加严格等于 2.032；`replay_seconds` 1.141 只是启动到 promote 的区间（25 号），不参与这次加总。`duration_seconds` 3.523 = 2.032 + 1.491 的 provider/进程开销；24 号外层 `ELAPSED_SECONDS` 3.745 = 3.523 + 0.222 包装开销。它**不含**审批、从备份库取回、目标实例/网络准备、DNS/连接切换、业务验收，也不含单独的 0.404 秒一致性校验。生产 RTO ≤2 小时按下列预算表计时，不能拿 2.032 秒直接对比：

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
| 20-pg-source | `python scripts/pg_native_source.py --work var/drill/native --archive-dir var/drill/native/wal`（不传 --port，initdb 后自动挑 5434；源集群是本次新建，不是预置实例） | 5.57 秒 | docs/evidence/20-pg-source.log |
| 21-pg-base-backup | `python ops/restore/base_backup.py --env test --backup-dir var/drill/native/backups --json docs/evidence/pg-base-backup.json` | 1.885 秒 | docs/evidence/21-pg-base-backup.log |
| 22-pg-snapshot-source | `python ops/restore/snapshot_source.py --instance source --backend postgres --out var/drill/native/snapshot.json --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.422 秒 | docs/evidence/22-pg-snapshot-source.log |
| 23-pg-target-and-drift | `python scripts/pg_native_drift.py --work var/drill/native --port 5434 --archive-dir var/drill/native/wal` | 2.062 秒 | docs/evidence/23-pg-target-and-drift.log |
| 24-pg-pitr-restore | `python ops/restore/pitr_restore.py --env test --backend postgres --bastion-cidr 10.20.5.0/24 --target-time 2026-12-12T11:13:15+08:00 --new-instance-name pgdrill-031317 --whitelist-out docs/evidence/whitelist-postgres.json --json docs/evidence/pg-pitr-summary.json --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 3.745 秒 | docs/evidence/24-pg-pitr-restore.log |
| 78-ac3-live-whitelist（apply-whitelist） | `python scripts/capture_live_whitelist.py --instance pgdrill-031317 --state-dir var/drill/native/state --backup-dir var/drill/native/backups`（读 pitr_restore 启动前写入的 pg_hba，查服务端 `pg_hba_file_rules` 并实拍） | 3.441 秒 | docs/evidence/78-ac3-live-whitelist.log |
| 26-pg-verify | `python ops/restore/verify_restore.py --snapshot var/drill/native/snapshot.json --instance pgdrill-031317 --backend postgres --out-json docs/evidence/pg-verify.json --out-md docs/evidence/pg-verify.md --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.404 秒 | docs/evidence/26-pg-verify.log |
| 27-pg-break | `python ops/restore/drill_break.py --instance pgdrill-031317 --backend postgres --table audit_events --mode delete-row --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.358 秒 | docs/evidence/27-pg-break.log |
| 28-pg-verify-fail | `python ops/restore/verify_restore.py --snapshot var/drill/native/snapshot.json --instance pgdrill-031317 --backend postgres --out-json docs/evidence/pg-verify-fail.json --out-md docs/evidence/pg-verify-fail.md --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.399 秒 | docs/evidence/28-pg-verify-fail.log |
| 29-pg-delete | `python ops/restore/delete_instance.py --instance pgdrill-031317 --backend postgres --state-dir var/drill/native/state --backup-dir var/drill/native/backups` | 0.566 秒 | docs/evidence/29-pg-delete.log |
| 30-pg-stop-source | `python scripts/pg_native_stop.py --work var/drill/native --port 5434`（停止后删除 source.auth） | 0.391 秒 | docs/evidence/30-pg-stop-source.log |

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
bash ops/restore/delete_instance.sh --instance pgdrill-031317
```

删除实测 `docs/evidence/29-pg-delete.log`：`existed=true`、`status=deleted`、`EXIT=0`；
创建时脚本把同一条命令写进实例的 `meta.json`（`delete_command` 字段）。

## AC3 真实实例取证（非 mock）

白名单不是演练后人工改文件：第 24 步 `pitr_restore.py --bastion-cidr 10.20.5.0/24` 在实例**启动前**
把 `pg_hba.conf` 写成「`local` 管理规则 + `hostnossl` 回环校验通道 + `host all all 10.20.5.0/24
scram-sha-256`」，先做启动前自检（`host` 规则恰好 1 条、地址等于堡垒机网段、无 `0.0.0.0/0`），
不合格就删掉刚复制的 data 目录并退出 3，实例不会起来；启动后再查 `pg_hba_file_rules` 复核，
两份结果都写进实例的 `whitelist.json`。第 78 步 `apply-whitelist` 用
`scripts/capture_live_whitelist.py --instance pgdrill-031317` 读回该 JSON 与运行中服务端规则，
得到唯一的 host 规则：

```
3|host|{all}|{all}|10.20.5.0|255.255.255.0|scram-sha-256
```

日志 `docs/evidence/78-ac3-live-whitelist.log` 保留实例名、端口、`HBA_WRITTEN_BY`、
启动前/启动后自检、查询原文、psql 输出与 6 项断言（`RULE_COUNT 1`、`ASSERT_ADDRESS_BASTION`、
`ASSERT_NETMASK_BASTION`、`ASSERT_AUTH_METHOD`、`ASSERT_NO_WORLD_OPEN`、
`ASSERT_WHITELIST_JSON_AGREES`）；截图 `docs/evidence/screenshots/78-ac3-live-instance.png`
（23982 字节，sha256 `f59a48a00aeec5e66729b41692a9b5f9988f5e5f2d32fcff2233dd799f80de5b`）是该真实
输出的渲染，页头写“pitr_restore --bastion-cidr 自动写入的 pg_hba_file_rules（真实 PG16 实例）”。
它证明的是真实数据面的 HBA 规则；控制面接口桩仍见 `72-cloud-api.log`/`73-ac3-cloud-sg.png`，
不替代本节。

## 附：SQLite 离线复跑（次要，不是主证据）

无 PostgreSQL 的机器可执行 `python scripts/run_evidence.py`，同一套校验口径会跑
`drill-031218`：恢复 0.289 秒（脚本内）/0.448 秒（端到端），白名单同样由 `--bastion-cidr`
写入，PASS 8/8，删 1 行后
FAIL 并点名 `audit_events`。日志见 `docs/evidence/03-pitr-restore.log`、
`docs/evidence/verify-pass.log`、`docs/evidence/verify-fail.log`。

## 附：加密对象内层的 -Fc 归档在真实 PostgreSQL 上恢复

| 项目 | 值 |
| --- | --- |
| 桶对象 | `var/drill/fc-backups/bucket/test/pg-dump-2026-12-12.dump.enc` |
| 解封后格式 | pg_dump 自定义归档（PGDMP），见 32-fc-dump-container.log |
| 恢复到的临时库 | fc-logical-031237（RSTOR4 信封，KEY_ID local:8032e283） |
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
