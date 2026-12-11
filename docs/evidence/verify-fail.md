# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T11:20:24Z
- target_instance: drill-112021 (sqlite)
- snapshot_id: 5bbd892cda074563
- snapshot_captured_at: 2026-12-11T11:20:22Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T07:00:00Z / 2026-11-09T07:00:00Z | sha256:7de5948a036... / sha256:7de5948a036... | **PASS** |
| sites | 8 / 8 | 2026-11-19T09:00:00Z / 2026-11-19T09:00:00Z | sha256:8bcfc993b89... / sha256:8bcfc993b89... | **PASS** |
| members | 52 / 52 | 2026-12-11T10:40:56Z / 2026-12-11T10:40:56Z | sha256:5bbc32004e6... / sha256:5bbc32004e6... | **PASS** |
| resources | 25 / 25 | 2026-12-11T10:25:59Z / 2026-12-11T10:25:59Z | sha256:67d6a331576... / sha256:67d6a331576... | **PASS** |
| deals | 30 / 30 | 2026-12-11T08:45:18Z / 2026-12-11T08:45:18Z | sha256:c1b1338e01f... / sha256:c1b1338e01f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T11:00:00Z / 2026-12-04T11:00:00Z | sha256:6b0e8c58247... / sha256:6b0e8c58247... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T07:17:29Z / 2026-12-11T07:17:29Z | sha256:e67c5b22039... / sha256:e67c5b22039... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T09:00:00Z / 2026-12-06T09:00:00Z | sha256:285ed814901... / sha256:285ed814901... | **PASS** |

Failed tables: audit_events
