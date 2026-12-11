# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T21:27:45Z
- target_instance: drill-212729 (sqlite)
- snapshot_id: c69a973127bc4950
- snapshot_captured_at: 2026-12-11T21:27:30Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T17:00:00Z / 2026-11-09T17:00:00Z | sha256:3d12270311b... / sha256:3d12270311b... | **PASS** |
| sites | 8 / 8 | 2026-11-19T19:00:00Z / 2026-11-19T19:00:00Z | sha256:ba5b971aaea... / sha256:ba5b971aaea... | **PASS** |
| members | 52 / 52 | 2026-12-11T20:48:00Z / 2026-12-11T20:48:00Z | sha256:69972491c8b... / sha256:69972491c8b... | **PASS** |
| resources | 25 / 25 | 2026-12-11T20:33:01Z / 2026-12-11T20:33:01Z | sha256:3880f35ca51... / sha256:3880f35ca51... | **PASS** |
| deals | 30 / 30 | 2026-12-11T18:52:05Z / 2026-12-11T18:52:05Z | sha256:27fb5531ebf... / sha256:27fb5531ebf... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T21:00:00Z / 2026-12-04T21:00:00Z | sha256:354b7dad892... / sha256:354b7dad892... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T17:24:03Z / 2026-12-11T17:24:03Z | sha256:9e7523f29cd... / sha256:9e7523f29cd... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T19:00:00Z / 2026-12-06T19:00:00Z | sha256:3a65b3d4657... / sha256:3a65b3d4657... | **PASS** |

Failed tables: audit_events
