# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T06:19:02Z
- target_instance: cloud-061845 (cloud)
- snapshot_id: 643af0c62604454b
- snapshot_captured_at: 2026-12-12T06:18:42Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T00:18:16Z / 2026-11-12T00:18:16Z | sha256:48982dcbf02... / sha256:48982dcbf02... | **PASS** |
| sites | 8 / 8 | 2026-11-22T02:18:16Z / 2026-11-22T02:18:16Z | sha256:75b325a1768... / sha256:75b325a1768... | **PASS** |
| members | 40 / 40 | 2026-12-02T04:18:16Z / 2026-12-02T04:18:16Z | sha256:2a0c62922ab... / sha256:2a0c62922ab... | **PASS** |
| resources | 25 / 25 | 2026-12-04T04:18:16Z / 2026-12-04T04:18:16Z | sha256:abc92e9414a... / sha256:abc92e9414a... | **PASS** |
| deals | 30 / 30 | 2026-12-06T04:18:16Z / 2026-12-06T04:18:16Z | sha256:2710f89041c... / sha256:2710f89041c... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T04:18:16Z / 2026-12-07T04:18:16Z | sha256:da47db042b4... / sha256:da47db042b4... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T04:18:16Z / 2026-12-08T04:18:16Z | sha256:2fd207802a2... / sha256:2fd207802a2... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T02:18:16Z / 2026-12-09T02:18:16Z | sha256:122c837e968... / sha256:122c837e968... | **PASS** |

Failed tables: audit_events
