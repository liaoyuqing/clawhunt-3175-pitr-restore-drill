# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T01:23:03Z
- target_instance: drill-012248 (sqlite)
- snapshot_id: 1b38d05ae63347f6
- snapshot_captured_at: 2026-12-12T01:22:49Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T21:00:00Z / 2026-11-09T21:00:00Z | sha256:8eb03258c57... / sha256:8eb03258c57... | **PASS** |
| sites | 8 / 8 | 2026-11-19T23:00:00Z / 2026-11-19T23:00:00Z | sha256:174498a9a45... / sha256:174498a9a45... | **PASS** |
| members | 52 / 52 | 2026-12-12T00:43:22Z / 2026-12-12T00:43:22Z | sha256:8be24285ac5... / sha256:8be24285ac5... | **PASS** |
| resources | 25 / 25 | 2026-12-12T00:28:24Z / 2026-12-12T00:28:24Z | sha256:de48450618e... / sha256:de48450618e... | **PASS** |
| deals | 30 / 30 | 2026-12-11T22:47:38Z / 2026-12-11T22:47:38Z | sha256:eceb88f062d... / sha256:eceb88f062d... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T01:00:00Z / 2026-12-05T01:00:00Z | sha256:9636388d33b... / sha256:9636388d33b... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T21:19:44Z / 2026-12-11T21:19:44Z | sha256:3e4f9aabff7... / sha256:3e4f9aabff7... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T23:00:00Z / 2026-12-06T23:00:00Z | sha256:841270908d4... / sha256:841270908d4... | **PASS** |

Failed tables: audit_events
