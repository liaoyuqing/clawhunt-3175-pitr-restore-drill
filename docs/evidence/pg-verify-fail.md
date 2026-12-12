# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T01:24:26Z
- target_instance: pgdrill-012420 (postgres)
- snapshot_id: d194f371353c4c69
- snapshot_captured_at: 2026-12-12T01:24:18Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T19:24:14Z / 2026-11-11T19:24:14Z | sha256:cab2527ff01... / sha256:cab2527ff01... | **PASS** |
| sites | 8 / 8 | 2026-11-21T21:24:14Z / 2026-11-21T21:24:14Z | sha256:15361e638fe... / sha256:15361e638fe... | **PASS** |
| members | 40 / 40 | 2026-12-01T23:24:14Z / 2026-12-01T23:24:14Z | sha256:9960f120289... / sha256:9960f120289... | **PASS** |
| resources | 25 / 25 | 2026-12-03T23:24:14Z / 2026-12-03T23:24:14Z | sha256:135a1bb73a8... / sha256:135a1bb73a8... | **PASS** |
| deals | 30 / 30 | 2026-12-05T23:24:14Z / 2026-12-05T23:24:14Z | sha256:b953816c8ee... / sha256:b953816c8ee... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-06T23:24:14Z / 2026-12-06T23:24:14Z | sha256:f8b175765be... / sha256:f8b175765be... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-07T23:24:14Z / 2026-12-07T23:24:14Z | sha256:67eb357c998... / sha256:67eb357c998... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T21:24:14Z / 2026-12-08T21:24:14Z | sha256:6b00f53873a... / sha256:6b00f53873a... | **PASS** |

Failed tables: audit_events
