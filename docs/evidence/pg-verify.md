# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T11:20:38Z
- target_instance: pgdrill-112025 (postgres)
- snapshot_id: e057e97be08b4c8a
- snapshot_captured_at: 2026-12-11T11:20:31Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T07:00:00Z / 2026-11-09T07:00:00Z | sha256:7de5948a036... / sha256:7de5948a036... | **PASS** |
| sites | 8 / 8 | 2026-11-19T09:00:00Z / 2026-11-19T09:00:00Z | sha256:8bcfc993b89... / sha256:8bcfc993b89... | **PASS** |
| members | 52 / 52 | 2026-12-11T10:41:00Z / 2026-12-11T10:41:00Z | sha256:574c180d81c... / sha256:574c180d81c... | **PASS** |
| resources | 25 / 25 | 2026-12-11T10:26:03Z / 2026-12-11T10:26:03Z | sha256:b4eb56725a0... / sha256:b4eb56725a0... | **PASS** |
| deals | 30 / 30 | 2026-12-11T08:45:22Z / 2026-12-11T08:45:22Z | sha256:d8f165a9f7d... / sha256:d8f165a9f7d... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T11:00:00Z / 2026-12-04T11:00:00Z | sha256:6b0e8c58247... / sha256:6b0e8c58247... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T07:17:33Z / 2026-12-11T07:17:33Z | sha256:e13003b9034... / sha256:e13003b9034... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T09:00:00Z / 2026-12-06T09:00:00Z | sha256:285ed814901... / sha256:285ed814901... | **PASS** |

Failed tables: none
