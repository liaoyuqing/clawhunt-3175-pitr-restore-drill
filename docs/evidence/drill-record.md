# 时间点恢复演练记录（test 环境）

本文件由 `scripts/run_evidence.py` 在真实执行后生成，时间均为北京时间。

## 基本信息

| 项目 | 值 |
| --- | --- |
| 演练日期 | 2026-12-11 |
| 环境 | test |
| 后端 | sqlite（本地模拟实例，云 API 由 provider 层替换） |
| 目标时间点 | 2026-12-11T21:21:22+08:00 |
| 目标时间点（UTC） | 2026-12-11T13:21:22Z |
| 临时实例 | drill-132122 |
| 基础备份 | 20261209T130000Z |
| 回放变更数 | 58 |
| 开始 | 2026-12-11T13:21:22Z |
| 结束 | 2026-12-11T13:21:47Z |
| 实际耗时（脚本内计时） | 1.676 秒 |
| 实际耗时（含进程启动） | 2.016 秒 |
| RTO 目标 | 不超过 2 小时，本次远低于上限 |
| 校验结果 | PASS（8/8 张表通过） |
| 白名单 | 仅堡垒机网段 10.20.30.0/24 |
| 失败演示 | 删除 1 行后 FAIL，指出表名 audit_events |

## 执行步骤与耗时

| 步骤 | 命令 | 耗时 | 日志 |
| --- | --- | --- | --- |
| tests | `python -m pytest tests -ra` | 65.933 秒 | docs/evidence/tests.log |
| 00-make-demo-data | `python ops/restore/make_demo_data.py --env test` | 2.871 秒 | docs/evidence/00-make-demo-data.log |
| 01-snapshot-source | `python ops/restore/snapshot_source.py --instance source --out var/drill/snapshot.json` | 0.378 秒 | docs/evidence/01-snapshot-source.log |
| 02-pitr-dry-run | `python ops/restore/pitr_restore.py --env test --target-time 2026-12-11T21:21:22+08:00 --new-instance-name drill-132122 --dry-run --json docs/evidence/dry-run.json` | 0.41 秒 | docs/evidence/02-pitr-dry-run.log |
| 03-pitr-restore | `python ops/restore/pitr_restore.py --env test --target-time 2026-12-11T21:21:22+08:00 --new-instance-name drill-132122 --json docs/evidence/pitr-summary.json` | 2.015 秒 | docs/evidence/03-pitr-restore.log |
| 04-whitelist-check | `python ops/restore/whitelist_check.py --file docs/evidence/whitelist.json` | 0.213 秒 | docs/evidence/04-whitelist-check.log |
| 10-whitelist-screenshots | `python scripts/capture_whitelist.py --whitelist docs/evidence/whitelist.json --out-dir docs/evidence/screenshots` | 16.756 秒 | docs/evidence/10-whitelist-screenshots.log |
| 11-key-permissions | `python scripts/check_key_file.py` | 0.496 秒 | docs/evidence/11-key-permissions.log |
| verify-pass | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance drill-132122 --out-json docs/evidence/verify-pass.json --out-md docs/evidence/verify-pass.md` | 0.261 秒 | docs/evidence/verify-pass.log |
| 05-break-data | `python ops/restore/drill_break.py --instance drill-132122 --table audit_events --mode delete-row` | 0.288 秒 | docs/evidence/05-break-data.log |
| verify-fail | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance drill-132122 --out-json docs/evidence/verify-fail.json --out-md docs/evidence/verify-fail.md` | 0.293 秒 | docs/evidence/verify-fail.log |
| 06-logical-restore | `python ops/restore/logical_restore.py --env test --date 2026-12-11 --new-instance-name logical-132122 --key-file var/drill/dump.key` | 0.377 秒 | docs/evidence/06-logical-restore.log |
| 07-verify-logical | `python ops/restore/verify_restore.py --snapshot var/drill/snapshot.json --instance logical-132122 --out-json docs/evidence/verify-logical.json` | 0.385 秒 | docs/evidence/07-verify-logical.log |
| 08-delete-instance | `python ops/restore/delete_instance.py --instance drill-132122` | 0.246 秒 | docs/evidence/08-delete-instance.log |
| 09-delete-logical | `python ops/restore/delete_instance.py --instance logical-132122` | 0.272 秒 | docs/evidence/09-delete-logical.log |

## 校验输出（PASS）

```
VERDICT: PASS
TABLES_CHECKED: 8
TABLES_FAILED: 0
FAILED_TABLES: -
```

逐表输出见 `docs/evidence/verify-pass.log`。

## 失败演示（人为删 1 行）

```
VERDICT: FAIL
FAILED_TABLES: audit_events
```

完整输出见 `docs/evidence/verify-fail.log`，其中 `TABLE audit_events row_count`
一行给出 expected/actual/FAIL。

## 删除临时实例

```bash
bash ops/restore/delete_instance.sh --instance drill-132122
```

创建时脚本把同一条命令写进实例的 `meta.json`（`delete_command` 字段），
演练结束后必须执行并确认实例已不存在。

## 发现的问题

1. 云 API 不可达：演练使用 provider 层的本地 PostgreSQL / SQLite 实现，
   云侧只保留接口契约（`ops/restore/rlib/providers/cloud_stub.py`），未做真实调用。
2. 逻辑恢复依赖本地桶镜像：`backups/bucket/` 是对象存储的本地替身，
   真实环境需替换为对象存储下载步骤。

## 附加：同一次演练在 PostgreSQL 16 上复跑

| 项目 | 值 |
| --- | --- |
| 临时实例 | pgdrill-132147（独立数据库） |
| 实际耗时 | 5.017 秒（脚本内 4.627 秒） |
| 校验结果 | PASS |
| 连接串（脱敏） | postgresql://postgres:***@<pg-host>:5433/restore_drill_test_pgdrill_132147 |

日志：`docs/evidence/22-pg-pitr-restore.log`、`docs/evidence/23-pg-verify.log`。
白名单文本：`docs/evidence/whitelist-postgres.txt`。

## 附加：加密对象内层的 -Fc 归档在真实 PostgreSQL 上恢复

| 项目 | 值 |
| --- | --- |
| 桶对象 | `var/drill/fc-backups/bucket/test/pg-dump-2026-12-11.dump.enc` |
| 解封后格式 | pg_dump 自定义归档（PGDMP），见 32-fc-dump-container.log |
| 恢复到的临时库 | fc-logical-132204 |
| 恢复后校验 | PASS（8/8 张表通过） |

`pg_restore --list` 的原始输出见 `docs/evidence/pg-restore-list.log`，
逐条恢复与校验见 `docs/evidence/33-fc-logical-restore.log`、
`docs/evidence/34-fc-verify.log`。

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
| 临时实例名 | drill-YYYYMMDD-HHMMSS |
| 删除确认 | 已删除 / 未删除 |
| 发现的问题 | 逐条记录，附日志路径 |
```

## 证据清单

| 文件 | 内容 |
| --- | --- |
| docs/evidence/tests.log | 自动化测试 |
| docs/evidence/verify-pass.log | 一致性校验 PASS |
| docs/evidence/verify-fail.log | 删 1 行后的 FAIL |
| docs/evidence/dry-run.json | --dry-run JSON 摘要 |
| docs/evidence/whitelist.txt | 白名单文本证据 |
| docs/evidence/drill-record.md | 本文件 |
