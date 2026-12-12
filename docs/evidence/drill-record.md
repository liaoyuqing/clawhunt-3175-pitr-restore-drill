# 时间点恢复演练记录（test 环境）

本文件汇总 2026-12-12 在阿里云 ECS（cn-chengdu）上的真实执行输出：默认入口 `pitr_restore.sh --backend cloud`（控制面云 API 适配器 + 真实 PostgreSQL 16.16 数据面），以及同一数据面的主机级原生 WAL 复核。时间均为北京时间。AC3 的安全组来自 API 响应（83/85/86）与真实阿里云 OpenAPI 取证（`../cloudapi-20261212/`），实例内 `pg_hba` 取证见 78/84。

## 基本信息（主演练：云主机 PG16 原生 PITR）

| 项目 | 值 |
| --- | --- |
| 演练日期 | 2026-12-12 |
| 环境 | test |
| 主机 / 版本 | 阿里云 ECS i-2vc5ian290u0c659erjs / PostgreSQL 16.16（/opt/pg16/bin） |
| 后端 | 物理基础备份 + 归档 WAL 回放，`recovery_target_action=pause`（恢复态物理只读） |
| 目标时间点 | 2026-12-12T18:20:55+08:00（UTC 10:20:55Z） |
| 临时实例 | pgdrill-102057（独立 data 目录，initdb 自动建源，源端口 5499；pg_hba 由 pitr_restore 启动前写入） |
| 基础备份 | base-20261212T102055Z（`pg_basebackup -X stream`，0.364 秒 / 48650190 字节 / 1301 文件） |
| 恢复动作分段 | `copy_seconds` 0.112 + `start_seconds` 0.316 + `pause_seconds` 0.017 = `total_seconds` 0.445 秒；`replay_seconds` 0.333 = 0.316 + 0.017，不重复计入 |
| 恢复耗时（进程端到端） | 24 号外层 `ELAPSED_SECONDS=0.67` = `duration_seconds` 0.573 + 0.097 包装开销 |
| RTO 目标 | 不超过 2 小时；这里的 0.445 秒只是**恢复动作**实测，不是生产 RTO |
| 校验结果 | PASS（8/8 张表通过） |
| 白名单 | 实例内 `pg_hba.conf` 仅堡垒段 10.20.5.0/24 一条非回环 host 规则（另 2 条回环 + 1 条 local）；启动前自检、启动后 `pg_hba_file_rules` 复核（24/78） |
| 失败演示 | 只改快照预期（`--snapshot-only`），删 1 行后 FAIL，指出表名 audit_events |

### 恢复分段的可推导字段

| 字段 | 实测值 | 关系 |
| --- | --- | --- |
| `recovery.copy_seconds` | 0.112 | 复制基础备份 |
| `recovery.start_seconds` | 0.316 | 启动新实例到可连 |
| `recovery.pause_seconds` | 0.017 | 等到 `pg_is_wal_replay_paused()` 为真 |
| `recovery.promote_wait_seconds` | 0.0 | pause 模式不 promote |
| `recovery.replay_seconds` | 0.333 | = 0.316 + 0.017 |
| `recovery.total_seconds` | 0.445 | = 0.112 + 0.316 + 0.017 |
| `duration_seconds` | 0.573 | provider 端到端 = 0.445 + 0.128；24 号外层 `ELAPSED_SECONDS=0.67` |

### 三个计时口径（不是同一量级）

| 口径 | 值 | 组成 | 来源 |
| --- | --- | --- | --- |
| ① 编排墙钟（11 步合计） | 8.408 秒 | 20 建源 1.349 + 21 备份 0.626 + 22 快照 0.243 + 23 漂移 1.548 + 24 恢复 0.67 + 78 白名单取证 2.527 + 26 校验 0.325 + 27 删行 0.057 + 28 FAIL 0.236 + 29 删实例 0.682 + 30 停源 0.145 | 每步日志末行 `ELAPSED_SECONDS=`；`pg-native-summary.json` 的 `steps[].elapsed` |
| ② 恢复动作（复制/启动/pause） | 0.445 秒 | `copy_seconds` 0.112 + `start_seconds` 0.316 + `pause_seconds` 0.017 | `pg-pitr-summary.json` 的 `recovery.*` |
| ③ 恢复进程端到端 | 0.67 秒 | ② 0.445 + 0.128 provider/进程开销；`duration_seconds` 0.573 = 0.445 + 0.128，外层再加 0.097 | 24 号 `DURATION_SECONDS: 0.573`、`ELAPSED_SECONDS=0.67` |

