# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T23:07:07Z
- target_instance: fc-logical-230701 (postgres)
- snapshot_id: dd38563397004f73
- snapshot_captured_at: 2026-12-11T23:07:04Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T19:00:00Z / 2026-11-09T19:00:00Z | sha256:5998da3e375... / sha256:5998da3e375... | **PASS** |
| sites | 8 / 8 | 2026-11-19T21:00:00Z / 2026-11-19T21:00:00Z | sha256:f8bc62ac8c5... / sha256:f8bc62ac8c5... | **PASS** |
| members | 52 / 52 | 2026-12-11T22:27:43Z / 2026-12-11T22:27:43Z | sha256:850a173297f... / sha256:850a173297f... | **PASS** |
| resources | 25 / 25 | 2026-12-11T22:12:50Z / 2026-12-11T22:12:50Z | sha256:2779d2885a8... / sha256:2779d2885a8... | **PASS** |
| deals | 30 / 30 | 2026-12-11T20:32:37Z / 2026-12-11T20:32:37Z | sha256:c4e3114c5c0... / sha256:c4e3114c5c0... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T23:00:00Z / 2026-12-04T23:00:00Z | sha256:281b53237cd... / sha256:281b53237cd... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T19:05:12Z / 2026-12-11T19:05:12Z | sha256:022cae2e318... / sha256:022cae2e318... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T21:00:00Z / 2026-12-06T21:00:00Z | sha256:daf53b2c070... / sha256:daf53b2c070... | **PASS** |

Failed tables: none
