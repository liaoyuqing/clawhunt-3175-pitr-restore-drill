# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T03:44:40Z
- target_instance: fc-logical-034436 (postgres)
- snapshot_id: 929409755fae4030
- snapshot_captured_at: 2026-12-12T03:44:38Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T23:00:00Z / 2026-11-09T23:00:00Z | sha256:2dbfca5613d... / sha256:2dbfca5613d... | **PASS** |
| sites | 8 / 8 | 2026-11-20T01:00:00Z / 2026-11-20T01:00:00Z | sha256:448f794974b... / sha256:448f794974b... | **PASS** |
| members | 52 / 52 | 2026-12-12T03:04:59Z / 2026-12-12T03:04:59Z | sha256:d923edec292... / sha256:d923edec292... | **PASS** |
| resources | 25 / 25 | 2026-12-12T02:49:54Z / 2026-12-12T02:49:54Z | sha256:135c6a3f402... / sha256:135c6a3f402... | **PASS** |
| deals | 30 / 30 | 2026-12-12T01:08:23Z / 2026-12-12T01:08:23Z | sha256:edcc7408e40... / sha256:edcc7408e40... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T03:00:00Z / 2026-12-05T03:00:00Z | sha256:fc79a949c80... / sha256:fc79a949c80... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T23:39:49Z / 2026-12-11T23:39:49Z | sha256:01a143a2350... / sha256:01a143a2350... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T01:00:00Z / 2026-12-07T01:00:00Z | sha256:8b78094f8c9... / sha256:8b78094f8c9... | **PASS** |

Failed tables: none
