# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T06:43:46Z
- target_instance: cloud-064325 (cloud)
- snapshot_id: 4fda58a4ec4648df
- snapshot_captured_at: 2026-12-12T06:43:22Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T00:43:19Z / 2026-11-12T00:43:19Z | sha256:1db3b7851ed... / sha256:1db3b7851ed... | **PASS** |
| sites | 8 / 8 | 2026-11-22T02:43:19Z / 2026-11-22T02:43:19Z | sha256:12771fa6274... / sha256:12771fa6274... | **PASS** |
| members | 40 / 40 | 2026-12-02T04:43:19Z / 2026-12-02T04:43:19Z | sha256:787ee9c6b46... / sha256:787ee9c6b46... | **PASS** |
| resources | 25 / 25 | 2026-12-04T04:43:19Z / 2026-12-04T04:43:19Z | sha256:b66367f075a... / sha256:b66367f075a... | **PASS** |
| deals | 30 / 30 | 2026-12-06T04:43:19Z / 2026-12-06T04:43:19Z | sha256:5545c512007... / sha256:5545c512007... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T04:43:19Z / 2026-12-07T04:43:19Z | sha256:9a67fd600ca... / sha256:9a67fd600ca... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T04:43:19Z / 2026-12-08T04:43:19Z | sha256:84d5bad947f... / sha256:84d5bad947f... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T02:43:19Z / 2026-12-09T02:43:19Z | sha256:56b77a1f712... / sha256:56b77a1f712... | **PASS** |

Failed tables: audit_events
