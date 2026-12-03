CREATE TABLE jobs (
  id UUID PRIMARY KEY,
  source VARCHAR(50) NOT NULL,
  external_id VARCHAR(200) NOT NULL,
  canonical_url TEXT NOT NULL UNIQUE,
  fingerprint VARCHAR(64) NOT NULL UNIQUE,
  document TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(source,external_id)
);

