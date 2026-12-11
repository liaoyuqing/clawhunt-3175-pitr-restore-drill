# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T10:09:34Z
- target_instance: drill-100931 (sqlite)
- snapshot_id: fbb25522ecc34fc4
- snapshot_captured_at: 2026-12-11T10:09:32Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T06:00:00Z / 2026-11-09T06:00:00Z | sha256:756912fba8c... / sha256:756912fba8c... | **PASS** |
| sites | 8 / 8 | 2026-11-19T08:00:00Z / 2026-11-19T08:00:00Z | sha256:64df017ddc6... / sha256:64df017ddc6... | **PASS** |
| members | 52 / 52 | 2026-12-11T09:30:13Z / 2026-12-11T09:30:13Z | sha256:9ba81035985... / sha256:9ba81035985... | **PASS** |
| resources | 25 / 25 | 2026-12-11T09:15:19Z / 2026-12-11T09:15:19Z | sha256:99ada1aae14... / sha256:99ada1aae14... | **PASS** |
| deals | 30 / 30 | 2026-12-11T07:35:01Z / 2026-12-11T07:35:01Z | sha256:8c3f118d1cf... / sha256:8c3f118d1cf... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T10:00:00Z / 2026-12-04T10:00:00Z | sha256:15a712846de... / sha256:15a712846de... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T06:07:31Z / 2026-12-11T06:07:31Z | sha256:fdd6f6a9a2c... / sha256:fdd6f6a9a2c... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T08:00:00Z / 2026-12-06T08:00:00Z | sha256:259ff353870... / sha256:259ff353870... | **PASS** |

Failed tables: audit_events
