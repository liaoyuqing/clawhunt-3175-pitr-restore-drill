# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T13:22:14Z
- target_instance: fc-logical-132204 (postgres)
- snapshot_id: f95b6e7d4ca14fb5
- snapshot_captured_at: 2026-12-11T13:22:08Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T09:00:00Z / 2026-11-09T09:00:00Z | sha256:e0288b79fc4... / sha256:e0288b79fc4... | **PASS** |
| sites | 8 / 8 | 2026-11-19T11:00:00Z / 2026-11-19T11:00:00Z | sha256:8c382bb427d... / sha256:8c382bb427d... | **PASS** |
| members | 52 / 52 | 2026-12-11T12:42:38Z / 2026-12-11T12:42:38Z | sha256:46dac5d18d2... / sha256:46dac5d18d2... | **PASS** |
| resources | 25 / 25 | 2026-12-11T12:27:40Z / 2026-12-11T12:27:40Z | sha256:9218b294e03... / sha256:9218b294e03... | **PASS** |
| deals | 30 / 30 | 2026-12-11T10:46:56Z / 2026-12-11T10:46:56Z | sha256:f980f0cd030... / sha256:f980f0cd030... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T13:00:00Z / 2026-12-04T13:00:00Z | sha256:9bc08876955... / sha256:9bc08876955... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T09:19:04Z / 2026-12-11T09:19:04Z | sha256:c7439672ee2... / sha256:c7439672ee2... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T11:00:00Z / 2026-12-06T11:00:00Z | sha256:e05728bc06d... / sha256:e05728bc06d... | **PASS** |

Failed tables: none
