# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T20:59:22Z
- target_instance: pgdrill-205917 (postgres)
- snapshot_id: 0454ae197e1d4f0f
- snapshot_captured_at: 2026-12-11T20:59:19Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T16:00:00Z / 2026-11-09T16:00:00Z | sha256:cf41043c085... / sha256:cf41043c085... | **PASS** |
| sites | 8 / 8 | 2026-11-19T18:00:00Z / 2026-11-19T18:00:00Z | sha256:4c532f95be8... / sha256:4c532f95be8... | **PASS** |
| members | 52 / 52 | 2026-12-11T20:19:32Z / 2026-12-11T20:19:32Z | sha256:f3aedaa7204... / sha256:f3aedaa7204... | **PASS** |
| resources | 25 / 25 | 2026-12-11T20:04:23Z / 2026-12-11T20:04:23Z | sha256:93a7b2ef232... / sha256:93a7b2ef232... | **PASS** |
| deals | 30 / 30 | 2026-12-11T18:22:21Z / 2026-12-11T18:22:21Z | sha256:4ba15402735... / sha256:4ba15402735... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T20:00:00Z / 2026-12-04T20:00:00Z | sha256:7f4313c0bf4... / sha256:7f4313c0bf4... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T16:53:20Z / 2026-12-11T16:53:20Z | sha256:e48645feb56... / sha256:e48645feb56... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T18:00:00Z / 2026-12-06T18:00:00Z | sha256:28872057e23... / sha256:28872057e23... | **PASS** |

Failed tables: none
