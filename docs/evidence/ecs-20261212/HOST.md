# 阿里云 ECS 真实云主机演练（2026-12-12 17:33 CST，重跑终版）

## 主机事实（元数据服务 + 系统命令实取）
| 项 | 值 | 来源 |
|---|---|---|
| instance-id | i-2vc5ian290u0c659erjs | `curl http://100.100.100.200/latest/meta-data/instance-id` |
| hostname | iZ2vc5ian290u0c659erjsZ | `hostname` |
| region | cn-chengdu | `.../meta-data/region-id` |
| image | aliyun_4_x64_20G_alibase_20260430.vhd | `.../meta-data/image-id` |
| OS / kernel | Alibaba Cloud Linux 4 / 6.6.102-5.3.1.alnx4.x86_64 | `uname -a` |
| CPU / RAM | 2 vCPU / 3,645,840 kB | `nproc` / `/proc/meminfo` |
| PostgreSQL | 16.16，/opt/pg16/bin | `psql --version` 等（日志头部逐条打印） |

## 实际执行的命令（在 /opt/repo，原样 clone 自公开仓库，以 postgres 用户运行）
```
git clone --depth 1 https://github.com/liaoyuqing/clawhunt-3175-pitr-restore-drill /opt/repo
chown -R postgres:postgres /opt/repo
su postgres -s /bin/bash -c 'cd /opt/repo && RESTORE_PG_BIN_DIR=/opt/pg16/bin PATH=/opt/pg16/bin:$PATH \
  python3 ops/restore/pg_native_drill.py --work var/drill/native --archive-dir var/drill/archive \
  --bastion-cidr 10.20.5.0/24 --port 5499'
```

## 结果（cloud-run-20261212/ 下为本次运行的原样文件）
- 24-pg-pitr-restore.log：`TARGET_TIME_BEIJING: 2026-12-12T17:33:25+08:00`、`WHITELIST_CIDRS: 10.20.5.0/24`、`DURATION_SECONDS: 0.559`、实例 `pgdrill-093326`。
- 25-pg-recovery.log：真实 WAL 回放（`redo starts at 0/2000028` → `consistent recovery state reached` → `redo done at 0/3001220` → `selected new timeline ID: 2`）。
- 26-pg-verify.log：`VERDICT: PASS`、`READONLY: 1`、`TABLES_PASSED: 8`。
- 27-pg-break.log：`BREAK_MODE: delete-row`、audit_events `ROWS_BEFORE: 1200` → `ROWS_AFTER: 1199`。
- 28-pg-verify-fail.log：`VERDICT: FAIL`、`TABLES_FAILED: 1`、`FAILED_TABLES: audit_events`。
- 29-pg-delete.log：`DELETE_INSTANCE ... status=deleted`、`ELAPSED_SECONDS=0.18`。
- 78-ac3-live-whitelist.log：`ASSERT_WHITELIST_JSON_AGREES: PASS`、`RESULT: PASS`、`SCREENSHOT_SIZE: 1180x495`、`SCREENSHOT_BYTES: 77408`、`SCREENSHOT_SHA256: a0b7f1505a5918e83d0b351de6ab33ef298febc096ec6bdeec7f9e22e9e4abad`。
- 78-ac3-live-instance.png：云主机 headless Chromium 对运行中实例 `pg_hba_file_rules` 实查结果的渲染（装了 Noto Sans SC 字体，中文标题可读），非本机合成。

## 环境补充（可复现所需）
- 云主机默认无中文字体，截图中文会渲染成方框；本次用 `NotoSansSC-Regular.otf` 放进 `/usr/share/fonts/cjk/` 后 `fc-cache -f`。
- headless Chromium：`python3 -m pip install playwright` + `PLAYWRIGHT_BROWSERS_PATH=/opt/pw playwright install chromium`，缺库 `dnf install -y --skip-broken atk at-spi2-atk cups-libs libdrm mesa-libgbm libxkbcommon libxcomposite libXdamage libXrandr libXScrnSaver pango nss alsa-lib`（不含 liberation-fonts）。

## 边界（如实）
- 仍无公有云 OpenAPI 凭证（AK/SK/控制台），「云 API 建实例返回的安全组」只能用订单依赖条款允许的适配器桩；但本次是真实云主机 + 真实 PG16 + 真实 WAL 回放 + 真实 pg_hba_file_rules 截图。