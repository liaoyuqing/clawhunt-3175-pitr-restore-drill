# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T18:35:15Z
- target_instance: drill-183455 (sqlite)
- snapshot_id: 5f46dbe62e914006
- snapshot_captured_at: 2026-12-11T18:34:58Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T14:00:00Z / 2026-11-09T14:00:00Z | sha256:727a4a14e0f... / sha256:727a4a14e0f... | **PASS** |
| sites | 8 / 8 | 2026-11-19T16:00:00Z / 2026-11-19T16:00:00Z | sha256:091d7fa05b8... / sha256:091d7fa05b8... | **PASS** |
| members | 52 / 52 | 2026-12-11T17:55:24Z / 2026-12-11T17:55:24Z | sha256:9e7116903af... / sha256:9e7116903af... | **PASS** |
| resources | 25 / 25 | 2026-12-11T17:40:22Z / 2026-12-11T17:40:22Z | sha256:db9b1397505... / sha256:db9b1397505... | **PASS** |
| deals | 30 / 30 | 2026-12-11T15:59:11Z / 2026-12-11T15:59:11Z | sha256:75313042704... / sha256:75313042704... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T18:00:00Z / 2026-12-04T18:00:00Z | sha256:df9b6fa0278... / sha256:df9b6fa0278... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T14:30:55Z / 2026-12-11T14:30:55Z | sha256:cc130bcccc8... / sha256:cc130bcccc8... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T16:00:00Z / 2026-12-06T16:00:00Z | sha256:81a028d4fc8... / sha256:81a028d4fc8... | **PASS** |

Failed tables: audit_events
