# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T10:44:49Z
- target_instance: drill-104447 (sqlite)
- snapshot_id: 83f3ae16c2bd4cb6
- snapshot_captured_at: 2026-12-11T10:44:48Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T06:00:00Z / 2026-11-09T06:00:00Z | sha256:756912fba8c... / sha256:756912fba8c... | **PASS** |
| sites | 8 / 8 | 2026-11-19T08:00:00Z / 2026-11-19T08:00:00Z | sha256:64df017ddc6... / sha256:64df017ddc6... | **PASS** |
| members | 52 / 52 | 2026-12-11T10:05:10Z / 2026-12-11T10:05:10Z | sha256:656d340ffdb... / sha256:656d340ffdb... | **PASS** |
| resources | 25 / 25 | 2026-12-11T09:50:05Z / 2026-12-11T09:50:05Z | sha256:9ac67450888... / sha256:9ac67450888... | **PASS** |
| deals | 30 / 30 | 2026-12-11T08:08:33Z / 2026-12-11T08:08:33Z | sha256:f40c2a69e34... / sha256:f40c2a69e34... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T10:00:00Z / 2026-12-04T10:00:00Z | sha256:15a712846de... / sha256:15a712846de... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T06:39:59Z / 2026-12-11T06:39:59Z | sha256:2a457bd0a0a... / sha256:2a457bd0a0a... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T08:00:00Z / 2026-12-06T08:00:00Z | sha256:259ff353870... / sha256:259ff353870... | **PASS** |

Failed tables: audit_events
