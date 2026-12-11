# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T22:42:46Z
- target_instance: fc-logical-224240 (postgres)
- snapshot_id: 292e6694c5ce45e7
- snapshot_captured_at: 2026-12-11T22:42:43Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T18:00:00Z / 2026-11-09T18:00:00Z | sha256:5fefdedc273... / sha256:5fefdedc273... | **PASS** |
| sites | 8 / 8 | 2026-11-19T20:00:00Z / 2026-11-19T20:00:00Z | sha256:bbcced7d4f0... / sha256:bbcced7d4f0... | **PASS** |
| members | 52 / 52 | 2026-12-11T22:03:04Z / 2026-12-11T22:03:04Z | sha256:e6b768f983c... / sha256:e6b768f983c... | **PASS** |
| resources | 25 / 25 | 2026-12-11T21:47:59Z / 2026-12-11T21:47:59Z | sha256:fdfa1928e43... / sha256:fdfa1928e43... | **PASS** |
| deals | 30 / 30 | 2026-12-11T20:06:32Z / 2026-12-11T20:06:32Z | sha256:7dd4a8052df... / sha256:7dd4a8052df... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T22:00:00Z / 2026-12-04T22:00:00Z | sha256:f74efd2d88c... / sha256:f74efd2d88c... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T18:38:02Z / 2026-12-11T18:38:02Z | sha256:5bcfca6597c... / sha256:5bcfca6597c... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T20:00:00Z / 2026-12-06T20:00:00Z | sha256:5052dc5f231... / sha256:5052dc5f231... | **PASS** |

Failed tables: none
