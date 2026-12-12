# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T00:35:39Z
- target_instance: pgdrill-003532 (postgres)
- snapshot_id: 8946a5b9b5994704
- snapshot_captured_at: 2026-12-12T00:35:30Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T18:35:26Z / 2026-11-11T18:35:26Z | sha256:7621f65688f... / sha256:7621f65688f... | **PASS** |
| sites | 8 / 8 | 2026-11-21T20:35:26Z / 2026-11-21T20:35:26Z | sha256:25aaa55e241... / sha256:25aaa55e241... | **PASS** |
| members | 40 / 40 | 2026-12-01T22:35:26Z / 2026-12-01T22:35:26Z | sha256:a92e39ec203... / sha256:a92e39ec203... | **PASS** |
| resources | 25 / 25 | 2026-12-03T22:35:26Z / 2026-12-03T22:35:26Z | sha256:e8c8383bcb6... / sha256:e8c8383bcb6... | **PASS** |
| deals | 30 / 30 | 2026-12-05T22:35:26Z / 2026-12-05T22:35:26Z | sha256:b77946ae72a... / sha256:b77946ae72a... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-06T22:35:26Z / 2026-12-06T22:35:26Z | sha256:c97d7a3f0b5... / sha256:c97d7a3f0b5... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-07T22:35:26Z / 2026-12-07T22:35:26Z | sha256:d85fe6f2c00... / sha256:d85fe6f2c00... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T20:35:26Z / 2026-12-08T20:35:26Z | sha256:d3e3523429b... / sha256:d3e3523429b... | **PASS** |

Failed tables: audit_events
