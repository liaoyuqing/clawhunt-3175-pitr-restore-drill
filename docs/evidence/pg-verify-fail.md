# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T06:45:29Z
- target_instance: pgdrill-064520 (postgres)
- snapshot_id: 73db76a998ea4d0d
- snapshot_captured_at: 2026-12-12T06:45:17Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T00:45:14Z / 2026-11-12T00:45:14Z | sha256:f6dc34ecb76... / sha256:f6dc34ecb76... | **PASS** |
| sites | 8 / 8 | 2026-11-22T02:45:14Z / 2026-11-22T02:45:14Z | sha256:8a29a55bb27... / sha256:8a29a55bb27... | **PASS** |
| members | 40 / 40 | 2026-12-02T04:45:14Z / 2026-12-02T04:45:14Z | sha256:bb55a77bd93... / sha256:bb55a77bd93... | **PASS** |
| resources | 25 / 25 | 2026-12-04T04:45:14Z / 2026-12-04T04:45:14Z | sha256:db21714b141... / sha256:db21714b141... | **PASS** |
| deals | 30 / 30 | 2026-12-06T04:45:14Z / 2026-12-06T04:45:14Z | sha256:01754428425... / sha256:01754428425... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T04:45:14Z / 2026-12-07T04:45:14Z | sha256:e4b043ee7d3... / sha256:e4b043ee7d3... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T04:45:14Z / 2026-12-08T04:45:14Z | sha256:20fb3e6e156... / sha256:20fb3e6e156... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T02:45:14Z / 2026-12-09T02:45:14Z | sha256:e1bbadca2c5... / sha256:e1bbadca2c5... | **PASS** |

Failed tables: audit_events
