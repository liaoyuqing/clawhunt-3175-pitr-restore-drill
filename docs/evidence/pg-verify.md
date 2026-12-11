# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T23:06:57Z
- target_instance: pgdrill-230655 (postgres)
- snapshot_id: 641da02300a6496d
- snapshot_captured_at: 2026-12-11T23:06:56Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T19:00:00Z / 2026-11-09T19:00:00Z | sha256:5998da3e375... / sha256:5998da3e375... | **PASS** |
| sites | 8 / 8 | 2026-11-19T21:00:00Z / 2026-11-19T21:00:00Z | sha256:f8bc62ac8c5... / sha256:f8bc62ac8c5... | **PASS** |
| members | 52 / 52 | 2026-12-11T22:27:37Z / 2026-12-11T22:27:37Z | sha256:d3a31ffba85... / sha256:d3a31ffba85... | **PASS** |
| resources | 25 / 25 | 2026-12-11T22:12:44Z / 2026-12-11T22:12:44Z | sha256:33d7d4bd1cb... / sha256:33d7d4bd1cb... | **PASS** |
| deals | 30 / 30 | 2026-12-11T20:32:31Z / 2026-12-11T20:32:31Z | sha256:9c33bde4556... / sha256:9c33bde4556... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T23:00:00Z / 2026-12-04T23:00:00Z | sha256:281b53237cd... / sha256:281b53237cd... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T19:05:07Z / 2026-12-11T19:05:07Z | sha256:f6f9c727535... / sha256:f6f9c727535... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T21:00:00Z / 2026-12-06T21:00:00Z | sha256:daf53b2c070... / sha256:daf53b2c070... | **PASS** |

Failed tables: none
