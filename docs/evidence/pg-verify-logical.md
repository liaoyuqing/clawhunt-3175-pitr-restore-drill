# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T03:12:40Z
- target_instance: fc-logical-031237 (postgres)
- snapshot_id: e07e601c248f46c6
- snapshot_captured_at: 2026-12-12T03:12:38Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T23:00:00Z / 2026-11-09T23:00:00Z | sha256:2dbfca5613d... / sha256:2dbfca5613d... | **PASS** |
| sites | 8 / 8 | 2026-11-20T01:00:00Z / 2026-11-20T01:00:00Z | sha256:448f794974b... / sha256:448f794974b... | **PASS** |
| members | 52 / 52 | 2026-12-12T02:33:16Z / 2026-12-12T02:33:16Z | sha256:f507e2a2ef8... / sha256:f507e2a2ef8... | **PASS** |
| resources | 25 / 25 | 2026-12-12T02:18:21Z / 2026-12-12T02:18:21Z | sha256:a4bb8768704... / sha256:a4bb8768704... | **PASS** |
| deals | 30 / 30 | 2026-12-12T00:37:57Z / 2026-12-12T00:37:57Z | sha256:dc012909b27... / sha256:dc012909b27... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T03:00:00Z / 2026-12-05T03:00:00Z | sha256:fc79a949c80... / sha256:fc79a949c80... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T23:10:22Z / 2026-12-11T23:10:22Z | sha256:d1db40672dc... / sha256:d1db40672dc... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-07T01:00:00Z / 2026-12-07T01:00:00Z | sha256:8b78094f8c9... / sha256:8b78094f8c9... | **PASS** |

Failed tables: none
