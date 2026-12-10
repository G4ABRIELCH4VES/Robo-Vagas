import json
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from jobhunter.database import Database
from jobhunter.models import Candidate, Job
from psycopg import sql


@pytest.fixture(scope="session")
def postgres():
    container = subprocess.check_output(["docker", "run", "-d", "--rm", "--name", "jobhunter-pytest-" + uuid4().hex[:10],
        "--tmpfs", "/var/lib/postgresql/data", "-e", "POSTGRES_USER=jobhunter", "-e", "POSTGRES_PASSWORD=localdev",
        "-p", "127.0.0.1::5432", "postgres:17-alpine"], text=True).strip()
    try:
        address = subprocess.check_output(["docker", "port", container, "5432/tcp"], text=True).strip()
        url = "postgresql://jobhunter:localdev@" + address + "/postgres"
        deadline = time.monotonic() + 30
        while True:
            try:
                with psycopg.connect(url, connect_timeout=1):
                    break
            except psycopg.OperationalError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.3)
        yield url
    finally:
        subprocess.run(["docker", "stop", container], check=True, capture_output=True)


@pytest.fixture
def database(postgres, monkeypatch):
    def create(service):
        name = "test_" + uuid4().hex
        with psycopg.connect(postgres, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        monkeypatch.setenv("DB_URL", postgres.rsplit("/", 1)[0] + "/" + name)
        return Database(service)
    return create


@pytest.fixture
def candidate():
    body = json.loads((Path(__file__).parents[2] / "docs/candidate.example.json").read_text())
    body["email"] = "pytest." + uuid4().hex + "@example.com"
    return Candidate(**body)


@pytest.fixture
def job():
    return Job(source="manual", externalId="unit1", title="Backend Java", company="Empresa teste", description="Java e Spring",
               requirements=["Java", "Spring"], location="Brasil", workMode="REMOTE", seniority="PLENO", url="https://example.com/jobs/1", area="Backend")
