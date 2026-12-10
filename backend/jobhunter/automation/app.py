import asyncio
import logging
import os
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, Response
from starlette.concurrency import run_in_threadpool

from jobhunter.database import Database
from jobhunter.domain import RuleBasedMatching
from jobhunter.models import RobotConfig, StatusInput
from jobhunter.stores import AutomationStore
from jobhunter.web import install_errors

from .gateways import JobsGateway, ProfilesGateway
from .pdf import render_pdf
from .service import AutomationService
from .submissions import SubmissionService


def create_app(database=None, profiles=None, jobs=None, scheduler=True):
    db = database or Database("automation")
    profile_gateway = profiles or ProfilesGateway(os.getenv("PROFILE_SERVICE_URL", "http://localhost:8081"))
    job_gateway = jobs or JobsGateway(os.getenv("JOB_SERVICE_URL", "http://localhost:8082"), timeout=180)
    service = AutomationService(AutomationStore(db), profile_gateway, job_gateway, RuleBasedMatching())

    async def schedule():
        while True:
            await run_in_threadpool(service.tick)
            await asyncio.sleep(max(1, int(os.getenv("ROBOT_POLL_MS", "15000")) / 1000))

    async def submissions():
        while True:
            try:
                await run_in_threadpool(service.submit_pending)
            except Exception:
                logging.getLogger(__name__).exception('Não foi possível processar a fila de candidaturas')
            await asyncio.sleep(15)

    @asynccontextmanager
    async def lifespan(app):
        db.open()
        task = asyncio.create_task(schedule()) if scheduler else None
        sender = asyncio.create_task(submissions()) if scheduler else None
        try:
            yield
        finally:
            for running in [task, sender]:
                if running:
                    running.cancel()
            for running in [task, sender]:
                if not running:
                    continue
                try:
                    await running
                except asyncio.CancelledError:
                    pass
            db.close()
            for gateway in [profile_gateway, job_gateway]:
                if hasattr(gateway, "close"):
                    gateway.close()

    app = FastAPI(title="JobHunter — automação", lifespan=lifespan)
    app.state.service = service
    install_errors(app)

    @app.get("/actuator/health")
    def health():
        with db.connection() as connection:
            connection.execute("SELECT 1")
        return {"status": "UP", "runtime": "python"}

    @app.get("/api/robots/{candidate_id}")
    def robot(candidate_id: UUID):
        return service.robot(candidate_id)

    @app.put("/api/robots/{candidate_id}")
    def configure(candidate_id: UUID, body: RobotConfig):
        return service.configure(candidate_id, body)

    @app.post("/api/robots/{candidate_id}/start")
    def start(candidate_id: UUID):
        return service.change(candidate_id, "RUNNING")

    @app.post("/api/robots/{candidate_id}/pause")
    def pause(candidate_id: UUID):
        return service.change(candidate_id, "PAUSED")

    @app.post("/api/robots/{candidate_id}/stop")
    def stop(candidate_id: UUID):
        return service.change(candidate_id, "STOPPED")

    @app.post("/api/robots/{candidate_id}/run")
    def run(candidate_id: UUID):
        return service.run(candidate_id)

    @app.get("/api/robots/{candidate_id}/analyses")
    def analyses(candidate_id: UUID):
        return service.documents("analyses", candidate_id)

    @app.post('/api/robots/{candidate_id}/reanalyze')
    def reanalyze(candidate_id: UUID):
        return service.run(candidate_id, catalog=True)

    @app.get("/api/applications")
    def applications(candidateId: UUID):
        return service.documents("applications", candidateId)

    @app.get("/api/applications/{application_id}")
    def application(application_id: UUID):
        return service.application(application_id)

    @app.patch("/api/applications/{application_id}/status")
    def status(application_id: UUID, body: StatusInput):
        return service.update_application(application_id, body)

    @app.post('/api/applications/{application_id}/submit')
    def submit(application_id: UUID):
        return SubmissionService(service).submit(application_id)

    @app.get("/api/applications/{application_id}/resume")
    def resume(application_id: UUID):
        return service.resume(application_id)

    @app.get("/api/applications/{application_id}/resume.pdf")
    def pdf(application_id: UUID):
        return Response(render_pdf(service.resume(application_id)), media_type="application/pdf",
                        headers={"Content-Disposition": f"attachment; filename=curriculo-{application_id}.pdf"})

    @app.get('/api/applications/{application_id}/resume-preview.pdf')
    def preview(application_id: UUID):
        return Response(render_pdf(service.preview_resume(application_id)),media_type='application/pdf',
                        headers={'Content-Disposition':'inline; filename=curriculo-previa.pdf','Cache-Control':'no-store'})

    @app.post('/api/applications/{application_id}/resume/regenerate')
    def regenerate(application_id: UUID):
        return service.regenerate_resume(application_id)

    @app.get("/api/applications/{application_id}/history")
    def history(application_id: UUID):
        return service.history(application_id)

    return app


app = create_app()
