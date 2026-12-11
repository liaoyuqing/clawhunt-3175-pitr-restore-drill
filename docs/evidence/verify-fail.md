# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T20:06:24Z
- target_instance: drill-200557 (sqlite)
- snapshot_id: b331b35c18884cef
- snapshot_captured_at: 2026-12-11T20:05:58Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T16:00:00Z / 2026-11-09T16:00:00Z | sha256:cf41043c085... / sha256:cf41043c085... | **PASS** |
| sites | 8 / 8 | 2026-11-19T18:00:00Z / 2026-11-19T18:00:00Z | sha256:4c532f95be8... / sha256:4c532f95be8... | **PASS** |
| members | 52 / 52 | 2026-12-11T19:26:39Z / 2026-12-11T19:26:39Z | sha256:09dd880b150... / sha256:09dd880b150... | **PASS** |
| resources | 25 / 25 | 2026-12-11T19:11:46Z / 2026-12-11T19:11:46Z | sha256:ab3d9ea3b13... / sha256:ab3d9ea3b13... | **PASS** |
| deals | 30 / 30 | 2026-12-11T17:31:36Z / 2026-12-11T17:31:36Z | sha256:88c83d9649d... / sha256:88c83d9649d... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T20:00:00Z / 2026-12-04T20:00:00Z | sha256:7f4313c0bf4... / sha256:7f4313c0bf4... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T16:04:13Z / 2026-12-11T16:04:13Z | sha256:f5734a8b8f3... / sha256:f5734a8b8f3... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T18:00:00Z / 2026-12-06T18:00:00Z | sha256:28872057e23... / sha256:28872057e23... | **PASS** |

Failed tables: audit_events
