CREATE TABLE browser_submissions (
    application_id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES jobs(id),
    status VARCHAR(30) NOT NULL,
    document TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
