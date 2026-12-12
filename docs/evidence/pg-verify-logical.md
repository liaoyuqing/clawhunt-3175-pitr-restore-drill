# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T06:43:54Z
- target_instance: fc-logical-064350 (postgres)
- snapshot_id: 51379b6d7eee4a61
- snapshot_captured_at: 2026-12-12T06:43:52Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T02:00:00Z / 2026-11-10T02:00:00Z | sha256:bbe8ccdd27c... / sha256:bbe8ccdd27c... | **PASS** |
| sites | 8 / 8 | 2026-11-20T04:00:00Z / 2026-11-20T04:00:00Z | sha256:11237684aab... / sha256:11237684aab... | **PASS** |
| members | 52 / 52 | 2026-12-12T06:04:13Z / 2026-12-12T06:04:13Z | sha256:d95c8dfca3f... / sha256:d95c8dfca3f... | **PASS** |
| resources | 25 / 25 | 2026-12-12T05:49:08Z / 2026-12-12T05:49:08Z | sha256:e1c94ec2e11... / sha256:e1c94ec2e11... | **PASS** |
| deals | 30 / 30 | 2026-12-12T04:07:39Z / 2026-12-12T04:07:39Z | sha256:a701ccda372... / sha256:a701ccda372... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T06:00:00Z / 2026-12-05T06:00:00Z | sha256:90f93346732... / sha256:90f93346732... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-12T02:39:07Z / 2026-12-12T02:39:07Z | sha256:e3f27922118... / sha256:e3f27922118... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T04:00:00Z / 2026-12-07T04:00:00Z | sha256:9caf22674d1... / sha256:9caf22674d1... | **PASS** |

Failed tables: none
