# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T10:21:01Z
- target_instance: pgdrill-102057 (postgres)
- snapshot_id: a90995477935448f
- snapshot_captured_at: 2026-12-12T10:20:55Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T04:20:54Z / 2026-11-12T04:20:54Z | sha256:d1cd6c9e6e4... / sha256:d1cd6c9e6e4... | **PASS** |
| sites | 8 / 8 | 2026-11-22T06:20:54Z / 2026-11-22T06:20:54Z | sha256:b4dd2209fea... / sha256:b4dd2209fea... | **PASS** |
| members | 40 / 40 | 2026-12-02T08:20:54Z / 2026-12-02T08:20:54Z | sha256:a54df66a461... / sha256:a54df66a461... | **PASS** |
| resources | 25 / 25 | 2026-12-04T08:20:54Z / 2026-12-04T08:20:54Z | sha256:34177718698... / sha256:34177718698... | **PASS** |
| deals | 30 / 30 | 2026-12-06T08:20:54Z / 2026-12-06T08:20:54Z | sha256:0af0fbe63c6... / sha256:0af0fbe63c6... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T08:20:54Z / 2026-12-07T08:20:54Z | sha256:395aece41e0... / sha256:395aece41e0... | **PASS** |
| audit_events | 1199 / 1200 | 2026-12-08T08:20:54Z / 2026-12-08T08:20:54Z | sha256:5e6a8f4d348... / sha256:5e6a8f4d348... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T06:20:54Z / 2026-12-09T06:20:54Z | sha256:bfead3524d9... / sha256:bfead3524d9... | **PASS** |

Failed tables: audit_events
