# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T03:12:32Z
- target_instance: drill-031218 (sqlite)
- snapshot_id: 8e082f2d5f38447a
- snapshot_captured_at: 2026-12-12T03:12:18Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T23:00:00Z / 2026-11-09T23:00:00Z | sha256:2dbfca5613d... / sha256:2dbfca5613d... | **PASS** |
| sites | 8 / 8 | 2026-11-20T01:00:00Z / 2026-11-20T01:00:00Z | sha256:448f794974b... / sha256:448f794974b... | **PASS** |
| members | 52 / 52 | 2026-12-12T02:32:57Z / 2026-12-12T02:32:57Z | sha256:ac9001c7a53... / sha256:ac9001c7a53... | **PASS** |
| resources | 25 / 25 | 2026-12-12T02:18:02Z / 2026-12-12T02:18:02Z | sha256:69fb7462b80... / sha256:69fb7462b80... | **PASS** |
| deals | 30 / 30 | 2026-12-12T00:37:39Z / 2026-12-12T00:37:39Z | sha256:eca2261db1e... / sha256:eca2261db1e... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T03:00:00Z / 2026-12-05T03:00:00Z | sha256:fc79a949c80... / sha256:fc79a949c80... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T23:10:04Z / 2026-12-11T23:10:04Z | sha256:4a59d6b399f... / sha256:4a59d6b399f... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T01:00:00Z / 2026-12-07T01:00:00Z | sha256:8b78094f8c9... / sha256:8b78094f8c9... | **PASS** |

Failed tables: audit_events
