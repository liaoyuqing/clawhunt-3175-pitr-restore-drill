# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T06:21:19Z
- target_instance: pgdrill-062102 (postgres)
- snapshot_id: 2633ae9e3b54432d
- snapshot_captured_at: 2026-12-12T06:20:58Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T00:20:52Z / 2026-11-12T00:20:52Z | sha256:10db5ef417b... / sha256:10db5ef417b... | **PASS** |
| sites | 8 / 8 | 2026-11-22T02:20:52Z / 2026-11-22T02:20:52Z | sha256:3448fb0e5bd... / sha256:3448fb0e5bd... | **PASS** |
| members | 40 / 40 | 2026-12-02T04:20:52Z / 2026-12-02T04:20:52Z | sha256:7d34a9fc798... / sha256:7d34a9fc798... | **PASS** |
| resources | 25 / 25 | 2026-12-04T04:20:52Z / 2026-12-04T04:20:52Z | sha256:ad603f1644d... / sha256:ad603f1644d... | **PASS** |
| deals | 30 / 30 | 2026-12-06T04:20:52Z / 2026-12-06T04:20:52Z | sha256:0282dba5fe8... / sha256:0282dba5fe8... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T04:20:52Z / 2026-12-07T04:20:52Z | sha256:5ec531cbc65... / sha256:5ec531cbc65... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T04:20:52Z / 2026-12-08T04:20:52Z | sha256:253bc39b73c... / sha256:253bc39b73c... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T02:20:52Z / 2026-12-09T02:20:52Z | sha256:90c0dc642cf... / sha256:90c0dc642cf... | **PASS** |

Failed tables: audit_events
