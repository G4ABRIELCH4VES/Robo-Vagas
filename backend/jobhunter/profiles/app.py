from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, Response

from jobhunter.database import Database
from jobhunter.models import Candidate, CandidateInput
from jobhunter.stores import CandidateStore
from jobhunter.web import install_errors, not_found


def create_app(database=None):
    db = database or Database("profiles")
    store = CandidateStore(db)

    @asynccontextmanager
    async def lifespan(app):
        db.open()
        yield
        db.close()

    app = FastAPI(title="JobHunter — perfis", lifespan=lifespan)
    install_errors(app)

    @app.get("/actuator/health")
    def health():
        with db.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "UP", "runtime": "python"}

    @app.get("/api/candidates")
    def candidates() -> list[Candidate]:
        return store.list()

    def get(candidate_id):
        candidate = store.get(candidate_id)
        if candidate is None:
            raise not_found("Candidato não encontrado.")
        return candidate

    @app.get("/api/candidates/{candidate_id}")
    def candidate(candidate_id: UUID) -> Candidate:
        return get(candidate_id)

    @app.post("/api/candidates", status_code=201)
    def create(body: CandidateInput, response: Response) -> Candidate:
        saved = store.save(Candidate(**body.model_dump()))
        response.headers["Location"] = f"/api/candidates/{saved.id}"
        return saved

    @app.put("/api/candidates/{candidate_id}")
    def update(candidate_id: UUID, body: CandidateInput) -> Candidate:
        get(candidate_id)
        return store.save(Candidate(id=candidate_id, **body.model_dump()))

    return app


app = create_app()
