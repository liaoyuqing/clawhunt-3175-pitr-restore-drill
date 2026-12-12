# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T06:19:13Z
- target_instance: fc-logical-061905 (postgres)
- snapshot_id: 38ccb1c0de404f4f
- snapshot_captured_at: 2026-12-12T06:19:09Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T02:00:00Z / 2026-11-10T02:00:00Z | sha256:bbe8ccdd27c... / sha256:bbe8ccdd27c... | **PASS** |
| sites | 8 / 8 | 2026-11-20T04:00:00Z / 2026-11-20T04:00:00Z | sha256:11237684aab... / sha256:11237684aab... | **PASS** |
| members | 52 / 52 | 2026-12-12T05:39:41Z / 2026-12-12T05:39:41Z | sha256:774ad4e5b62... / sha256:774ad4e5b62... | **PASS** |
| resources | 25 / 25 | 2026-12-12T05:24:44Z / 2026-12-12T05:24:44Z | sha256:f80a65d7003... / sha256:f80a65d7003... | **PASS** |
| deals | 30 / 30 | 2026-12-12T03:44:06Z / 2026-12-12T03:44:06Z | sha256:c9767949f8f... / sha256:c9767949f8f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T06:00:00Z / 2026-12-05T06:00:00Z | sha256:90f93346732... / sha256:90f93346732... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-12T02:16:19Z / 2026-12-12T02:16:19Z | sha256:59bf71b2655... / sha256:59bf71b2655... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T04:00:00Z / 2026-12-07T04:00:00Z | sha256:9caf22674d1... / sha256:9caf22674d1... | **PASS** |

Failed tables: none
