# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T07:39:53Z
- target_instance: fc-logical-073948 (postgres)
- snapshot_id: f9d55ef05ebd4b9f
- snapshot_captured_at: 2026-12-12T07:39:51Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T03:00:00Z / 2026-11-10T03:00:00Z | sha256:2aa1f182604... / sha256:2aa1f182604... | **PASS** |
| sites | 8 / 8 | 2026-11-20T05:00:00Z / 2026-11-20T05:00:00Z | sha256:5a9ff981ab6... / sha256:5a9ff981ab6... | **PASS** |
| members | 52 / 52 | 2026-12-12T07:00:13Z / 2026-12-12T07:00:13Z | sha256:2ac73a4eed6... / sha256:2ac73a4eed6... | **PASS** |
| resources | 25 / 25 | 2026-12-12T06:45:10Z / 2026-12-12T06:45:10Z | sha256:49ed26d2e42... / sha256:49ed26d2e42... | **PASS** |
| deals | 30 / 30 | 2026-12-12T05:03:49Z / 2026-12-12T05:03:49Z | sha256:d1a19876aa5... / sha256:d1a19876aa5... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T07:00:00Z / 2026-12-05T07:00:00Z | sha256:be477755847... / sha256:be477755847... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-12T03:35:24Z / 2026-12-12T03:35:24Z | sha256:c5187496940... / sha256:c5187496940... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T05:00:00Z / 2026-12-07T05:00:00Z | sha256:579c39c74f0... / sha256:579c39c74f0... | **PASS** |

Failed tables: none
