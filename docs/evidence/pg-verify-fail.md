# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T03:45:56Z
- target_instance: pgdrill-034546 (postgres)
- snapshot_id: bc892f3ccc1a407e
- snapshot_captured_at: 2026-12-12T03:45:43Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T21:45:39Z / 2026-11-11T21:45:39Z | sha256:cf5413811c2... / sha256:cf5413811c2... | **PASS** |
| sites | 8 / 8 | 2026-11-21T23:45:39Z / 2026-11-21T23:45:39Z | sha256:9cdf14d28f0... / sha256:9cdf14d28f0... | **PASS** |
| members | 40 / 40 | 2026-12-02T01:45:39Z / 2026-12-02T01:45:39Z | sha256:3b8ea3e7356... / sha256:3b8ea3e7356... | **PASS** |
| resources | 25 / 25 | 2026-12-04T01:45:39Z / 2026-12-04T01:45:39Z | sha256:ac7f76f3ce1... / sha256:ac7f76f3ce1... | **PASS** |
| deals | 30 / 30 | 2026-12-06T01:45:39Z / 2026-12-06T01:45:39Z | sha256:9f3661b50ba... / sha256:9f3661b50ba... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T01:45:39Z / 2026-12-07T01:45:39Z | sha256:2e3d25c87bc... / sha256:2e3d25c87bc... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T01:45:39Z / 2026-12-08T01:45:39Z | sha256:2ddf9a71c96... / sha256:2ddf9a71c96... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T23:45:39Z / 2026-12-08T23:45:39Z | sha256:8c3dc79e5a8... / sha256:8c3dc79e5a8... | **PASS** |

Failed tables: audit_events
