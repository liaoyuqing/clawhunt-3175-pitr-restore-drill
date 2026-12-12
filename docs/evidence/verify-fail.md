# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T23:46:02Z
- target_instance: drill-234552 (sqlite)
- snapshot_id: 312f1c5e8f1c43ad
- snapshot_captured_at: 2026-12-11T23:45:52Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T19:00:00Z / 2026-11-09T19:00:00Z | sha256:5998da3e375... / sha256:5998da3e375... | **PASS** |
| sites | 8 / 8 | 2026-11-19T21:00:00Z / 2026-11-19T21:00:00Z | sha256:f8bc62ac8c5... / sha256:f8bc62ac8c5... | **PASS** |
| members | 52 / 52 | 2026-12-11T23:06:14Z / 2026-12-11T23:06:14Z | sha256:3aee33db9a0... / sha256:3aee33db9a0... | **PASS** |
| resources | 25 / 25 | 2026-12-11T22:51:09Z / 2026-12-11T22:51:09Z | sha256:3de037ac9b9... / sha256:3de037ac9b9... | **PASS** |
| deals | 30 / 30 | 2026-12-11T21:09:35Z / 2026-12-11T21:09:35Z | sha256:41f674bbd52... / sha256:41f674bbd52... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T23:00:00Z / 2026-12-04T23:00:00Z | sha256:281b53237cd... / sha256:281b53237cd... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T19:40:59Z / 2026-12-11T19:40:59Z | sha256:4383d504b98... / sha256:4383d504b98... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T21:00:00Z / 2026-12-06T21:00:00Z | sha256:daf53b2c070... / sha256:daf53b2c070... | **PASS** |

Failed tables: audit_events
