# Restore consistency report

- verdict: **FAIL**
- generated_at: 2026-12-12T06:17:47Z
- target_instance: drill-061730 (sqlite)
- snapshot_id: d93585232fca4093
- snapshot_captured_at: 2026-12-12T06:17:31Z
- snapshot_source: source
- tables_checked: 8 (passed 7, failed 1)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-10T02:00:00Z / 2026-11-10T02:00:00Z | sha256:bbe8ccdd27c... / sha256:bbe8ccdd27c... | **PASS** |
| sites | 8 / 8 | 2026-11-20T04:00:00Z / 2026-11-20T04:00:00Z | sha256:11237684aab... / sha256:11237684aab... | **PASS** |
| members | 52 / 52 | 2026-12-12T05:38:07Z / 2026-12-12T05:38:07Z | sha256:111530cc7a1... / sha256:111530cc7a1... | **PASS** |
| resources | 25 / 25 | 2026-12-12T05:23:11Z / 2026-12-12T05:23:11Z | sha256:b7c2e56823b... / sha256:b7c2e56823b... | **PASS** |
| deals | 30 / 30 | 2026-12-12T03:42:36Z / 2026-12-12T03:42:36Z | sha256:507350702cf... / sha256:507350702cf... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-05T06:00:00Z / 2026-12-05T06:00:00Z | sha256:90f93346732... / sha256:90f93346732... | **PASS** |
| audit_events | 1227 / 1226 | 2026-12-12T02:14:52Z / 2026-12-12T02:14:52Z | sha256:d595dda7149... / sha256:d595dda7149... | **FAIL** |
| ai_tools | 8 / 8 | 2026-12-07T04:00:00Z / 2026-12-07T04:00:00Z | sha256:9caf22674d1... / sha256:9caf22674d1... | **PASS** |

Failed tables: audit_events
