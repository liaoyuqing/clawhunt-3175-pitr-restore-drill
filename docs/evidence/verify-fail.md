# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T20:59:16Z
- target_instance: drill-205904 (sqlite)
- snapshot_id: d749abf0ee4e478e
- snapshot_captured_at: 2026-12-11T20:59:05Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T16:00:00Z / 2026-11-09T16:00:00Z | sha256:cf41043c085... / sha256:cf41043c085... | **PASS** |
| sites | 8 / 8 | 2026-11-19T18:00:00Z / 2026-11-19T18:00:00Z | sha256:4c532f95be8... / sha256:4c532f95be8... | **PASS** |
| members | 52 / 52 | 2026-12-11T20:19:19Z / 2026-12-11T20:19:19Z | sha256:c822c2f192c... / sha256:c822c2f192c... | **PASS** |
| resources | 25 / 25 | 2026-12-11T20:04:10Z / 2026-12-11T20:04:10Z | sha256:a81e9c4b570... / sha256:a81e9c4b570... | **PASS** |
| deals | 30 / 30 | 2026-12-11T18:22:08Z / 2026-12-11T18:22:08Z | sha256:34df29b1387... / sha256:34df29b1387... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T20:00:00Z / 2026-12-04T20:00:00Z | sha256:7f4313c0bf4... / sha256:7f4313c0bf4... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T16:53:09Z / 2026-12-11T16:53:09Z | sha256:825c4f2dda6... / sha256:825c4f2dda6... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T18:00:00Z / 2026-12-06T18:00:00Z | sha256:28872057e23... / sha256:28872057e23... | **PASS** |

Failed tables: audit_events
