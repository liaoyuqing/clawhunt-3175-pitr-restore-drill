# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T00:35:05Z
- target_instance: fc-logical-003502 (postgres)
- snapshot_id: 005f69ae8c2346e8
- snapshot_captured_at: 2026-12-12T00:35:03Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T20:00:00Z / 2026-11-09T20:00:00Z | sha256:e3de6a339b1... / sha256:e3de6a339b1... | **PASS** |
| sites | 8 / 8 | 2026-11-19T22:00:00Z / 2026-11-19T22:00:00Z | sha256:af86ed19910... / sha256:af86ed19910... | **PASS** |
| members | 52 / 52 | 2026-12-11T23:55:30Z / 2026-12-11T23:55:30Z | sha256:36fd1e5e0b8... / sha256:36fd1e5e0b8... | **PASS** |
| resources | 25 / 25 | 2026-12-11T23:40:28Z / 2026-12-11T23:40:28Z | sha256:3db977795ec... / sha256:3db977795ec... | **PASS** |
| deals | 30 / 30 | 2026-12-11T21:59:16Z / 2026-12-11T21:59:16Z | sha256:4b8269c285f... / sha256:4b8269c285f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T00:00:00Z / 2026-12-05T00:00:00Z | sha256:ccbd4e66cea... / sha256:ccbd4e66cea... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T20:31:00Z / 2026-12-11T20:31:00Z | sha256:7e4677d9f7c... / sha256:7e4677d9f7c... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T22:00:00Z / 2026-12-06T22:00:00Z | sha256:2bf30e2b987... / sha256:2bf30e2b987... | **PASS** |

Failed tables: none
