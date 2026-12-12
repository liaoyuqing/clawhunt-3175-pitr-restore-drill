# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T00:34:56Z
- target_instance: drill-003442 (sqlite)
- snapshot_id: 6d43631ae7f94025
- snapshot_captured_at: 2026-12-12T00:34:43Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T20:00:00Z / 2026-11-09T20:00:00Z | sha256:e3de6a339b1... / sha256:e3de6a339b1... | **PASS** |
| sites | 8 / 8 | 2026-11-19T22:00:00Z / 2026-11-19T22:00:00Z | sha256:af86ed19910... / sha256:af86ed19910... | **PASS** |
| members | 52 / 52 | 2026-12-11T23:55:10Z / 2026-12-11T23:55:10Z | sha256:01486d9d142... / sha256:01486d9d142... | **PASS** |
| resources | 25 / 25 | 2026-12-11T23:40:08Z / 2026-12-11T23:40:08Z | sha256:e6019f1a942... / sha256:e6019f1a942... | **PASS** |
| deals | 30 / 30 | 2026-12-11T21:58:57Z / 2026-12-11T21:58:57Z | sha256:4e29a3d5154... / sha256:4e29a3d5154... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T00:00:00Z / 2026-12-05T00:00:00Z | sha256:ccbd4e66cea... / sha256:ccbd4e66cea... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T20:30:42Z / 2026-12-11T20:30:42Z | sha256:e0cfd91c856... / sha256:e0cfd91c856... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T22:00:00Z / 2026-12-06T22:00:00Z | sha256:2bf30e2b987... / sha256:2bf30e2b987... | **PASS** |

Failed tables: audit_events
