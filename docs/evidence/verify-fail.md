# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T23:06:54Z
- target_instance: drill-230635 (sqlite)
- snapshot_id: f96ae3aafb154193
- snapshot_captured_at: 2026-12-11T23:06:36Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T19:00:00Z / 2026-11-09T19:00:00Z | sha256:5998da3e375... / sha256:5998da3e375... | **PASS** |
| sites | 8 / 8 | 2026-11-19T21:00:00Z / 2026-11-19T21:00:00Z | sha256:f8bc62ac8c5... / sha256:f8bc62ac8c5... | **PASS** |
| members | 52 / 52 | 2026-12-11T22:27:17Z / 2026-12-11T22:27:17Z | sha256:57b4e32bf1a... / sha256:57b4e32bf1a... | **PASS** |
| resources | 25 / 25 | 2026-12-11T22:12:24Z / 2026-12-11T22:12:24Z | sha256:36775b10460... / sha256:36775b10460... | **PASS** |
| deals | 30 / 30 | 2026-12-11T20:32:12Z / 2026-12-11T20:32:12Z | sha256:8e742ee701b... / sha256:8e742ee701b... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T23:00:00Z / 2026-12-04T23:00:00Z | sha256:281b53237cd... / sha256:281b53237cd... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T19:04:48Z / 2026-12-11T19:04:48Z | sha256:1e722ebb60d... / sha256:1e722ebb60d... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T21:00:00Z / 2026-12-06T21:00:00Z | sha256:daf53b2c070... / sha256:daf53b2c070... | **PASS** |

Failed tables: audit_events
