# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T02:28:26Z
- target_instance: drill-022805 (sqlite)
- snapshot_id: a6999df480ca4217
- snapshot_captured_at: 2026-12-12T02:28:07Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T22:00:00Z / 2026-11-09T22:00:00Z | sha256:588c97ddff6... / sha256:588c97ddff6... | **PASS** |
| sites | 8 / 8 | 2026-11-20T00:00:00Z / 2026-11-20T00:00:00Z | sha256:9f8bedc3139... / sha256:9f8bedc3139... | **PASS** |
| members | 52 / 52 | 2026-12-12T01:48:36Z / 2026-12-12T01:48:36Z | sha256:0c1db6b636c... / sha256:0c1db6b636c... | **PASS** |
| resources | 25 / 25 | 2026-12-12T01:33:36Z / 2026-12-12T01:33:36Z | sha256:5ff4c2a3870... / sha256:5ff4c2a3870... | **PASS** |
| deals | 30 / 30 | 2026-12-11T23:52:40Z / 2026-12-11T23:52:40Z | sha256:1b9b86e6f57... / sha256:1b9b86e6f57... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T02:00:00Z / 2026-12-05T02:00:00Z | sha256:595dcc54f53... / sha256:595dcc54f53... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T22:24:36Z / 2026-12-11T22:24:36Z | sha256:026267e738a... / sha256:026267e738a... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T00:00:00Z / 2026-12-07T00:00:00Z | sha256:db9a2310d71... / sha256:db9a2310d71... | **PASS** |

Failed tables: audit_events
