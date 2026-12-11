# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T18:35:27Z
- target_instance: pgdrill-183517 (postgres)
- snapshot_id: edf66c95b1394cca
- snapshot_captured_at: 2026-12-11T18:35:21Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T14:00:00Z / 2026-11-09T14:00:00Z | sha256:727a4a14e0f... / sha256:727a4a14e0f... | **PASS** |
| sites | 8 / 8 | 2026-11-19T16:00:00Z / 2026-11-19T16:00:00Z | sha256:091d7fa05b8... / sha256:091d7fa05b8... | **PASS** |
| members | 52 / 52 | 2026-12-11T17:55:44Z / 2026-12-11T17:55:44Z | sha256:e23a2915be8... / sha256:e23a2915be8... | **PASS** |
| resources | 25 / 25 | 2026-12-11T17:40:42Z / 2026-12-11T17:40:42Z | sha256:99774f03c4c... / sha256:99774f03c4c... | **PASS** |
| deals | 30 / 30 | 2026-12-11T15:59:31Z / 2026-12-11T15:59:31Z | sha256:a8871d3a670... / sha256:a8871d3a670... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T18:00:00Z / 2026-12-04T18:00:00Z | sha256:df9b6fa0278... / sha256:df9b6fa0278... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T14:31:14Z / 2026-12-11T14:31:14Z | sha256:ed56854b8f2... / sha256:ed56854b8f2... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T16:00:00Z / 2026-12-06T16:00:00Z | sha256:81a028d4fc8... / sha256:81a028d4fc8... | **PASS** |

Failed tables: none
