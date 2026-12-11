# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T10:09:49Z
- target_instance: pgdrill-100935 (postgres)
- snapshot_id: 144bd89514ea4343
- snapshot_captured_at: 2026-12-11T10:09:40Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T06:00:00Z / 2026-11-09T06:00:00Z | sha256:756912fba8c... / sha256:756912fba8c... | **PASS** |
| sites | 8 / 8 | 2026-11-19T08:00:00Z / 2026-11-19T08:00:00Z | sha256:64df017ddc6... / sha256:64df017ddc6... | **PASS** |
| members | 52 / 52 | 2026-12-11T09:30:16Z / 2026-12-11T09:30:16Z | sha256:03e2e66203f... / sha256:03e2e66203f... | **PASS** |
| resources | 25 / 25 | 2026-12-11T09:15:21Z / 2026-12-11T09:15:21Z | sha256:8015b8018ac... / sha256:8015b8018ac... | **PASS** |
| deals | 30 / 30 | 2026-12-11T07:35:04Z / 2026-12-11T07:35:04Z | sha256:064ac5b4160... / sha256:064ac5b4160... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T10:00:00Z / 2026-12-04T10:00:00Z | sha256:15a712846de... / sha256:15a712846de... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T06:07:34Z / 2026-12-11T06:07:34Z | sha256:1ba12807e6e... / sha256:1ba12807e6e... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T08:00:00Z / 2026-12-06T08:00:00Z | sha256:259ff353870... / sha256:259ff353870... | **PASS** |

Failed tables: none
