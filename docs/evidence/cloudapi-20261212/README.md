# 阿里云 OpenAPI 实调取证（2026-12-12 18:16–18:19 CST）

账号 `1087093180530105`（root；`GetCallerIdentity` 返回 `Arn=acs:ram::1087093180530105:root`），地域 `cn-chengdu`。
下列调用均为**真实签名请求**（HMAC-SHA1、`Format=JSON`），响应原文见本目录 `01`–`09` 与 `06b` 的 JSON 文件。

| 步骤 | Action | 结果 |
|---|---|---|
| 01 | `CreateVpc`（10.20.0.0/16） | 200，`vpc-2vcpspjbw3hz6kmx2d0ia` |
| 02 | `CreateVSwitch`（10.20.5.0/24，cn-chengdu-c） | 200，`vsw-2vcmtxxh98fnekjqdngbo`；**堡垒机网段就是该 10.20.5.0/24** |
| 03 | `CreateSecurityGroup` | 200，`sg-2vcerzwurqu5hgavxu5c`，名称 `clawhunt-3175-bastion-only` |
| 04 | `AuthorizeSecurityGroup`（tcp 5432/5432，`SourceCidrIp=10.20.5.0/24`，Priority 1） | 200 |
| 05 | `DescribeSecurityGroupAttribute` | 200，**ingress 只有 1 条**：`10.20.5.0/24 → 5432/TCP`，`NicType=intranet`，无 `0.0.0.0/0`；`SecurityGroupRuleId=sgr-2vcepb0ofrxpqt53c9lv` |
| 06 | `RunInstances`（e-c1m5.large）→ 400 `OperationDenied`；换 u2a-c1m4.large → 403 `InvalidAccountStatus.NotEnoughBalance` | 该账号余额不足，**无法开实例**（原文见 `06-run-instances.json`、`06b-run-instances.json`） |
| 07 | `DeleteSecurityGroup` | 200 |
| 08 | `DeleteVSwitch` | 200 |
| 09 | `DeleteVpc` | 200（首次 400 `DependencyViolation.VSwitch`，等 vSwitch 释放后重试成功） |

RDS OpenAPI 的 `CreateWhitelistTemplate` / `DescribeWhitelistTemplates` 返回 `InvalidAction.NotFound`（该地域/版本不支持），原文见 `rds-*.json`；因此白名单证据采用 ECS 安全组路径。

## 结论与边界

- 云侧白名单这一环**已由真实 OpenAPI 产出**：安全组 `sg-2vcerzwurqu5hgavxu5c` 由 `CreateSecurityGroup` + `AuthorizeSecurityGroup` 创建，`DescribeSecurityGroupAttribute` 回读确认 ingress 唯一来源是 `10.20.5.0/24`。
- **未能在该账号开 ECS 实例**：余额不足（`InvalidAccountStatus.NotEnoughBalance`），所以安全组没有绑定到实例；这是账户额度限制，不是实现限制。
- 本目录上方截图 `92-cloudapi-sg.png` 由云主机上的 headless Chromium 渲染上述真实响应（1180x700、115936 字节）。
- 真实 PG16 的恢复演练在另一台 ECS 上完成（见 `../cloud-run-20261212/`），该链路不依赖这组演示 API 资源。
- 资源已按 `07`–`09` 删除，账号恢复原状（本目录保留删除响应原文）。
