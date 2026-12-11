# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T10:45:04Z
- target_instance: pgdrill-104450 (postgres)
- snapshot_id: 997b7ad15f28465d
- snapshot_captured_at: 2026-12-11T10:44:56Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T06:00:00Z / 2026-11-09T06:00:00Z | sha256:756912fba8c... / sha256:756912fba8c... | **PASS** |
| sites | 8 / 8 | 2026-11-19T08:00:00Z / 2026-11-19T08:00:00Z | sha256:64df017ddc6... / sha256:64df017ddc6... | **PASS** |
| members | 52 / 52 | 2026-12-11T10:05:13Z / 2026-12-11T10:05:13Z | sha256:f8a76779e98... / sha256:f8a76779e98... | **PASS** |
| resources | 25 / 25 | 2026-12-11T09:50:08Z / 2026-12-11T09:50:08Z | sha256:ae8a8165141... / sha256:ae8a8165141... | **PASS** |
| deals | 30 / 30 | 2026-12-11T08:08:36Z / 2026-12-11T08:08:36Z | sha256:4148df9485c... / sha256:4148df9485c... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T10:00:00Z / 2026-12-04T10:00:00Z | sha256:15a712846de... / sha256:15a712846de... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T06:40:02Z / 2026-12-11T06:40:02Z | sha256:45709695a40... / sha256:45709695a40... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T08:00:00Z / 2026-12-06T08:00:00Z | sha256:259ff353870... / sha256:259ff353870... | **PASS** |

Failed tables: none
