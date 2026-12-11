# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T18:35:55Z
- target_instance: fc-logical-183538 (postgres)
- snapshot_id: 02d8fb8c978f4057
- snapshot_captured_at: 2026-12-11T18:35:44Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T14:00:00Z / 2026-11-09T14:00:00Z | sha256:727a4a14e0f... / sha256:727a4a14e0f... | **PASS** |
| sites | 8 / 8 | 2026-11-19T16:00:00Z / 2026-11-19T16:00:00Z | sha256:091d7fa05b8... / sha256:091d7fa05b8... | **PASS** |
| members | 52 / 52 | 2026-12-11T17:56:05Z / 2026-12-11T17:56:05Z | sha256:d528fbbff14... / sha256:d528fbbff14... | **PASS** |
| resources | 25 / 25 | 2026-12-11T17:41:03Z / 2026-12-11T17:41:03Z | sha256:32892728e08... / sha256:32892728e08... | **PASS** |
| deals | 30 / 30 | 2026-12-11T15:59:51Z / 2026-12-11T15:59:51Z | sha256:acc85d00a93... / sha256:acc85d00a93... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T18:00:00Z / 2026-12-04T18:00:00Z | sha256:df9b6fa0278... / sha256:df9b6fa0278... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T14:31:34Z / 2026-12-11T14:31:34Z | sha256:9da85975101... / sha256:9da85975101... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T16:00:00Z / 2026-12-06T16:00:00Z | sha256:81a028d4fc8... / sha256:81a028d4fc8... | **PASS** |

Failed tables: none
