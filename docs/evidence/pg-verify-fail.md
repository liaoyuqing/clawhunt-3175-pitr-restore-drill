# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T04:21:43Z
- target_instance: pgdrill-042133 (postgres)
- snapshot_id: 6796dcc42f1f4d56
- snapshot_captured_at: 2026-12-12T04:21:31Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T22:21:26Z / 2026-11-11T22:21:26Z | sha256:604cb4a46ce... / sha256:604cb4a46ce... | **PASS** |
| sites | 8 / 8 | 2026-11-22T00:21:26Z / 2026-11-22T00:21:26Z | sha256:9c00a8a3166... / sha256:9c00a8a3166... | **PASS** |
| members | 40 / 40 | 2026-12-02T02:21:26Z / 2026-12-02T02:21:26Z | sha256:b4d1f9d31a0... / sha256:b4d1f9d31a0... | **PASS** |
| resources | 25 / 25 | 2026-12-04T02:21:26Z / 2026-12-04T02:21:26Z | sha256:677e3d4c773... / sha256:677e3d4c773... | **PASS** |
| deals | 30 / 30 | 2026-12-06T02:21:26Z / 2026-12-06T02:21:26Z | sha256:ac87daf55ef... / sha256:ac87daf55ef... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T02:21:26Z / 2026-12-07T02:21:26Z | sha256:6ae7edf4f67... / sha256:6ae7edf4f67... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T02:21:26Z / 2026-12-08T02:21:26Z | sha256:47f744f415f... / sha256:47f744f415f... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T00:21:26Z / 2026-12-09T00:21:26Z | sha256:540f9e25559... / sha256:540f9e25559... | **PASS** |

Failed tables: audit_events
