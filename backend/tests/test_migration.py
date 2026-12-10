import json
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from jobhunter.profiles.app import create_app


def test_existing_java_profile_is_read_without_rewriting_its_document(database, candidate):
    db = database("profiles")
    folder = Path(__file__).parents[1] / "jobhunter/resources/sql/profiles"
    raw = candidate.model_dump(mode="json")
    raw["preferences"].pop("desiredRoles")
    raw["preferences"].pop("desiredKeywords")
    document = json.dumps(raw, ensure_ascii=False)
    with psycopg.connect(db.conninfo) as connection:
        connection.execute(next(folder.glob("V1__*.sql")).read_text(), prepare=False)
        connection.execute("CREATE TABLE flyway_schema_history(version VARCHAR,success BOOLEAN)")
        connection.execute("INSERT INTO flyway_schema_history VALUES('1',true)")
        connection.execute(
            "INSERT INTO candidates(id,email,document) VALUES(%s,%s,%s)",
            (candidate.id, str(candidate.email), document),
        )
    with TestClient(create_app(db)) as client:
        response = client.get("/api/candidates/" + str(candidate.id))
        assert response.status_code == 200 and response.json()["preferences"]["desiredRoles"] == []
        with db.connection() as connection:
            assert connection.execute("SELECT document FROM candidates").fetchone()["document"] == document
            assert (
                connection.execute("SELECT count(*) AS n FROM python_schema_migrations").fetchone()["n"] == 1
            )
    db.migrate()


def test_v1_automation_is_upgraded_without_deleting_history(database):
    db = database("automation")
    folder = Path(__file__).parents[1] / "jobhunter/resources/sql/automation"
    with psycopg.connect(db.conninfo) as connection:
        connection.execute((folder / "V1__automation.sql").read_text(), prepare=False)
        connection.execute("CREATE TABLE flyway_schema_history(version VARCHAR,success BOOLEAN)")
        connection.execute("INSERT INTO flyway_schema_history VALUES('1',true)")
        connection.execute(
            "INSERT INTO robots(candidate_id,source,state) VALUES('00000000-0000-4000-8000-000000000001','demo','RUNNING')"
        )
        connection.execute(
            "INSERT INTO resumes(id,document) VALUES('00000000-0000-4000-8000-000000000002','{\"preserved\":true}')"
        )
    db.migrate()
    db.migrate()
    with psycopg.connect(db.conninfo) as connection:
        assert connection.execute("SELECT source,state FROM robots").fetchone() == (
            "linkedin_indeed",
            "PAUSED",
        )
        assert connection.execute("SELECT document FROM resumes").fetchone()[0] == '{"preserved":true}'


def test_checksum_and_newer_schema_are_rejected(database):
    db = database("jobs")
    db.migrate()
    with psycopg.connect(db.conninfo) as connection:
        connection.execute("UPDATE python_schema_migrations SET checksum='invalid'")
    with pytest.raises(RuntimeError, match="alterada"):
        db.migrate()
    with psycopg.connect(db.conninfo) as connection:
        connection.execute("INSERT INTO python_schema_migrations(version,checksum) VALUES(99,'unknown')")
    with pytest.raises(RuntimeError, match="mais nova"):
        db.migrate()


def test_jobs_v2_preserves_existing_job_documents(database, job):
    db = database("jobs")
    folder = Path(__file__).parents[1] / "jobhunter/resources/sql/jobs"
    document = job.model_dump_json()
    with psycopg.connect(db.conninfo) as connection:
        connection.execute((folder / "V1__jobs.sql").read_text(), prepare=False)
        connection.execute("CREATE TABLE flyway_schema_history(version VARCHAR,success BOOLEAN)")
        connection.execute("INSERT INTO flyway_schema_history VALUES('1',true)")
        connection.execute(
            "INSERT INTO jobs(id,source,external_id,canonical_url,fingerprint,document) VALUES(%s,%s,%s,%s,%s,%s)",
            (job.id, job.source, job.externalId, job.url, "legacy-preserved", document),
        )
    db.migrate()
    db.migrate()
    with psycopg.connect(db.conninfo) as connection:
        assert connection.execute("SELECT document FROM jobs").fetchone()[0] == document
        assert connection.execute("SELECT count(*) FROM browser_submissions").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM python_schema_migrations").fetchone()[0] == 2
