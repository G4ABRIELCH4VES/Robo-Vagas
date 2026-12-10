from uuid import UUID

from .database import Database
from .domain import canonical_url, fingerprint
from .models import Analysis, Application, Candidate, History, Job, Resume, Robot


class CandidateStore:
    def __init__(self, database: Database):
        self.database = database

    def save(self, candidate: Candidate):
        with self.database.connection() as connection:
            connection.execute("INSERT INTO candidates(id,email,document) VALUES(%s,%s,%s) ON CONFLICT(id) DO UPDATE SET email=excluded.email,document=excluded.document",
                               (candidate.id, str(candidate.email), candidate.model_dump_json()))
        return candidate

    def get(self, candidate_id: UUID):
        with self.database.connection() as connection:
            row = connection.execute("SELECT document FROM candidates WHERE id=%s", (candidate_id,)).fetchone()
        return Candidate.model_validate_json(row["document"]) if row else None

    def list(self):
        with self.database.connection() as connection:
            rows = connection.execute("SELECT document FROM candidates ORDER BY created_at DESC LIMIT 100").fetchall()
        return [Candidate.model_validate_json(row["document"]) for row in rows]


class JobStore:
    def __init__(self, database: Database):
        self.database = database

    def save(self, job: Job):
        url, content_hash = canonical_url(job.url), fingerprint(job)
        with self.database.connection() as connection:
            result = connection.execute("INSERT INTO jobs(id,source,external_id,canonical_url,fingerprint,document) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                                        (job.id, job.source, job.externalId, url, content_hash, job.model_dump_json()))
            if result.rowcount:
                return job, True
            row = connection.execute("SELECT document FROM jobs WHERE canonical_url=%s OR fingerprint=%s OR (source=%s AND external_id=%s) ORDER BY created_at LIMIT 1",
                                     (url, content_hash, job.source, job.externalId)).fetchone()
        return Job.model_validate_json(row["document"]), False

    def get(self, job_id: UUID):
        with self.database.connection() as connection:
            row = connection.execute("SELECT document FROM jobs WHERE id=%s", (job_id,)).fetchone()
        return Job.model_validate_json(row["document"]) if row else None

    def list(self, source: str | None = None):
        with self.database.connection() as connection:
            rows = connection.execute("SELECT document FROM jobs WHERE source<>'demo' AND (%s::varchar IS NULL OR source=%s) ORDER BY created_at DESC,id LIMIT 1000", (source, source)).fetchall()
        return [Job.model_validate_json(row["document"]) for row in rows]


class AutomationStore:
    def __init__(self, database: Database):
        self.database = database

    @staticmethod
    def robot(connection, candidate_id: UUID, lock=False):
        row = connection.execute("SELECT * FROM robots WHERE candidate_id=%s" + (" FOR UPDATE SKIP LOCKED" if lock else ""), (candidate_id,)).fetchone()
        if not row:
            return None
        return Robot(candidateId=row["candidate_id"], state=row["state"], intervalMinutes=row["interval_minutes"],
                     source=row["source"], nextRun=row["next_run"], lastRun=row["last_run"], lastError=row["last_error"],
                     lastScanned=row["last_scanned"], lastSelected=row["last_selected"])

    @staticmethod
    def save_robot(connection, robot: Robot):
        connection.execute("UPDATE robots SET state=%s,interval_minutes=%s,source=%s,next_run=%s,last_run=%s,last_error=%s,last_scanned=%s,last_selected=%s WHERE candidate_id=%s",
                           (robot.state, robot.intervalMinutes, robot.source, robot.nextRun, robot.lastRun,
                            robot.lastError, robot.lastScanned, robot.lastSelected, robot.candidateId))

    def ensure(self, candidate_id: UUID):
        with self.database.connection() as connection:
            connection.execute("INSERT INTO robots(candidate_id) VALUES(%s) ON CONFLICT DO NOTHING", (candidate_id,))
            return self.robot(connection, candidate_id)

    def fail(self, candidate_id: UUID, detail: str):
        with self.database.connection() as connection:
            connection.execute("UPDATE robots SET last_error=%s,next_run=now()+interval_minutes*interval '1 minute' WHERE candidate_id=%s", (detail, candidate_id))

    def due(self):
        with self.database.connection() as connection:
            return [row["candidate_id"] for row in connection.execute("SELECT candidate_id FROM robots WHERE state='RUNNING' AND next_run<=now() ORDER BY next_run LIMIT 50").fetchall()]

    @staticmethod
    def analysis(connection, analysis: Analysis):
        connection.execute("INSERT INTO analyses(candidate_id,job_id,score,document) VALUES(%s,%s,%s,%s) ON CONFLICT(candidate_id,job_id) DO UPDATE SET score=excluded.score,document=excluded.document",
                           (analysis.candidateId, analysis.job.id, analysis.score, analysis.model_dump_json()))

    @staticmethod
    def event(connection, application: Application, note: str | None):
        event = History(applicationId=application.id, status=application.status, note=note)
        connection.execute("INSERT INTO history(id,application_id,document) VALUES(%s,%s,%s)",
                           (event.id, application.id, event.model_dump_json()))

    @classmethod
    def create_application(cls, connection, application: Application, resume: Resume):
        connection.execute("INSERT INTO resumes(id,document) VALUES(%s,%s)", (resume.id, resume.model_dump_json()))
        connection.execute("INSERT INTO applications(id,candidate_id,job_id,resume_id,document) VALUES(%s,%s,%s,%s,%s)",
                           (application.id, application.candidateId, application.jobId, resume.id, application.model_dump_json()))
        cls.event(connection, application, "Currículo gerado. Aguardando ação do candidato; envio externo não realizado.")

    def list_documents(self, kind, candidate_id: UUID):
        model, table, order = {"analyses": (Analysis, "analyses", "score DESC,job_id"),
                               "applications": (Application, "applications", "created_at DESC,id")}[kind]
        with self.database.connection() as connection:
            rows = connection.execute(f"SELECT document FROM {table} WHERE candidate_id=%s ORDER BY {order} LIMIT 1000", (candidate_id,)).fetchall()
        return [model.model_validate_json(row["document"]) for row in rows]

    def get_application(self, application_id: UUID, connection=None, lock=False):
        if connection is None:
            with self.database.connection() as active:
                return self.get_application(application_id, active, lock)
        row = connection.execute("SELECT document FROM applications WHERE id=%s" + (" FOR UPDATE" if lock else ""), (application_id,)).fetchone()
        return Application.model_validate_json(row["document"]) if row else None

    def resume(self, resume_id: UUID):
        with self.database.connection() as connection:
            row = connection.execute("SELECT document FROM resumes WHERE id=%s", (resume_id,)).fetchone()
        return Resume.model_validate_json(row["document"]) if row else None

    def history(self, application_id: UUID):
        with self.database.connection() as connection:
            rows = connection.execute("SELECT document FROM history WHERE application_id=%s ORDER BY created_at,id", (application_id,)).fetchall()
        return [History.model_validate_json(row["document"]) for row in rows]
