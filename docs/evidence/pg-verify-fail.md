# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T02:30:07Z
- target_instance: pgdrill-022958 (postgres)
- snapshot_id: 08c8ecccd04e420a
- snapshot_captured_at: 2026-12-12T02:29:55Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T20:29:48Z / 2026-11-11T20:29:48Z | sha256:de43f39a404... / sha256:de43f39a404... | **PASS** |
| sites | 8 / 8 | 2026-11-21T22:29:48Z / 2026-11-21T22:29:48Z | sha256:663b1f94f21... / sha256:663b1f94f21... | **PASS** |
| members | 40 / 40 | 2026-12-02T00:29:48Z / 2026-12-02T00:29:48Z | sha256:93a3804b471... / sha256:93a3804b471... | **PASS** |
| resources | 25 / 25 | 2026-12-04T00:29:48Z / 2026-12-04T00:29:48Z | sha256:59d29865b65... / sha256:59d29865b65... | **PASS** |
| deals | 30 / 30 | 2026-12-06T00:29:48Z / 2026-12-06T00:29:48Z | sha256:43c3043f784... / sha256:43c3043f784... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T00:29:48Z / 2026-12-07T00:29:48Z | sha256:a1fb27b15c1... / sha256:a1fb27b15c1... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T00:29:48Z / 2026-12-08T00:29:48Z | sha256:e1cda6dc86f... / sha256:e1cda6dc86f... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T22:29:48Z / 2026-12-08T22:29:48Z | sha256:338afbfb1c4... / sha256:338afbfb1c4... | **PASS** |

Failed tables: audit_events
