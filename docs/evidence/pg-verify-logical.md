# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T02:28:37Z
- target_instance: fc-logical-022833 (postgres)
- snapshot_id: a1952719f8724a1c
- snapshot_captured_at: 2026-12-12T02:28:35Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T22:00:00Z / 2026-11-09T22:00:00Z | sha256:588c97ddff6... / sha256:588c97ddff6... | **PASS** |
| sites | 8 / 8 | 2026-11-20T00:00:00Z / 2026-11-20T00:00:00Z | sha256:9f8bedc3139... / sha256:9f8bedc3139... | **PASS** |
| members | 52 / 52 | 2026-12-12T01:49:04Z / 2026-12-12T01:49:04Z | sha256:28a4185b136... / sha256:28a4185b136... | **PASS** |
| resources | 25 / 25 | 2026-12-12T01:34:04Z / 2026-12-12T01:34:04Z | sha256:1f8a7683fb0... / sha256:1f8a7683fb0... | **PASS** |
| deals | 30 / 30 | 2026-12-11T23:53:06Z / 2026-12-11T23:53:06Z | sha256:be40e8931ec... / sha256:be40e8931ec... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T02:00:00Z / 2026-12-05T02:00:00Z | sha256:595dcc54f53... / sha256:595dcc54f53... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T22:25:02Z / 2026-12-11T22:25:02Z | sha256:a5d8103623f... / sha256:a5d8103623f... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T00:00:00Z / 2026-12-07T00:00:00Z | sha256:db9a2310d71... / sha256:db9a2310d71... | **PASS** |

Failed tables: none
