# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T23:46:05Z
- target_instance: pgdrill-234603 (postgres)
- snapshot_id: c4c1c6be234149fb
- snapshot_captured_at: 2026-12-11T23:46:04Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T19:00:00Z / 2026-11-09T19:00:00Z | sha256:5998da3e375... / sha256:5998da3e375... | **PASS** |
| sites | 8 / 8 | 2026-11-19T21:00:00Z / 2026-11-19T21:00:00Z | sha256:f8bc62ac8c5... / sha256:f8bc62ac8c5... | **PASS** |
| members | 52 / 52 | 2026-12-11T23:06:25Z / 2026-12-11T23:06:25Z | sha256:d24c0ddf155... / sha256:d24c0ddf155... | **PASS** |
| resources | 25 / 25 | 2026-12-11T22:51:20Z / 2026-12-11T22:51:20Z | sha256:cf89eecc13c... / sha256:cf89eecc13c... | **PASS** |
| deals | 30 / 30 | 2026-12-11T21:09:45Z / 2026-12-11T21:09:45Z | sha256:6a96a123e34... / sha256:6a96a123e34... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T23:00:00Z / 2026-12-04T23:00:00Z | sha256:281b53237cd... / sha256:281b53237cd... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T19:41:09Z / 2026-12-11T19:41:09Z | sha256:4df56132ea7... / sha256:4df56132ea7... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T21:00:00Z / 2026-12-06T21:00:00Z | sha256:daf53b2c070... / sha256:daf53b2c070... | **PASS** |

Failed tables: none
