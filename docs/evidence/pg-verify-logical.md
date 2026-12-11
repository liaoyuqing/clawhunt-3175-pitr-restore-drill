# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T20:59:43Z
- target_instance: fc-logical-205926 (postgres)
- snapshot_id: 7db02df899ab44dd
- snapshot_captured_at: 2026-12-11T20:59:28Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T16:00:00Z / 2026-11-09T16:00:00Z | sha256:cf41043c085... / sha256:cf41043c085... | **PASS** |
| sites | 8 / 8 | 2026-11-19T18:00:00Z / 2026-11-19T18:00:00Z | sha256:4c532f95be8... / sha256:4c532f95be8... | **PASS** |
| members | 52 / 52 | 2026-12-11T20:19:41Z / 2026-12-11T20:19:41Z | sha256:fdf8a1ddb29... / sha256:fdf8a1ddb29... | **PASS** |
| resources | 25 / 25 | 2026-12-11T20:04:32Z / 2026-12-11T20:04:32Z | sha256:4397596c1d2... / sha256:4397596c1d2... | **PASS** |
| deals | 30 / 30 | 2026-12-11T18:22:29Z / 2026-12-11T18:22:29Z | sha256:86cac8a53c7... / sha256:86cac8a53c7... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T20:00:00Z / 2026-12-04T20:00:00Z | sha256:7f4313c0bf4... / sha256:7f4313c0bf4... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T16:53:29Z / 2026-12-11T16:53:29Z | sha256:5ce324a70b2... / sha256:5ce324a70b2... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T18:00:00Z / 2026-12-06T18:00:00Z | sha256:28872057e23... / sha256:28872057e23... | **PASS** |

Failed tables: none
