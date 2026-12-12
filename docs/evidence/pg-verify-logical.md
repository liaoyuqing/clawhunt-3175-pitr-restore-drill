# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T08:10:47Z
- target_instance: fc-logical-081038 (postgres)
- snapshot_id: 01f8712272964e96
- snapshot_captured_at: 2026-12-12T08:10:43Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T04:00:00Z / 2026-11-10T04:00:00Z | sha256:74994bbfdda... / sha256:74994bbfdda... | **PASS** |
| sites | 8 / 8 | 2026-11-20T06:00:00Z / 2026-11-20T06:00:00Z | sha256:3ba60bec7c6... / sha256:3ba60bec7c6... | **PASS** |
| members | 52 / 52 | 2026-12-12T07:31:18Z / 2026-12-12T07:31:18Z | sha256:6c8ee303407... / sha256:6c8ee303407... | **PASS** |
| resources | 25 / 25 | 2026-12-12T07:16:24Z / 2026-12-12T07:16:24Z | sha256:57bd0d34623... / sha256:57bd0d34623... | **PASS** |
| deals | 30 / 30 | 2026-12-12T05:36:03Z / 2026-12-12T05:36:03Z | sha256:65f4b190a3f... / sha256:65f4b190a3f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T08:00:00Z / 2026-12-05T08:00:00Z | sha256:c0572b0937e... / sha256:c0572b0937e... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-12T04:08:32Z / 2026-12-12T04:08:32Z | sha256:81ef566f12f... / sha256:81ef566f12f... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T06:00:00Z / 2026-12-07T06:00:00Z | sha256:0e8665479a1... / sha256:0e8665479a1... | **PASS** |

Failed tables: none
