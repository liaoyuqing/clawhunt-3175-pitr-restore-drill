# 数据库时间点恢复（PITR）演练手册

| 项目 | 内容 |
| --- | --- |
| 适用系统 | 会员空间平台（orgs / sites / members / resources / deals / knowledge_docs / audit_events / ai_tools） |
| 频率 | **每季度 1 次**，建议在季末最后一个周三的变更窗口内执行 |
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
- [ ] 堡垒机网段已确认（默认 `10.20.30.0/24`），无需临时放通公网；
- [ ] 已通知值班群：本次会在 test 建一个临时实例，`drill-` 前缀；
- [ ] 记录开始时间（UTC 与北京时间各一份）。

## 3. 分步操作

下文命令均在仓库根目录执行，`<TARGET>` 为北京时间 ISO 8601（例：`2026-12-11T13:33:17+08:00`），
`<DRILL>` 为临时实例名（例：`drill-20261211`，小写字母/数字/短横线）。

| # | 步骤 | 命令 | 预计耗时 | 本次实测 |
| --- | --- | --- | --- | --- |
| 1 | 拍源实例快照（演练前基准） | `python ops/restore/snapshot_source.py --instance source --out var/drill/snapshot.json` | < 1 秒 | 0.169 秒 |
| 2 | 试运行，只看计划不动数据 | `bash ops/restore/pitr_restore.sh --env test --target-time <TARGET> --new-instance-name <DRILL> --dry-run --json docs/evidence/dry-run.json` | < 1 秒 | 0.144 秒 |
| 3 | **正式恢复**到新临时实例 | `bash ops/restore/pitr_restore.sh --env test --target-time <TARGET> --new-instance-name <DRILL> --json docs/evidence/pitr-summary.json` | 1–3 分钟（随数据量） | 0.927 秒 |
| 4 | 断言白名单只有堡垒机网段 | `python ops/restore/whitelist_check.py --file var/restore/instances/<DRILL>/whitelist.json` | < 1 秒 | 0.108 秒 |
| 5 | 一致性校验（PASS 判据） | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance <DRILL> --out-json docs/evidence/verify-pass.json --out-md docs/evidence/verify-pass.md` | 1–5 分钟 | 0.175 秒 |
| 6 | 负向演示：删 1 行 | `python ops/restore/drill_break.py --instance <DRILL> --table audit_events --mode delete-row` | < 1 秒 | 0.127 秒 |
| 7 | 校验必须 FAIL 并指出表名 | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance <DRILL> --out-json docs/evidence/verify-fail.json` | 1–5 分钟 | 0.127 秒 |
| 8 | 逻辑恢复抽检（可选） | `bash ops/restore/logical_restore.sh --env test --date <YYYY-MM-DD> --new-instance-name <DRILL>-logical --key-file var/drill/dump.key` | 1–5 分钟 | 0.143 秒 |
| 9 | 删除临时实例 | `bash ops/restore/delete_instance.sh --instance <DRILL>` | < 1 秒 | 0.097 秒 |
| 10 | 填写演练记录（第 7 节模板） | — | 5 分钟 | — |

步骤 3 的 JSON 摘要含 `instance`、`target_time.utc/beijing`、`duration_seconds`、
`whitelist.allowed_cidrs`、`dsn_masked`（口令/主机已脱敏），直接抄进演练记录。

## 4. RTO 的判定

- **计时起点**：执行步骤 3 的那一秒（人按下回车）。
- **计时终点**：步骤 5 输出 `VERDICT: PASS`。
- **判据**：终点 − 起点 ≤ 2 小时。超时视为演练不通过，需写复盘。
- 参考量级：本次 test 环境 8 张表 / 1227 行审计日志，恢复 0.927 秒、
  校验 0.175 秒，全流程（含人工确认）约 3 分钟；PostgreSQL 16 上恢复 4.508 秒。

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

## 6. 失败处理

| 现象 | 处理 |
| --- | --- |
| `EXIT=3` 同名实例已存在 | 说明上次演练没清理；先删再重跑，脚本拒绝复用同名实例 |
| `EXIT=2` 目标时间不可解析 / 超保留窗 / 在未来 | 改时间点重试，不要改保留窗绕过 |
| `EXIT=5` 白名单越界 | 检查 `RESTORE_BASTION_CIDRS`，严禁放通 `0.0.0.0/0` |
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
cloud 后端只会删除控制面包裹，不会触碰原实例。

## 8. 演练记录模板

复制下表填完后归档到 `docs/evidence/drill-record.md`（不要新建文件名）：

```markdown
| 项目 | 值 |
| --- | --- |
| 日期 | YYYY-MM-DD（北京时间） |
| 执行人 / 复核人 | 姓名 / 姓名 |
| 环境 | test / staging / prod |
| 后端 | sqlite / postgres |
| 目标时间点 | YYYY-MM-DDTHH:MM:SS+08:00 |
| 临时实例名 | drill-YYYYMMDD-HHMMSS |
| 基础备份 ID | 例如 20261209T050000Z |
| 回放变更数 | 来自 JSON 摘要 replay.total |
| 开始 / 结束 | UTC 时间 |
| 实际耗时 | 秒（脚本内计时 / 含进程启动） |
| 校验结果 | PASS / FAIL（FAIL 列出表名） |
| 白名单 | 仅 <堡垒机网段>，附 whitelist.txt |
| 删除确认 | 已删除 / 未删除 |
| 发现的问题 | 逐条，附日志路径 |
```

## 9. 留档

每次演练把 `docs/evidence/` 整体提交（或随工单附件），至少包含：

- `tests.log`、`verify-pass.log`、`verify-fail.log`、`dry-run.json`、`whitelist.txt`、`drill-record.md`；
- 失败时的 `verify-fail.json` 与对应表名；
- 删除命令的执行输出。

季度复盘只看两个数：**恢复耗时**与 **FAILED_TABLES 是否为空**。
