# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T07:41:41Z
- target_instance: pgdrill-074122 (postgres)
- snapshot_id: 9bf61877ce19478d
- snapshot_captured_at: 2026-12-12T07:41:19Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T01:41:09Z / 2026-11-12T01:41:09Z | sha256:8d9ecb591bd... / sha256:8d9ecb591bd... | **PASS** |
| sites | 8 / 8 | 2026-11-22T03:41:09Z / 2026-11-22T03:41:09Z | sha256:e61b41c3c17... / sha256:e61b41c3c17... | **PASS** |
| members | 40 / 40 | 2026-12-02T05:41:09Z / 2026-12-02T05:41:09Z | sha256:8b737c4228a... / sha256:8b737c4228a... | **PASS** |
| resources | 25 / 25 | 2026-12-04T05:41:09Z / 2026-12-04T05:41:09Z | sha256:6bbf105b5c7... / sha256:6bbf105b5c7... | **PASS** |
| deals | 30 / 30 | 2026-12-06T05:41:09Z / 2026-12-06T05:41:09Z | sha256:f3d9391175d... / sha256:f3d9391175d... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T05:41:09Z / 2026-12-07T05:41:09Z | sha256:5147a9fc680... / sha256:5147a9fc680... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T05:41:09Z / 2026-12-08T05:41:09Z | sha256:8649c6a5ab5... / sha256:8649c6a5ab5... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T03:41:09Z / 2026-12-09T03:41:09Z | sha256:172a2b1b8c1... / sha256:172a2b1b8c1... | **PASS** |

Failed tables: audit_events
