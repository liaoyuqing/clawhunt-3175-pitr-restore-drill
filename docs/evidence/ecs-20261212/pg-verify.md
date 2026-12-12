# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-12T09:33:29Z
- target_instance: pgdrill-093326 (postgres)
- snapshot_id: bec6711df6d44748
- snapshot_captured_at: 2026-12-12T09:33:25Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T03:33:24Z / 2026-11-12T03:33:24Z | sha256:39c05b0cb0f... / sha256:39c05b0cb0f... | **PASS** |
| sites | 8 / 8 | 2026-11-22T05:33:24Z / 2026-11-22T05:33:24Z | sha256:888dfaf65b5... / sha256:888dfaf65b5... | **PASS** |
| members | 40 / 40 | 2026-12-02T07:33:24Z / 2026-12-02T07:33:24Z | sha256:bddfc18eb4e... / sha256:bddfc18eb4e... | **PASS** |
| resources | 25 / 25 | 2026-12-04T07:33:24Z / 2026-12-04T07:33:24Z | sha256:aa0e64df8d0... / sha256:aa0e64df8d0... | **PASS** |
| deals | 30 / 30 | 2026-12-06T07:33:24Z / 2026-12-06T07:33:24Z | sha256:9601561b1ea... / sha256:9601561b1ea... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T07:33:24Z / 2026-12-07T07:33:24Z | sha256:92ec5229352... / sha256:92ec5229352... | **PASS** |
| audit_events | 1200 / 1200 | 2026-12-08T07:33:24Z / 2026-12-08T07:33:24Z | sha256:3132dd437e0... / sha256:3132dd437e0... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-09T05:33:24Z / 2026-12-09T05:33:24Z | sha256:415c487a94e... / sha256:415c487a94e... | **PASS** |

Failed tables: none
