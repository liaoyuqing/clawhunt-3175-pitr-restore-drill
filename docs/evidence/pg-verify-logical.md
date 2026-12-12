# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T01:23:13Z
- target_instance: fc-logical-012310 (postgres)
- snapshot_id: 7dee8067195d4a6b
- snapshot_captured_at: 2026-12-12T01:23:11Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T21:00:00Z / 2026-11-09T21:00:00Z | sha256:8eb03258c57... / sha256:8eb03258c57... | **PASS** |
| sites | 8 / 8 | 2026-11-19T23:00:00Z / 2026-11-19T23:00:00Z | sha256:174498a9a45... / sha256:174498a9a45... | **PASS** |
| members | 52 / 52 | 2026-12-12T00:43:44Z / 2026-12-12T00:43:44Z | sha256:a0b80775613... / sha256:a0b80775613... | **PASS** |
| resources | 25 / 25 | 2026-12-12T00:28:45Z / 2026-12-12T00:28:45Z | sha256:057c917e532... / sha256:057c917e532... | **PASS** |
| deals | 30 / 30 | 2026-12-11T22:47:59Z / 2026-12-11T22:47:59Z | sha256:57367484bbb... / sha256:57367484bbb... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T01:00:00Z / 2026-12-05T01:00:00Z | sha256:9636388d33b... / sha256:9636388d33b... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T21:20:05Z / 2026-12-11T21:20:05Z | sha256:e736f1c3e19... / sha256:e736f1c3e19... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T23:00:00Z / 2026-12-06T23:00:00Z | sha256:841270908d4... / sha256:841270908d4... | **PASS** |

Failed tables: none
