# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T10:02:59Z
- target_instance: pgdrill-100225 (postgres)
- snapshot_id: ab5752876d404b0d
- snapshot_captured_at: 2026-12-12T10:02:19Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-12T04:02:15Z / 2026-11-12T04:02:15Z | sha256:f15a4cf6f3a... / sha256:f15a4cf6f3a... | **PASS** |
| sites | 8 / 8 | 2026-11-22T06:02:15Z / 2026-11-22T06:02:15Z | sha256:1b6101c09de... / sha256:1b6101c09de... | **PASS** |
| members | 40 / 40 | 2026-12-02T08:02:15Z / 2026-12-02T08:02:15Z | sha256:7502c96be04... / sha256:7502c96be04... | **PASS** |
| resources | 25 / 25 | 2026-12-04T08:02:15Z / 2026-12-04T08:02:15Z | sha256:08e29ccd48c... / sha256:08e29ccd48c... | **PASS** |
| deals | 30 / 30 | 2026-12-06T08:02:15Z / 2026-12-06T08:02:15Z | sha256:0121ad9d170... / sha256:0121ad9d170... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-07T08:02:15Z / 2026-12-07T08:02:15Z | sha256:be589a47a76... / sha256:be589a47a76... | **PASS** |
| audit_events | 1199 / 1200 | 2026-12-08T08:02:15Z / 2026-12-08T08:02:15Z | sha256:10adeef4785... / sha256:10adeef4785... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-09T06:02:15Z / 2026-12-09T06:02:15Z | sha256:9832079d706... / sha256:9832079d706... | **PASS** |

Failed tables: audit_events
