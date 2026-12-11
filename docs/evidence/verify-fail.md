# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-11T05:33:20Z
- target_instance: drill-053317 (sqlite)
- snapshot_id: 49823eeae6a144a9
- snapshot_captured_at: 2026-12-11T05:33:18Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T01:00:00Z / 2026-11-09T01:00:00Z | sha256:ca83dc7c455... / sha256:ca83dc7c455... | **PASS** |
| sites | 8 / 8 | 2026-11-19T03:00:00Z / 2026-11-19T03:00:00Z | sha256:7ebd6a8da01... / sha256:7ebd6a8da01... | **PASS** |
| members | 52 / 52 | 2026-12-11T04:53:45Z / 2026-12-11T04:53:45Z | sha256:af345b9ce63... / sha256:af345b9ce63... | **PASS** |
| resources | 25 / 25 | 2026-12-11T04:38:44Z / 2026-12-11T04:38:44Z | sha256:a58e76a6324... / sha256:a58e76a6324... | **PASS** |
| deals | 30 / 30 | 2026-12-11T02:57:37Z / 2026-12-11T02:57:37Z | sha256:2e32f35264f... / sha256:2e32f35264f... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T05:00:00Z / 2026-12-04T05:00:00Z | sha256:f11e0b66fe2... / sha256:f11e0b66fe2... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-11T01:29:24Z / 2026-12-11T01:29:24Z | sha256:4637487b243... / sha256:4637487b243... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-06T03:00:00Z / 2026-12-06T03:00:00Z | sha256:dbe291eaa34... / sha256:dbe291eaa34... | **PASS** |

Failed tables: audit_events
