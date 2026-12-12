# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T03:13:25Z
- target_instance: pgdrill-031317 (postgres)
- snapshot_id: aa3ac5169ced493a
- snapshot_captured_at: 2026-12-12T03:13:15Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-11T21:13:12Z / 2026-11-11T21:13:12Z | sha256:0813b58f9e8... / sha256:0813b58f9e8... | **PASS** |
| sites | 8 / 8 | 2026-11-21T23:13:12Z / 2026-11-21T23:13:12Z | sha256:d5771bc78d4... / sha256:d5771bc78d4... | **PASS** |
| members | 40 / 40 | 2026-12-02T01:13:12Z / 2026-12-02T01:13:12Z | sha256:39cac95852f... / sha256:39cac95852f... | **PASS** |
| resources | 25 / 25 | 2026-12-04T01:13:12Z / 2026-12-04T01:13:12Z | sha256:4e6f7fd92b3... / sha256:4e6f7fd92b3... | **PASS** |
| deals | 30 / 30 | 2026-12-06T01:13:12Z / 2026-12-06T01:13:12Z | sha256:13da5556d84... / sha256:13da5556d84... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T01:13:12Z / 2026-12-07T01:13:12Z | sha256:eeb144d3835... / sha256:eeb144d3835... | **PASS** |
| audit_events | 1200 / 1199 | 2026-12-08T01:13:12Z / 2026-12-08T01:13:12Z | sha256:b6ea88ea652... / sha256:b6ea88ea652... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-08T23:13:12Z / 2026-12-08T23:13:12Z | sha256:85e066dfa74... / sha256:85e066dfa74... | **PASS** |

Failed tables: audit_events
