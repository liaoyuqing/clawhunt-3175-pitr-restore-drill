# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T04:20:19Z
- target_instance: fc-logical-042016 (postgres)
- snapshot_id: 5e76e44205b641e3
- snapshot_captured_at: 2026-12-12T04:20:17Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T00:00:00Z / 2026-11-10T00:00:00Z | sha256:52de7346377... / sha256:52de7346377... | **PASS** |
| sites | 8 / 8 | 2026-11-20T02:00:00Z / 2026-11-20T02:00:00Z | sha256:ad4380b6fcc... / sha256:ad4380b6fcc... | **PASS** |
| members | 52 / 52 | 2026-12-12T03:40:51Z / 2026-12-12T03:40:51Z | sha256:0f1db67f715... / sha256:0f1db67f715... | **PASS** |
| resources | 25 / 25 | 2026-12-12T03:25:54Z / 2026-12-12T03:25:54Z | sha256:77925a7065b... / sha256:77925a7065b... | **PASS** |
| deals | 30 / 30 | 2026-12-12T01:45:13Z / 2026-12-12T01:45:13Z | sha256:3ae6eff2f45... / sha256:3ae6eff2f45... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T04:00:00Z / 2026-12-05T04:00:00Z | sha256:79c307adaad... / sha256:79c307adaad... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-12T00:17:24Z / 2026-12-12T00:17:24Z | sha256:c0ccff5665e... / sha256:c0ccff5665e... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T02:00:00Z / 2026-12-07T02:00:00Z | sha256:960b8d0a843... / sha256:960b8d0a843... | **PASS** |

Failed tables: none
