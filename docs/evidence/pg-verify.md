# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T05:33:33Z
- target_instance: pgdrill-053320 (postgres)
- snapshot_id: 659837cb26fe44d7
- snapshot_captured_at: 2026-12-11T05:33:26Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T01:00:00Z / 2026-11-09T01:00:00Z | sha256:ca83dc7c455... / sha256:ca83dc7c455... | **PASS** |
| sites | 8 / 8 | 2026-11-19T03:00:00Z / 2026-11-19T03:00:00Z | sha256:7ebd6a8da01... / sha256:7ebd6a8da01... | **PASS** |
| members | 52 / 52 | 2026-12-11T04:53:48Z / 2026-12-11T04:53:48Z | sha256:2b5fe198377... / sha256:2b5fe198377... | **PASS** |
| resources | 25 / 25 | 2026-12-11T04:38:47Z / 2026-12-11T04:38:47Z | sha256:fbc1be87778... / sha256:fbc1be87778... | **PASS** |
| deals | 30 / 30 | 2026-12-11T02:57:39Z / 2026-12-11T02:57:39Z | sha256:e873848f3d5... / sha256:e873848f3d5... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T05:00:00Z / 2026-12-04T05:00:00Z | sha256:f11e0b66fe2... / sha256:f11e0b66fe2... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T01:29:26Z / 2026-12-11T01:29:26Z | sha256:47c9d84cc31... / sha256:47c9d84cc31... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T03:00:00Z / 2026-12-06T03:00:00Z | sha256:dbe291eaa34... / sha256:dbe291eaa34... | **PASS** |

Failed tables: none
