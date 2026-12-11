# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T21:29:25Z
- target_instance: pgdrill-212915 (postgres)
- snapshot_id: 33bf2da045644ea0
- snapshot_captured_at: 2026-12-11T21:29:12Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T15:29:05Z / 2026-11-11T15:29:05Z | sha256:da22334cc35... / sha256:da22334cc35... | **PASS** |
| sites | 8 / 8 | 2026-11-21T17:29:05Z / 2026-11-21T17:29:05Z | sha256:75107c52764... / sha256:75107c52764... | **PASS** |
| members | 40 / 40 | 2026-12-01T19:29:05Z / 2026-12-01T19:29:05Z | sha256:8c1667180bd... / sha256:8c1667180bd... | **PASS** |
| resources | 25 / 25 | 2026-12-03T19:29:05Z / 2026-12-03T19:29:05Z | sha256:2e8fc71d5ff... / sha256:2e8fc71d5ff... | **PASS** |
| deals | 30 / 30 | 2026-12-05T19:29:05Z / 2026-12-05T19:29:05Z | sha256:85e8c887f02... / sha256:85e8c887f02... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-06T19:29:05Z / 2026-12-06T19:29:05Z | sha256:2c2bf63dbbc... / sha256:2c2bf63dbbc... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-07T19:29:05Z / 2026-12-07T19:29:05Z | sha256:9b11866ce1c... / sha256:9b11866ce1c... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T17:29:05Z / 2026-12-08T17:29:05Z | sha256:c3ea992982a... / sha256:c3ea992982a... | **PASS** |

Failed tables: audit_events
