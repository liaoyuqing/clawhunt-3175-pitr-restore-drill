# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T07:39:46Z
- target_instance: cloud-073921 (cloud)
- snapshot_id: e400bb2265f8440f
- snapshot_captured_at: 2026-12-12T07:39:18Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T01:39:10Z / 2026-11-12T01:39:10Z | sha256:61303dbc863... / sha256:61303dbc863... | **PASS** |
| sites | 8 / 8 | 2026-11-22T03:39:10Z / 2026-11-22T03:39:10Z | sha256:5bbaa846469... / sha256:5bbaa846469... | **PASS** |
| members | 40 / 40 | 2026-12-02T05:39:10Z / 2026-12-02T05:39:10Z | sha256:9faa7604341... / sha256:9faa7604341... | **PASS** |
| resources | 25 / 25 | 2026-12-04T05:39:10Z / 2026-12-04T05:39:10Z | sha256:c32770c81de... / sha256:c32770c81de... | **PASS** |
| deals | 30 / 30 | 2026-12-06T05:39:10Z / 2026-12-06T05:39:10Z | sha256:a06fb44e04e... / sha256:a06fb44e04e... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T05:39:10Z / 2026-12-07T05:39:10Z | sha256:908b014ae32... / sha256:908b014ae32... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T05:39:10Z / 2026-12-08T05:39:10Z | sha256:9708862f0f8... / sha256:9708862f0f8... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T03:39:10Z / 2026-12-09T03:39:10Z | sha256:72de824762d... / sha256:72de824762d... | **PASS** |

Failed tables: audit_events
