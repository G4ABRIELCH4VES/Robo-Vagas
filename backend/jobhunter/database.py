import hashlib
import os
from contextlib import contextmanager
from pathlib import Path

from psycopg import Connection
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class Database:
    def __init__(self, service: str):
        self.service = service
        url = os.getenv("DB_URL", f"postgresql://localhost:5432/{service}").removeprefix("jdbc:")
        self.conninfo = make_conninfo(url, user=os.getenv("DB_USER", "jobhunter"),
                                     password=os.getenv("DB_PASSWORD", "localdev"), connect_timeout=5)
        self.pool = ConnectionPool(self.conninfo, min_size=1, max_size=8, open=False, kwargs={"row_factory": dict_row})

    def open(self):
        self.migrate()
        self.pool.open(wait=True, timeout=20)

    def close(self):
        self.pool.close()

    @contextmanager
    def connection(self):
        with self.pool.connection() as connection:
            yield connection

    def migrate(self):
        scripts = sorted((Path(__file__).parent / "resources" / "sql" / self.service).glob("V*.sql"))
        with Connection.connect(self.conninfo, row_factory=dict_row) as connection:
            connection.execute("SELECT pg_advisory_xact_lock(72626202)")
            connection.execute("CREATE TABLE IF NOT EXISTS python_schema_migrations (version INTEGER PRIMARY KEY, checksum TEXT NOT NULL, installed_at TIMESTAMPTZ NOT NULL DEFAULT now())")
            flyway = connection.execute("SELECT to_regclass('public.flyway_schema_history') AS name").fetchone()["name"]
            legacy = set()
            if flyway:
                rows = connection.execute("SELECT version FROM flyway_schema_history WHERE success AND version IS NOT NULL").fetchall()
                legacy = {int(row["version"]) for row in rows}
            installed = {row["version"]: row["checksum"] for row in connection.execute("SELECT version,checksum FROM python_schema_migrations").fetchall()}
            supported = {int(script.name.split("__")[0][1:]) for script in scripts}
            if (legacy | installed.keys()) - supported:
                raise RuntimeError("Banco usa uma versão de schema mais nova que este serviço.")
            for script in scripts:
                version = int(script.name.split("__")[0][1:])
                sql = script.read_text()
                checksum = hashlib.sha256(sql.encode()).hexdigest()
                if version in installed:
                    if installed[version] != checksum:
                        raise RuntimeError(f"Migração {script.name} foi alterada após a aplicação.")
                    continue
                if version not in legacy:
                    connection.execute(sql, prepare=False)
                connection.execute("INSERT INTO python_schema_migrations(version,checksum) VALUES(%s,%s)", (version, checksum))
