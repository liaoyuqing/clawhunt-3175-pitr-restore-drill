# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T21:28:04Z
- target_instance: fc-logical-212757 (postgres)
- snapshot_id: fb5002c7d95540fc
- snapshot_captured_at: 2026-12-11T21:27:59Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T17:00:00Z / 2026-11-09T17:00:00Z | sha256:3d12270311b... / sha256:3d12270311b... | **PASS** |
| sites | 8 / 8 | 2026-11-19T19:00:00Z / 2026-11-19T19:00:00Z | sha256:ba5b971aaea... / sha256:ba5b971aaea... | **PASS** |
| members | 52 / 52 | 2026-12-11T20:48:28Z / 2026-12-11T20:48:28Z | sha256:a4753a158a8... / sha256:a4753a158a8... | **PASS** |
| resources | 25 / 25 | 2026-12-11T20:33:28Z / 2026-12-11T20:33:28Z | sha256:3e2382bc712... / sha256:3e2382bc712... | **PASS** |
| deals | 30 / 30 | 2026-12-11T18:52:32Z / 2026-12-11T18:52:32Z | sha256:03bfc6f9165... / sha256:03bfc6f9165... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T21:00:00Z / 2026-12-04T21:00:00Z | sha256:354b7dad892... / sha256:354b7dad892... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T17:24:29Z / 2026-12-11T17:24:29Z | sha256:0677bdd0371... / sha256:0677bdd0371... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T19:00:00Z / 2026-12-06T19:00:00Z | sha256:3a65b3d4657... / sha256:3a65b3d4657... | **PASS** |

Failed tables: none
