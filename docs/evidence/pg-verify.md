# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T20:06:31Z
- target_instance: pgdrill-200625 (postgres)
- snapshot_id: 7103bc4d5bd64a20
- snapshot_captured_at: 2026-12-11T20:06:27Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T16:00:00Z / 2026-11-09T16:00:00Z | sha256:cf41043c085... / sha256:cf41043c085... | **PASS** |
| sites | 8 / 8 | 2026-11-19T18:00:00Z / 2026-11-19T18:00:00Z | sha256:4c532f95be8... / sha256:4c532f95be8... | **PASS** |
| members | 52 / 52 | 2026-12-11T19:27:07Z / 2026-12-11T19:27:07Z | sha256:2835ba9b67c... / sha256:2835ba9b67c... | **PASS** |
| resources | 25 / 25 | 2026-12-11T19:12:14Z / 2026-12-11T19:12:14Z | sha256:913c68778e2... / sha256:913c68778e2... | **PASS** |
| deals | 30 / 30 | 2026-12-11T17:32:03Z / 2026-12-11T17:32:03Z | sha256:219f32b721d... / sha256:219f32b721d... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T20:00:00Z / 2026-12-04T20:00:00Z | sha256:7f4313c0bf4... / sha256:7f4313c0bf4... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T16:04:39Z / 2026-12-11T16:04:39Z | sha256:58575049165... / sha256:58575049165... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T18:00:00Z / 2026-12-06T18:00:00Z | sha256:28872057e23... / sha256:28872057e23... | **PASS** |

Failed tables: none