②③ 都只是 ① 里 24 号那一步的细分；不能把 8.408 与 0.445 相加。对外报“整轮演练耗时”用 ①，“恢复动作耗时”用 ②，“恢复进程耗时”用 ③。

### 演练实测与生产 RTO 的关系

`recovery.total_seconds` 0.445 秒只是同机、同版本、备份已在本地时的恢复动作，**不含**审批、从备份库取回、目标实例/网络准备、DNS/连接切换、业务验收，也不含单独的 26 号一致性校验。生产 RTO ≤2 小时按下列预算表计时，不能拿 0.445 秒直接对比：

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

## 只读是物理强制，不是会话 GUC

恢复使用 `recovery_target_action=pause`，实例停在归档恢复态；`verify_restore.py` 先查 `pg_is_in_recovery()`，再真实尝试写入并捕获服务端拒绝。26/28 号原文均有：

```
READONLY_ENFORCED_BY: archive recovery pause
PG_IS_IN_RECOVERY: t
WRITE_ATTEMPT: INSERT audit_events (id) VALUES ('readonly-probe')
WRITE_REJECTED: cannot execute INSERT in a read-only transaction
READONLY_ASSERT: PASS
```

## 校验输出（PASS / FAIL）

26 号：`VERDICT: PASS`、`TABLES_CHECKED: 8`、`TABLES_PASSED: 8`、`FAILED_TABLES: -`、`EXIT=0`。

28 号：`VERDICT: FAIL`、`TABLES_PASSED: 7`、`TABLES_FAILED: 1`、`TABLE audit_events row_count expected=1200 actual=1199 FAIL`、`FAILED_TABLES: audit_events`、`EXIT=1`；其余 7 表 PASS。

删行只改快照预期（27 号 `BREAK_TARGET: snapshot`、`SNAPSHOT_MUTATED: 1`），恢复实例保持只读、未被写过。

## 删除临时实例与停源

29 号：`DELETE_INSTANCE instance=pgdrill-102057 backend=postgres existed=true status=deleted`、`ELAPSED_SECONDS=0.682`；30 号：`SOURCE_STOPPED: 1`、`SOURCE_PGPASS_FILE_REMOVED: 1`、`ELAPSED_SECONDS=0.145`。

## 默认云 API 路径（AC1/AC3 主路径）

`pitr_restore.sh --env test ...` 不指定 `--backend` 时走 `cloud`：调用 `cloud_stub.py` 的 `rds:RestoreDBInstanceToPointInTime` 控制面适配器建临时实例；设 `RESTORE_CLOUD_UNDERLYING=postgres` 时数据面由同版本 PG16 真实 `pg_basebackup` + 归档 WAL 回放。请求与响应原文见 83 号与 `cloud-api.json`：

| 项目 | 值 |
| --- | --- |
| 实例 | cloud-102417 |
| 目标时间点 | 2026-12-12T18:24:16+08:00（UTC 10:24:16Z） |
| 基础备份 | base-20261212T102415Z |
| 数据面 | postgres16-native（真实 PG16.16） |
| 安全组（API 响应） | `sg-cloud-102417`，policy `bastion-only`，ingress 仅 `tcp/5432 10.20.5.0/24`，egress 空，`publicly_accessible: false` |
| 恢复动作 | 0.444 秒 = 0.110 + 0.316 + 0.018（`recovery.total_seconds`） |
| 脚本内 | `duration_seconds` 0.572 秒 |
| 创建到删除 | 83 创建 4.407 秒（脚本内 4.352）+ 87 收尾 0.735 秒（脚本内 0.687） |
| 校验 | 创建后 `VERDICT: PASS` 8/8；删 1 行后 `VERDICT: FAIL`，`FAILED_TABLES: audit_events` |
| 删除 | `CLOUD_DELETE_EXIT: 0`，`RESULT: PASS` |

