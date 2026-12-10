-- Expand accepted sources, preserving existing profiles, analyses and applications.
ALTER TABLE robots DROP CONSTRAINT robots_source_check;
ALTER TABLE robots ADD CONSTRAINT robots_source_check
  CHECK(source IN ('demo','arbeitnow','manual','linkedin','indeed','linkedin_indeed'));
ALTER TABLE robots ALTER COLUMN source SET DEFAULT 'linkedin_indeed';
-- Never start external traffic implicitly for robots previously configured as demos.
UPDATE robots SET source='linkedin_indeed', state='PAUSED', next_run=NULL,
  last_run=NULL, last_scanned=0, last_selected=0, last_error=NULL
  WHERE source='demo';
