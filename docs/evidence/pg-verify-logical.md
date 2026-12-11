# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T19:21:16Z
- target_instance: fc-logical-192109 (postgres)
- snapshot_id: 342bb1d562194085
- snapshot_captured_at: 2026-12-11T19:21:12Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T15:00:00Z / 2026-11-09T15:00:00Z | sha256:e3be896b6c7... / sha256:e3be896b6c7... | **PASS** |
| sites | 8 / 8 | 2026-11-19T17:00:00Z / 2026-11-19T17:00:00Z | sha256:544a447c502... / sha256:544a447c502... | **PASS** |
| members | 52 / 52 | 2026-12-11T18:41:44Z / 2026-12-11T18:41:44Z | sha256:5e5ccbbafc1... / sha256:5e5ccbbafc1... | **PASS** |
| resources | 25 / 25 | 2026-12-11T18:26:46Z / 2026-12-11T18:26:46Z | sha256:f0e8da141b2... / sha256:f0e8da141b2... | **PASS** |
| deals | 30 / 30 | 2026-12-11T16:46:04Z / 2026-12-11T16:46:04Z | sha256:2be69475df4... / sha256:2be69475df4... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T19:00:00Z / 2026-12-04T19:00:00Z | sha256:2ecf71df12a... / sha256:2ecf71df12a... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T15:18:13Z / 2026-12-11T15:18:13Z | sha256:9119cd89abc... / sha256:9119cd89abc... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T17:00:00Z / 2026-12-06T17:00:00Z | sha256:f93a14fb512... / sha256:f93a14fb512... | **PASS** |

Failed tables: none
