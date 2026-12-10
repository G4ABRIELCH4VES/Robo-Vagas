import asyncio
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from jobhunter.database import Database
from jobhunter.models import Job, JobCollection, JobInput, JobSearch
from jobhunter.stores import JobStore
from jobhunter.web import AppError, install_errors, not_found

from .browser import BrowserManager
from .providers import ArbeitnowProvider, IndeedProvider, LinkedInProvider


def create_app(database=None, browser=None, providers=None):
    db, manager = database or Database("jobs"), browser or BrowserManager()
    store = JobStore(db)
    sources = {provider.name: provider for provider in (providers or [LinkedInProvider(manager), IndeedProvider(manager), ArbeitnowProvider()])}

    async def expire():
        while True:
            await asyncio.sleep(15)
            await run_in_threadpool(manager.expire)

    @asynccontextmanager
    async def lifespan(app):
        db.open()
        cleanup = asyncio.create_task(expire())
        try:
            yield
        finally:
            cleanup.cancel()
            try:
                await cleanup
            except asyncio.CancelledError:
                pass
            manager.close()
            db.close()

    app = FastAPI(title="JobHunter — vagas", lifespan=lifespan)
    install_errors(app)
    app.state.browser = manager

    @app.middleware("http")
    async def local_browser_access(request: Request, call_next):
        if request.url.path.startswith("/api/browser"):
            origin = request.headers.get("origin")
            if request.headers.get("sec-fetch-site") == "cross-site" or (origin and urlsplit(origin).hostname not in {"localhost", "127.0.0.1", "::1"}):
                return JSONResponse({"status": 403, "detail": "Acesso ao navegador permitido apenas pela interface local."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/browser"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/browser/viewer-password")
    def viewer_password():
        password = os.getenv("SELENIUM_VNC_PASSWORD")
        if not password:
            raise AppError(503, "Configure o visualizador com python3 scripts/setup_env.py e reinicie os serviços.")
        return {"password": password}

    @app.get("/actuator/health")
    def health():
        with db.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "UP", "runtime": "python"}

    @app.get("/api/jobs")
    def jobs(source: str | None = None) -> list[Job]:
        return store.list(source)

    @app.get("/api/jobs/{job_id}")
    def job(job_id: UUID) -> Job:
        found = store.get(job_id)
        if not found:
            raise not_found("Vaga não encontrada.")
        return found

    @app.post("/api/jobs", status_code=201)
    def import_job(body: JobInput, response: Response) -> Job:
        saved, _ = store.save(Job(source="manual", **body.model_dump()))
        response.headers["Location"] = f"/api/jobs/{saved.id}"
        return saved

    @app.post("/api/jobs/collect")
    def collect(source: str = "linkedin", body: JobSearch | None = None) -> JobCollection:
        provider = sources.get(source)
        if provider is None:
            raise AppError(400, "Fonte desconhecida.")
        saved, inserted = [], 0
        for item in provider.collect(body):
            job, created = store.save(item)
            inserted += int(created)
            saved.append(job)
        return JobCollection(source=source, collected=len(saved), inserted=inserted, duplicates=len(saved)-inserted, jobs=saved)

    @app.get("/api/browser")
    def browser_state():
        return manager.status()

    @app.post("/api/browser/open")
    def open_browser():
        return manager.open_manual()

    @app.post("/api/browser/ready")
    def ready():
        return manager.confirm()

    @app.post("/api/browser/close")
    def close():
        return manager.close()

    return app


app = create_app()
