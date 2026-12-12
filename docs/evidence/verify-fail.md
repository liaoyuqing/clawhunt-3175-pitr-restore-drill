# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T07:38:46Z
- target_instance: drill-073821 (sqlite)
- snapshot_id: de8fd054e3eb4919
- snapshot_captured_at: 2026-12-12T07:38:23Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T03:00:00Z / 2026-11-10T03:00:00Z | sha256:2aa1f182604... / sha256:2aa1f182604... | **PASS** |
| sites | 8 / 8 | 2026-11-20T05:00:00Z / 2026-11-20T05:00:00Z | sha256:5a9ff981ab6... / sha256:5a9ff981ab6... | **PASS** |
| members | 52 / 52 | 2026-12-12T06:58:48Z / 2026-12-12T06:58:48Z | sha256:50b965b76b5... / sha256:50b965b76b5... | **PASS** |
| resources | 25 / 25 | 2026-12-12T06:43:45Z / 2026-12-12T06:43:45Z | sha256:b582e11d1e8... / sha256:b582e11d1e8... | **PASS** |
| deals | 30 / 30 | 2026-12-12T05:02:27Z / 2026-12-12T05:02:27Z | sha256:6a438d38b54... / sha256:6a438d38b54... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T07:00:00Z / 2026-12-05T07:00:00Z | sha256:be477755847... / sha256:be477755847... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-12T03:34:05Z / 2026-12-12T03:34:05Z | sha256:1eb182e34d3... / sha256:1eb182e34d3... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T05:00:00Z / 2026-12-07T05:00:00Z | sha256:579c39c74f0... / sha256:579c39c74f0... | **PASS** |

Failed tables: audit_events
