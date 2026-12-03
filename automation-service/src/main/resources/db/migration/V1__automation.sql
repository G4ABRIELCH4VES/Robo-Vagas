CREATE TABLE robots (
  candidate_id UUID PRIMARY KEY,
  state VARCHAR(20) NOT NULL DEFAULT 'PAUSED' CHECK(state IN ('PAUSED','RUNNING','STOPPED')),
  interval_minutes INTEGER NOT NULL DEFAULT 60 CHECK(interval_minutes BETWEEN 5 AND 1440),
  source VARCHAR(30) NOT NULL DEFAULT 'demo' CHECK(source IN ('demo','arbeitnow','manual')),
  next_run TIMESTAMPTZ,
  last_run TIMESTAMPTZ,
  last_error TEXT,
  last_scanned INTEGER NOT NULL DEFAULT 0,
  last_selected INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX robots_due ON robots(next_run) WHERE state='RUNNING';
CREATE TABLE analyses (
  candidate_id UUID NOT NULL REFERENCES robots(candidate_id),
  job_id UUID NOT NULL,
  score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100),
  document TEXT NOT NULL,
  PRIMARY KEY(candidate_id,job_id)
);
CREATE TABLE resumes (id UUID PRIMARY KEY,document TEXT NOT NULL);
CREATE TABLE applications (
  id UUID PRIMARY KEY,
  candidate_id UUID NOT NULL REFERENCES robots(candidate_id),
  job_id UUID NOT NULL,
  resume_id UUID NOT NULL REFERENCES resumes(id),
  document TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(candidate_id,job_id)
);
CREATE TABLE history (
  id UUID PRIMARY KEY,
  application_id UUID NOT NULL REFERENCES applications(id),
  document TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

