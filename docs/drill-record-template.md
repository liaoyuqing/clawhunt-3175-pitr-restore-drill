# 时间点恢复演练记录模板

> 空白模板。复制本文件内容，填入当次演练，归档到 `docs/evidence/drill-record.md`（不要另建文件名）；
> 本文件本身不填数据，仅作季度演练与审计的固定格式。文末附一页示例，已标注「示例」。

## 1. 填写说明

1. 每次演练（建议每季度 1 次）复制本模板，逐项填写；无内容的项写 `-`，不要留空。
2. 时间一律写 ISO 8601 带偏移，规范写法为北京时间 `+08:00`（如 `2026-12-12T12:21:31+08:00`）；纯 `Z` 按 UTC 解释。
3. 恢复耗时分解必须来自 provider 的 recovery 字段（真实云为 provider API 返回的 recovery 秒数；本机 drill 为 `docs/evidence/pg-pitr-summary.json` 的 `recovery.*` 与 24/25 号日志），不得估算，也不得把接口桩的编排耗时当云恢复耗时：
   `copy_seconds` + `start_seconds` + `pause_seconds` = `total_seconds`（恢复动作；物理实例停在 archive recovery，旧 `promote_wait_seconds` 保留为 0）；
   `duration_seconds` = `total_seconds` + provider/进程开销；外层 `ELAPSED_SECONDS` 再加包装开销；三者不能相加成一个数。
4. 校验结果、不一致表名直接抄 `verify_restore.py` 的输出：`VERDICT`、`FAILED_TABLES`、`TABLE <name> row_count expected=X actual=Y FAIL`。
5. 发现的问题与后续动作必须可追踪（负责人 + 期限）；审批人与签字栏在归档前补齐。
6. 证据文件：`tests.log`、`quickstart.log`、`pg-pitr-summary.json`、`24-pg-pitr-restore.log`、`25-pg-recovery.log`、
   `26-pg-verify.log`、`28-pg-verify-fail.log`、`78-ac3-live-whitelist.log` 及截图，均位于 `docs/evidence/`。

## 2. 演练记录表（空白）

| 字段 | 内容 |
| --- | --- |
| 演练日期 |  |
| 环境 |  |
| 执行人 |  |
| 目标时间点 |  |
| 源实例名 |  |
| 新实例名 |  |
| 基础备份 ID |  |
| 安全组回读 CIDR |  |
| 云侧安全组资源 id / OpenAPI 回读（若有） |  |
| 云控制台/Provider 证据链接（截图或 API 响应 id） |  |
| 恢复耗时分解（provider recovery: copy/start/pause，秒） | `copy_seconds` = ；`start_seconds` = ；`pause_seconds` = ；`total_seconds` = ；`duration_seconds` = ；外层 ELAPSED =  |
| 校验结果 | PASS / FAIL |
| 不一致表名 |  |
| 发现的问题 |  |
| 后续动作 |  |
| 审批人 |  |
| 签字 |  |

## 3. 附加区块（空白）

### 3.1 步骤与耗时

| 步骤 | 命令 | 耗时（秒） | 结果 |
| --- | --- | --- | --- |
| 建源（initdb + 数据） |  |  |  |
| 基础备份 |  |  |  |
| 恢复（PITR） |  |  |  |
| 校验 PASS |  |  |  |
| 制造差异 |  |  |  |
| 校验 FAIL |  |  |  |
| 删除实例 |  |  |  |

### 3.2 恢复配置与白名单

- pg_hba：由 `pitr_restore.sh --bastion-cidr <BASTION_CIDR>` 在实例启动前自动写入并自检；
  `pg_hba_file_rules` 中 host 规则 3 条（回环 2 + 堡垒 1），非回环仅 `<BASTION_CIDR>`，无世界路由。
- 安全组：默认入口 `cloud` 由 API 响应给出安全组，`85-cloud-sg-equal.log` 校验与 whitelist 逐字一致，`86-cloud-sg-check.log` 对真实导出做漂移校验；实例内 `pg_hba` 只是主机层纵深防御。
- 密钥：KEK 在仓库外（`RESTORE_KEK_FILE`）或 KMS 命令；口令只经 `PGPASSWORD`/0600 `PGPASSFILE`；配置 0600 且不含口令。

### 3.3 证据清单

| 文件 | 说明 |
| --- | --- |
|  |  |

## 4. 一页示例（示例，取自 2026-12-12 演练）

> 以下标注「示例」，仅说明填法；真实数据以当次 `docs/evidence/` 为准。

| 字段 | 内容 |
| --- | --- |
| 演练日期 | 2026-12-12（示例） |
| 环境 | 本机 PG16.4 临时实例（示例） |
| 执行人 | 交付演练脚本（示例） |
| 目标时间点 | 2026-12-12T12:21:31.641047+08:00（示例） |
| 源实例名 | 自动 `initdb` 源，端口 5434（示例） |
| 新实例名 | `pgdrill-042133`（示例） |
| 基础备份 ID | `base-20261212T042128Z`（示例） |
| 安全组回读 CIDR | `10.20.5.0/24`，`tcp/5432`，`publicly_accessible: false`，API 响应 `SG_EQUAL: 1`（示例） |
| 云侧安全组资源 id / OpenAPI 回读（若有） | `sg-2vcerzwurqu5hgavxu5c`，`DescribeSecurityGroupAttribute` ingress 仅 1 条；该演示账号余额不足未绑定实例（示例） |
| 云控制台/Provider 证据链接（截图或 API 响应 id） | API 响应 id `cloud-064325`（`cloud-api.json`）+ `screenshots/85-cloud-whitelist-sg.png`；真实云控制台截图接入后补（示例） |
| 恢复耗时分解（provider recovery: copy/start/pause，秒） | copy 1.125 + start 1.203 + pause 0.109 = total 2.437；duration 4.375；外层 4.624（示例；接口桩/本机数据面，非云 RTO） |
| 校验结果 | PASS（示例，8/8 表） |
| 不一致表名 | `-`（示例；删行后为 `audit_events`） |
| 发现的问题 | 无（示例） |
| 后续动作 | 每季度复跑（示例） |
| 审批人 | （示例留空） |
| 签字 | （示例留空） |

示例的校验 FAIL 行：`VERDICT: FAIL`、`FAILED_TABLES: audit_events`、`TABLE audit_events row_count expected=1200 actual=1199 FAIL`、`EXIT=1`。
