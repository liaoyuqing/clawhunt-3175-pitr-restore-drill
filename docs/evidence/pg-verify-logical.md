# Restore consistency report

- verdict: **PASS**
- generated_at: 2026-12-11T23:46:09Z
- target_instance: fc-logical-234606 (postgres)
- snapshot_id: bfb076b847ab4a64
- snapshot_captured_at: 2026-12-11T23:46:07Z
- snapshot_source: source
- tables_checked: 8 (passed 8, failed 0)

| table | rows exp/act | max updated_at exp/act | head hash exp/act | status |
| --- | --- | --- | --- | --- |
| orgs | 6 / 6 | 2026-11-09T19:00:00Z / 2026-11-09T19:00:00Z | sha256:5998da3e375... / sha256:5998da3e375... | **PASS** |
| sites | 8 / 8 | 2026-11-19T21:00:00Z / 2026-11-19T21:00:00Z | sha256:f8bc62ac8c5... / sha256:f8bc62ac8c5... | **PASS** |
| members | 52 / 52 | 2026-12-11T23:06:28Z / 2026-12-11T23:06:28Z | sha256:91e700aa57b... / sha256:91e700aa57b... | **PASS** |
| resources | 25 / 25 | 2026-12-11T22:51:23Z / 2026-12-11T22:51:23Z | sha256:b3103bd385e... / sha256:b3103bd385e... | **PASS** |
| deals | 30 / 30 | 2026-12-11T21:09:48Z / 2026-12-11T21:09:48Z | sha256:be0b5ab4e6a... / sha256:be0b5ab4e6a... | **PASS** |
| knowledge_docs | 20 / 20 | 2026-12-04T23:00:00Z / 2026-12-04T23:00:00Z | sha256:281b53237cd... / sha256:281b53237cd... | **PASS** |
| audit_events | 1227 / 1227 | 2026-12-11T19:41:12Z / 2026-12-11T19:41:12Z | sha256:507b69d058b... / sha256:507b69d058b... | **PASS** |
| ai_tools | 8 / 8 | 2026-12-06T21:00:00Z / 2026-12-06T21:00:00Z | sha256:daf53b2c070... / sha256:daf53b2c070... | **PASS** |

Failed tables: none
