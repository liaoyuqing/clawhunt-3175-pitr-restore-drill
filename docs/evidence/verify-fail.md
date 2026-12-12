# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T03:44:29Z
- target_instance: drill-034413 (sqlite)
- snapshot_id: 9bf98f2c82244ccb
- snapshot_captured_at: 2026-12-12T03:44:14Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T23:00:00Z / 2026-11-09T23:00:00Z | sha256:2dbfca5613d... / sha256:2dbfca5613d... | **PASS** |
| sites | 8 / 8 | 2026-11-20T01:00:00Z / 2026-11-20T01:00:00Z | sha256:448f794974b... / sha256:448f794974b... | **PASS** |
| members | 52 / 52 | 2026-12-12T03:04:36Z / 2026-12-12T03:04:36Z | sha256:939cce2ebff... / sha256:939cce2ebff... | **PASS** |
| resources | 25 / 25 | 2026-12-12T02:49:31Z / 2026-12-12T02:49:31Z | sha256:38fa6ed9bd9... / sha256:38fa6ed9bd9... | **PASS** |
| deals | 30 / 30 | 2026-12-12T01:08:01Z / 2026-12-12T01:08:01Z | sha256:5188a47bb89... / sha256:5188a47bb89... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T03:00:00Z / 2026-12-05T03:00:00Z | sha256:fc79a949c80... / sha256:fc79a949c80... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T23:39:28Z / 2026-12-11T23:39:28Z | sha256:af6c423b2f4... / sha256:af6c423b2f4... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T01:00:00Z / 2026-12-07T01:00:00Z | sha256:8b78094f8c9... / sha256:8b78094f8c9... | **PASS** |

Failed tables: audit_events
