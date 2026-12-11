# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T13:22:01Z
- target_instance: pgdrill-132147 (postgres)
- snapshot_id: 7201ba28d9414533
- snapshot_captured_at: 2026-12-11T13:21:53Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T09:00:00Z / 2026-11-09T09:00:00Z | sha256:e0288b79fc4... / sha256:e0288b79fc4... | **PASS** |
| sites | 8 / 8 | 2026-11-19T11:00:00Z / 2026-11-19T11:00:00Z | sha256:8c382bb427d... / sha256:8c382bb427d... | **PASS** |
| members | 52 / 52 | 2026-12-11T12:42:21Z / 2026-12-11T12:42:21Z | sha256:ad2b1a46a5a... / sha256:ad2b1a46a5a... | **PASS** |
| resources | 25 / 25 | 2026-12-11T12:27:23Z / 2026-12-11T12:27:23Z | sha256:32e8fbb5cdf... / sha256:32e8fbb5cdf... | **PASS** |
| deals | 30 / 30 | 2026-12-11T10:46:40Z / 2026-12-11T10:46:40Z | sha256:71e6256f706... / sha256:71e6256f706... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T13:00:00Z / 2026-12-04T13:00:00Z | sha256:9bc08876955... / sha256:9bc08876955... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T09:18:48Z / 2026-12-11T09:18:48Z | sha256:54b754c674e... / sha256:54b754c674e... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T11:00:00Z / 2026-12-06T11:00:00Z | sha256:e05728bc06d... / sha256:e05728bc06d... | **PASS** |

Failed tables: none
