# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T17:46:28Z
- target_instance: pgdrill-174610 (postgres)
- snapshot_id: 80ac96abe2a3413c
- snapshot_captured_at: 2026-12-11T17:46:02Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T11:45:50Z / 2026-11-11T11:45:50Z | sha256:05f803be8a9... / sha256:05f803be8a9... | **PASS** |
| sites | 8 / 8 | 2026-11-21T13:45:50Z / 2026-11-21T13:45:50Z | sha256:4f275e3d2ea... / sha256:4f275e3d2ea... | **PASS** |
| members | 40 / 40 | 2026-12-01T15:45:50Z / 2026-12-01T15:45:50Z | sha256:033959e056c... / sha256:033959e056c... | **PASS** |
| resources | 25 / 25 | 2026-12-03T15:45:50Z / 2026-12-03T15:45:50Z | sha256:3a25d5f08c3... / sha256:3a25d5f08c3... | **PASS** |
| deals | 30 / 30 | 2026-12-05T15:45:50Z / 2026-12-05T15:45:50Z | sha256:e1764b5da18... / sha256:e1764b5da18... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-06T15:45:50Z / 2026-12-06T15:45:50Z | sha256:edf8d7cd941... / sha256:edf8d7cd941... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-07T15:45:50Z / 2026-12-07T15:45:50Z | sha256:efa4cd304f1... / sha256:efa4cd304f1... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T13:45:50Z / 2026-12-08T13:45:50Z | sha256:01c8ac1daad... / sha256:01c8ac1daad... | **PASS** |

Failed tables: audit_events
