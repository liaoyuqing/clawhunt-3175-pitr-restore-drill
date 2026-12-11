# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T22:42:28Z
- target_instance: drill-224209 (sqlite)
- snapshot_id: e3ba78853cf243b1
- snapshot_captured_at: 2026-12-11T22:42:11Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T18:00:00Z / 2026-11-09T18:00:00Z | sha256:5fefdedc273... / sha256:5fefdedc273... | **PASS** |
| sites | 8 / 8 | 2026-11-19T20:00:00Z / 2026-11-19T20:00:00Z | sha256:bbcced7d4f0... / sha256:bbcced7d4f0... | **PASS** |
| members | 52 / 52 | 2026-12-11T22:02:33Z / 2026-12-11T22:02:33Z | sha256:5bdf65c6973... / sha256:5bdf65c6973... | **PASS** |
| resources | 25 / 25 | 2026-12-11T21:47:29Z / 2026-12-11T21:47:29Z | sha256:4f70ab51606... / sha256:4f70ab51606... | **PASS** |
| deals | 30 / 30 | 2026-12-11T20:06:03Z / 2026-12-11T20:06:03Z | sha256:043463fd2bd... / sha256:043463fd2bd... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T22:00:00Z / 2026-12-04T22:00:00Z | sha256:f74efd2d88c... / sha256:f74efd2d88c... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T18:37:34Z / 2026-12-11T18:37:34Z | sha256:614d99d45f8... / sha256:614d99d45f8... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T20:00:00Z / 2026-12-06T20:00:00Z | sha256:5052dc5f231... / sha256:5052dc5f231... | **PASS** |

Failed tables: audit_events