安全组不是本地手写的：`cloud-whitelist.json` 的 `security_group` 直接来自 API 响应（`WHITELIST_SG_SOURCE: cloud API response (POST /instances)`），85 号 `SG_EQUAL: 1` 证明逐字相等；86 号对 AWS `describe-security-groups` 形状导出做漂移校验（`EXPECTED_RULES: 1`、`MATCHED_RULES: 1`、`DRIFT_COUNT: 0`、`SECURITY_GROUP_RESULT: PASS`）。帧图 85 为 1180x1191 / 129582 字节 / sha256 `9a7403d13135351d670fbced35d88dcacb16e7da1b2cfdef9daf0c2bf3006e2a`；84 实例内 `pg_hba_file_rules` 为 1180x495 / 77319 字节 / sha256 `9056975cba984c2aa537c2101b81e48c716d8774e3742e0a897dc8e0229cd59f`。

## 云侧白名单的真实阿里云 OpenAPI 取证

账号 `1087093180530105`（cn-chengdu）用真实签名请求创建 VPC `vpc-2vcpspjbw3hz6kmx2d0ia`（10.20.0.0/16）、交换机 `vsw-2vcmtxxh98fnekjqdngbo`（10.20.5.0/24）与安全组 `sg-2vcerzwurqu5hgavxu5c`，授权唯一 ingress `tcp/5432/5432 ← 10.20.5.0/24`（Priority 1），`DescribeSecurityGroupAttribute` 回读只有 1 条、无 `0.0.0.0/0`、`NicType=intranet`。资源已删除，账号恢复原状；原文见 `../cloudapi-20261212/01`–`09`，截图 `../screenshots/92-cloudapi-sg.png`（1180x700 / 115936 字节 / sha256 `5836632522370a67dca420ed0070670205cd87e382b0be35edd0b768bdf9b534`）。

边界：该账号余额不足（`InvalidAccountStatus.NotEnoughBalance`），未能开 ECS 实例，安全组未绑定实例；这是账户额度限制。真实 PG16 恢复演练在另一台 ECS 上完成（29 号日志），两者相互独立。

## 证据清单（本次云上运行）

| 文件 | 内容 |
| --- | --- |
| docs/evidence/ecs-20261212/24-pg-pitr-restore.log | 云上恢复、`DURATION_SECONDS: 0.573`、实例与白名单 |
| docs/evidence/ecs-20261212/25-pg-recovery.log | 真实 WAL 回放摘录（4 行） |
| docs/evidence/ecs-20261212/26-pg-verify.log | PASS 8/8 + 物理只读机器行 |
| docs/evidence/ecs-20261212/28-pg-verify-fail.log | FAIL 点名 audit_events + 物理只读机器行 |
| docs/evidence/ecs-20261212/29-pg-delete.log / 30-pg-stop-source.log | 删除实例 / 停源 |
| docs/evidence/ecs-20261212/78-ac3-live-whitelist.log | 运行中实例 `pg_hba_file_rules` 与 7 断言 |
| docs/evidence/screenshots/78-ac3-live-instance-ecs.png | 云主机实拍（1180x495 / 76799 字节 / sha256 `c64a4931…f3d782`） |
| docs/evidence/83-cloud-default-restore.log | 云 API 请求/响应、`CREATE_ELAPSED_SECONDS: 4.352`、PASS 8/8 |
| docs/evidence/84-cloud-pg-hba.log | 云 API 实例内 `pg_hba_file_rules` 7 断言 PASS |
| docs/evidence/85-cloud-sg-equal.log / 86-cloud-sg-check.log | `SG_EQUAL: 1` / `DRIFT_COUNT: 0` |
| docs/evidence/87-cloud-finish.log | snapshot-only 删行 → FAIL → 删除实例 |
| docs/evidence/cloudapi-20261212/ | 真实阿里云 OpenAPI 创建/回读/删除原文与 README |
| docs/evidence/screenshots/92-cloudapi-sg.png | 真实 OpenAPI 安全组响应渲染（1180x700 / 115936 字节） |
