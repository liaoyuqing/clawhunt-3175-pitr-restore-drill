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

最小的零前置验证（不需要 PostgreSQL、不需要云账号、不需要任何已有状态）：

```bash
python examples/quickstart.py
# QUICKSTART source_rows=8 snapshot_ok=1 verdict_pass=PASS verdict_fail=FAIL failed_table=audit_events cleanup=1
# QUICKSTART_EXIT=0
```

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
  verify_restore.py     # 一致性校验：行数 / max(updated_at) / 前 1000 行哈希
  logical_restore.sh    # 入口：下载并解密逻辑 dump，恢复到临时库
  delete_instance.sh    # 入口：删除临时实例
  snapshot_source.py    # 演练前拍源实例快照
  whitelist_check.py    # 断言白名单只含堡垒机网段
  drill_break.py        # 演练用：故意破坏数据，验证 FAIL 路径
  make_demo_data.py     # 生成虚构数据集 / 基础备份 / 变更日志 / 源实例
  tables.yml            # 参与比对的目标表与主键、时间列、哈希行数
  rlib/                 # 全部逻辑（provider 层、回放、快照、报告、加密、文件清理）
docs/
  restore-drill.md      # 演练手册（每季度一次）
  evidence/             # 最近一次演练的全部日志与报告
examples/quickstart.py  # 零前置最小样例（临时目录自建库，独立入口）
scripts/run_evidence.py # 一键复跑整场演练并重建证据
tests/                  # pytest 用例
```

## 后端

provider 层把「云控制面」与「数据面」分开，同一套校验逻辑可用于三种后端：

| 后端 | 用途 | 临时实例是什么 |
| --- | --- | --- |
| `sqlite`（默认） | 零依赖复现，任何人 clone 后可直接跑通 | `var/restore/instances/<name>/instance.db` |
| `postgres` | 真 PostgreSQL 16 | 同一实例上的独立数据库 `restore_drill_<env>_<name>` |
| `cloud` | **接口占位**，无数据面 | 仅生成计划与资源描述，需 `--allow-simulated` |

选择方式：`--backend postgres`，或环境变量 `RESTORE_BACKEND`。

## 诚实声明（mock 面）

* 云厂商 API 在本单环境不可达。`ops/restore/rlib/providers/cloud_stub.py` 只是
  控制面**接口契约**（创建/删除/白名单/脱敏连接串），不会真的调用云 API，
  且没有数据面：对它跑一致性校验会直接报 `backend_error`。
* 本次实测走的是 `sqlite`（默认）与真实 `postgres` 16.16 两个后端，
  两者用同一份 Python 校验代码、同一份 `tables.yml`。
* 对象存储同样是本地替身：`backups/bucket/` 代替 backups 桶，
  `logical_restore.py` 从该目录取 `<日期>` 的对象；换成真实对象存储时只替换取对象那一步。
* 数据集是虚构的（`make_demo_data.py`，固定随机种子），不含任何真实用户数据。

## 环境变量

```text
RESTORE_BACKEND=sqlite|postgres|cloud
RESTORE_STATE_DIR=var/restore          # 临时实例落盘位置
RESTORE_BACKUP_DIR=backups             # 基础备份与桶镜像
RESTORE_BASTION_CIDRS=10.20.30.0/24    # 允许的堡垒机网段（逗号分隔）
RESTORE_RETENTION_DAYS=7               # 可恢复窗口
RESTORE_HEAD_ROWS=1000                 # 每表哈希行数
RESTORE_PG_HOST / RESTORE_PG_PORT / RESTORE_PG_USER / RESTORE_PG_PASSWORD / RESTORE_PG_ADMIN_DB
RESTORE_PG_DB_PREFIX=restore_drill_
RESTORE_DUMP_KEY=...                   # dump 口令，或改用 --key-file / --dump-key
```

凭据只从环境变量或 `--key-file` 读取，不写进仓库任何文件，也不出现在日志里。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 成功 / 校验 PASS |
| 1 | 校验 FAIL（数据不一致）或操作失败 |
| 2 | 用法或参数错误（含目标时间不可解析、超保留窗、未来时间） |
| 3 | 同名临时实例已存在（幂等拒绝，绝不复用） |
| 4 | 后端 / 连接问题 |
| 5 | 白名单含堡垒机网段以外的地址 |

## 复现整场演练

```bash
pip install -r requirements.txt
python examples/quickstart.py           # 零前置最小样例（脚本内 0.07 秒）
python scripts/run_evidence.py          # 重建 docs/evidence/ 下的全部日志
python -m pytest tests -ra              # 27 个用例，其中 1 个需 RESTORE_PG_* 才跑 PostgreSQL 端到端
```

`scripts/run_evidence.py` 会依次执行：生成数据 → 拍快照 → dry-run → 恢复 →
白名单检查 → 校验 PASS → 删 1 行 → 校验 FAIL → 逻辑恢复 → 删除临时实例，
并把每步的真实输出写入 `docs/evidence/`（首行是实际命令，末行是 `EXIT=n`）。
