# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T20:06:47Z
- target_instance: fc-logical-200636 (postgres)
- snapshot_id: a5264e43cfc34c01
- snapshot_captured_at: 2026-12-11T20:06:39Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T16:00:00Z / 2026-11-09T16:00:00Z | sha256:cf41043c085... / sha256:cf41043c085... | **PASS** |
| sites | 8 / 8 | 2026-11-19T18:00:00Z / 2026-11-19T18:00:00Z | sha256:4c532f95be8... / sha256:4c532f95be8... | **PASS** |
| members | 52 / 52 | 2026-12-11T19:27:18Z / 2026-12-11T19:27:18Z | sha256:530499bef92... / sha256:530499bef92... | **PASS** |
| resources | 25 / 25 | 2026-12-11T19:12:25Z / 2026-12-11T19:12:25Z | sha256:8aee5133de0... / sha256:8aee5133de0... | **PASS** |
| deals | 30 / 30 | 2026-12-11T17:32:13Z / 2026-12-11T17:32:13Z | sha256:c9b11ece162... / sha256:c9b11ece162... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T20:00:00Z / 2026-12-04T20:00:00Z | sha256:7f4313c0bf4... / sha256:7f4313c0bf4... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T16:04:49Z / 2026-12-11T16:04:49Z | sha256:25694dd18b2... / sha256:25694dd18b2... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T18:00:00Z / 2026-12-06T18:00:00Z | sha256:28872057e23... / sha256:28872057e23... | **PASS** |

Failed tables: none
