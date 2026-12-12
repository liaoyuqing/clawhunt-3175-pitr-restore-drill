# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T06:43:09Z
- target_instance: drill-064257 (sqlite)
- snapshot_id: e125705f7781404a
- snapshot_captured_at: 2026-12-12T06:42:58Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T02:00:00Z / 2026-11-10T02:00:00Z | sha256:bbe8ccdd27c... / sha256:bbe8ccdd27c... | **PASS** |
| sites | 8 / 8 | 2026-11-20T04:00:00Z / 2026-11-20T04:00:00Z | sha256:11237684aab... / sha256:11237684aab... | **PASS** |
| members | 52 / 52 | 2026-12-12T06:03:21Z / 2026-12-12T06:03:21Z | sha256:f98f4b014cd... / sha256:f98f4b014cd... | **PASS** |
| resources | 25 / 25 | 2026-12-12T05:48:16Z / 2026-12-12T05:48:16Z | sha256:9a32ac70c7a... / sha256:9a32ac70c7a... | **PASS** |
| deals | 30 / 30 | 2026-12-12T04:06:48Z / 2026-12-12T04:06:48Z | sha256:8b16ef29c1f... / sha256:8b16ef29c1f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T06:00:00Z / 2026-12-05T06:00:00Z | sha256:90f93346732... / sha256:90f93346732... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-12T02:38:18Z / 2026-12-12T02:38:18Z | sha256:c2c51062438... / sha256:c2c51062438... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T04:00:00Z / 2026-12-07T04:00:00Z | sha256:9caf22674d1... / sha256:9caf22674d1... | **PASS** |

Failed tables: audit_events
