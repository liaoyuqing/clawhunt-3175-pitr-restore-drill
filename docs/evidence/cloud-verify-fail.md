# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T10:24:23Z
- target_instance: cloud-102417 (cloud)
- snapshot_id: 7a6477dedd954a8f
- snapshot_captured_at: 2026-12-12T10:24:15Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T04:24:14Z / 2026-11-12T04:24:14Z | sha256:5a434d6034f... / sha256:5a434d6034f... | **PASS** |
| sites | 8 / 8 | 2026-11-22T06:24:14Z / 2026-11-22T06:24:14Z | sha256:cc1bcb6ac5f... / sha256:cc1bcb6ac5f... | **PASS** |
| members | 40 / 40 | 2026-12-02T08:24:14Z / 2026-12-02T08:24:14Z | sha256:315ba39a50d... / sha256:315ba39a50d... | **PASS** |
| resources | 25 / 25 | 2026-12-04T08:24:14Z / 2026-12-04T08:24:14Z | sha256:268b74d8df9... / sha256:268b74d8df9... | **PASS** |
| deals | 30 / 30 | 2026-12-06T08:24:14Z / 2026-12-06T08:24:14Z | sha256:70d8472f24e... / sha256:70d8472f24e... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T08:24:14Z / 2026-12-07T08:24:14Z | sha256:de221db86fb... / sha256:de221db86fb... | **PASS** |
| audit_events | 1199 / 1200 | 2026-12-08T08:24:14Z / 2026-12-08T08:24:14Z | sha256:aa28f5477a7... / sha256:aa28f5477a7... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T06:24:14Z / 2026-12-09T06:24:14Z | sha256:e7a60f1e73e... / sha256:e7a60f1e73e... | **PASS** |

Failed tables: audit_events
