# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T19:21:05Z
- target_instance: pgdrill-192100 (postgres)
- snapshot_id: 5f01563f426d4edf
- snapshot_captured_at: 2026-12-11T19:21:02Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T15:00:00Z / 2026-11-09T15:00:00Z | sha256:e3be896b6c7... / sha256:e3be896b6c7... | **PASS** |
| sites | 8 / 8 | 2026-11-19T17:00:00Z / 2026-11-19T17:00:00Z | sha256:544a447c502... / sha256:544a447c502... | **PASS** |
| members | 52 / 52 | 2026-12-11T18:41:35Z / 2026-12-11T18:41:35Z | sha256:fcfbd312c7a... / sha256:fcfbd312c7a... | **PASS** |
| resources | 25 / 25 | 2026-12-11T18:26:37Z / 2026-12-11T18:26:37Z | sha256:56d78de80b0... / sha256:56d78de80b0... | **PASS** |
| deals | 30 / 30 | 2026-12-11T16:45:55Z / 2026-12-11T16:45:55Z | sha256:fc728f84ff2... / sha256:fc728f84ff2... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T19:00:00Z / 2026-12-04T19:00:00Z | sha256:2ecf71df12a... / sha256:2ecf71df12a... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T15:18:05Z / 2026-12-11T15:18:05Z | sha256:d28a2d9ea18... / sha256:d28a2d9ea18... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T17:00:00Z / 2026-12-06T17:00:00Z | sha256:f93a14fb512... / sha256:f93a14fb512... | **PASS** |

Failed tables: none
