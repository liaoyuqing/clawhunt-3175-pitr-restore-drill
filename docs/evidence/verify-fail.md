# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T19:20:59Z
- target_instance: drill-192044 (sqlite)
- snapshot_id: 3ad601fafae7451b
- snapshot_captured_at: 2026-12-11T19:20:45Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T15:00:00Z / 2026-11-09T15:00:00Z | sha256:e3be896b6c7... / sha256:e3be896b6c7... | **PASS** |
| sites | 8 / 8 | 2026-11-19T17:00:00Z / 2026-11-19T17:00:00Z | sha256:544a447c502... / sha256:544a447c502... | **PASS** |
| members | 52 / 52 | 2026-12-11T18:41:19Z / 2026-12-11T18:41:19Z | sha256:0cb66ea99d1... / sha256:0cb66ea99d1... | **PASS** |
| resources | 25 / 25 | 2026-12-11T18:26:21Z / 2026-12-11T18:26:21Z | sha256:2a9cc60486c... / sha256:2a9cc60486c... | **PASS** |
| deals | 30 / 30 | 2026-12-11T16:45:40Z / 2026-12-11T16:45:40Z | sha256:ad780e1a5c2... / sha256:ad780e1a5c2... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T19:00:00Z / 2026-12-04T19:00:00Z | sha256:2ecf71df12a... / sha256:2ecf71df12a... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T15:17:50Z / 2026-12-11T15:17:50Z | sha256:49ee9e2ceb9... / sha256:49ee9e2ceb9... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T17:00:00Z / 2026-12-06T17:00:00Z | sha256:f93a14fb512... / sha256:f93a14fb512... | **PASS** |

Failed tables: audit_events
