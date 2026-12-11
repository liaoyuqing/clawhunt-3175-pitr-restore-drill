CREATE TABLE orgs (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  name TEXT,
  tier TEXT,
  member_count INTEGER
);

CREATE TABLE sites (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  name TEXT,
  city TEXT,
  capacity INTEGER
);

CREATE TABLE members (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  name TEXT,
  phone_masked TEXT,
  status TEXT,
  joined_at TEXT
);

CREATE TABLE resources (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  title TEXT,
  kind TEXT,
  status TEXT
);

CREATE TABLE deals (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  title TEXT,
  amount_cents INTEGER,
  stage TEXT
);

CREATE TABLE knowledge_docs (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  title TEXT,
  version TEXT,
  body_chars INTEGER
);

CREATE TABLE audit_events (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  actor TEXT,
  action TEXT,
  object_type TEXT,
  object_id TEXT
);

CREATE TABLE ai_tools (
  id TEXT PRIMARY KEY,
  org_id TEXT,
  site_id TEXT,
  created_at TEXT,
  created_by TEXT,
  updated_at TEXT,
  deleted_at TEXT,
  name TEXT,
  vendor TEXT,
  enabled INTEGER
);
