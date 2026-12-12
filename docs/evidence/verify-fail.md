# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T04:20:11Z
- target_instance: drill-041950 (sqlite)
- snapshot_id: 60af55ed33114baf
- snapshot_captured_at: 2026-12-12T04:19:51Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T00:00:00Z / 2026-11-10T00:00:00Z | sha256:52de7346377... / sha256:52de7346377... | **PASS** |
| sites | 8 / 8 | 2026-11-20T02:00:00Z / 2026-11-20T02:00:00Z | sha256:ad4380b6fcc... / sha256:ad4380b6fcc... | **PASS** |
| members | 52 / 52 | 2026-12-12T03:40:26Z / 2026-12-12T03:40:26Z | sha256:510b5c6af6d... / sha256:510b5c6af6d... | **PASS** |
| resources | 25 / 25 | 2026-12-12T03:25:29Z / 2026-12-12T03:25:29Z | sha256:7ae415cc9b7... / sha256:7ae415cc9b7... | **PASS** |
| deals | 30 / 30 | 2026-12-12T01:44:50Z / 2026-12-12T01:44:50Z | sha256:f641bc02e3f... / sha256:f641bc02e3f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T04:00:00Z / 2026-12-05T04:00:00Z | sha256:79c307adaad... / sha256:79c307adaad... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-12T00:17:01Z / 2026-12-12T00:17:01Z | sha256:d99581e0df7... / sha256:d99581e0df7... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T02:00:00Z / 2026-12-07T02:00:00Z | sha256:960b8d0a843... / sha256:960b8d0a843... | **PASS** |

Failed tables: audit_events
