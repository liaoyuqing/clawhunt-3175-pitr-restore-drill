# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T13:21:46Z
- target_instance: drill-132122 (sqlite)
- snapshot_id: d71d1b836a7e41e3
- snapshot_captured_at: 2026-12-11T13:21:25Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T09:00:00Z / 2026-11-09T09:00:00Z | sha256:e0288b79fc4... / sha256:e0288b79fc4... | **PASS** |
| sites | 8 / 8 | 2026-11-19T11:00:00Z / 2026-11-19T11:00:00Z | sha256:8c382bb427d... / sha256:8c382bb427d... | **PASS** |
| members | 52 / 52 | 2026-12-11T12:41:57Z / 2026-12-11T12:41:57Z | sha256:67b3babfef5... / sha256:67b3babfef5... | **PASS** |
| resources | 25 / 25 | 2026-12-11T12:26:59Z / 2026-12-11T12:26:59Z | sha256:b302e5793cb... / sha256:b302e5793cb... | **PASS** |
| deals | 30 / 30 | 2026-12-11T10:46:16Z / 2026-12-11T10:46:16Z | sha256:e8b19bdf4f5... / sha256:e8b19bdf4f5... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T13:00:00Z / 2026-12-04T13:00:00Z | sha256:9bc08876955... / sha256:9bc08876955... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T09:18:25Z / 2026-12-11T09:18:25Z | sha256:6596e5aa97f... / sha256:6596e5aa97f... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T11:00:00Z / 2026-12-06T11:00:00Z | sha256:e05728bc06d... / sha256:e05728bc06d... | **PASS** |

Failed tables: audit_events
