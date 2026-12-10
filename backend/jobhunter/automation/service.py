import logging
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from jobhunter.domain import MatchingStrategy, compose_resume, searches_for
from jobhunter.models import Application, Candidate, Job, RobotConfig, StatusInput, now
from jobhunter.stores import AutomationStore
from jobhunter.web import AppError, dependency, not_found

from .submissions import SubmissionService


class Profiles(Protocol):
    def get(self, candidate_id: UUID) -> Candidate: ...


class Jobs(Protocol):
    def collect(self, source, search) -> list[Job]: ...
    def list(self, source) -> list[Job]: ...
    def get(self, job_id) -> Job: ...
    def submit(self, job_id, request): ...
    def browser_status(self): ...


class AutomationService:
    def __init__(self, store: AutomationStore, profiles: Profiles, jobs: Jobs, matching: MatchingStrategy):
        self.store, self.profiles, self.jobs, self.matching = store, profiles, jobs, matching

    def robot(self, candidate_id):
        self.profiles.get(candidate_id)
        return self.store.ensure(candidate_id)

    def configure(self, candidate_id, config: RobotConfig):
        self.robot(candidate_id)
        with self.store.database.connection() as connection:
            robot = self.locked(connection, candidate_id)
            updated = robot.model_copy(update={**config.model_dump(), "state": "PAUSED", "nextRun": None})
            self.store.save_robot(connection, updated)
            return updated

    def change(self, candidate_id, state):
        self.robot(candidate_id)
        with self.store.database.connection() as connection:
            robot = self.locked(connection, candidate_id)
            updated = robot.model_copy(update={"state": state, "nextRun": now() if state == "RUNNING" else None})
            self.store.save_robot(connection, updated)
            return updated

    def locked(self, connection, candidate_id):
        robot = self.store.robot(connection, candidate_id, lock=True)
        if robot is None:
            raise AppError(409, "Um ciclo ou alteração do robô já está em execução.")
        return robot

    def run(self, candidate_id, scheduled=False, catalog=False):
        if not scheduled:
            self.robot(candidate_id)
        try:
            return self._cycle(candidate_id, scheduled, catalog)
        except AppError as error:
            if error.status >= 500:
                self.store.fail(candidate_id, error.detail)
            raise

    def _cycle(self, candidate_id, scheduled, catalog=False):
        with self.store.database.connection() as connection:
            robot = self.locked(connection, candidate_id)
            if scheduled and (robot.state != "RUNNING" or robot.nextRun is None or robot.nextRun > now()):
                return robot
            if not scheduled and robot.state == "STOPPED":
                raise AppError(409, "Inicie ou configure o robô antes de executar outro ciclo.")
            candidate = self.profiles.get(candidate_id)
            warnings = []
            if catalog:
                sources = ['linkedin','indeed'] if robot.source == 'linkedin_indeed' else [robot.source]
                saved = {job.id:job for source in sources for job in self.jobs.list(source)}
                vacancies = list(saved.values())
            elif robot.source == "manual":
                vacancies = self.jobs.list("manual")
            else:
                sources = ["linkedin", "indeed"] if robot.source == "linkedin_indeed" else [robot.source]
                collected, succeeded = {}, 0
                for source in sources:
                    for search in searches_for(candidate):
                        try:
                            for job in self.jobs.collect(source, search):
                                collected[job.id] = job
                            succeeded += 1
                        except AppError as error:
                            if error.status < 500:
                                raise
                            warnings.append(f"{source}: {error.detail}")
                            # Login/gates affect the shared browser: do not retry other tracks.
                            break
                if not succeeded:
                    raise dependency(" ".join(warnings))
                vacancies = list(collected.values())
            selected = 0
            for job in vacancies:
                analysis = self.matching.analyze(candidate, job)
                self.store.analysis(connection, analysis)
                if analysis.decision != "SELECTED":
                    continue
                selected += 1
                exists = connection.execute("SELECT id FROM applications WHERE candidate_id=%s AND job_id=%s", (candidate_id, job.id)).fetchone()
                if exists:
                    if candidate.preferences.automaticApplications:
                        connection.execute("UPDATE applications SET document=(document::jsonb || '{\"automaticRequested\":true}'::jsonb)::text WHERE id=%s AND document::jsonb->>'status'='AWAITING_ACTION' AND document::jsonb->>'automaticAttemptedAt' IS NULL AND COALESCE(document::jsonb->>'resumeReviewPending','false')='false'",(exists['id'],))
                    continue
                resume = compose_resume(candidate, analysis)
                application = Application(candidateId=candidate_id, jobId=job.id, resumeId=resume.id, title=job.title,
                                          company=job.company, url=job.url, source=job.source, score=analysis.score,
                                          automaticRequested=candidate.preferences.automaticApplications,
                                          coverLetter=f"Tenho interesse na oportunidade {job.title}. " + (f"Minhas habilidades cadastradas incluem {', '.join(resume.skills)}." if resume.skills else f"Minha formação cadastrada é {candidate.profile.education}."))
                self.store.create_application(connection, application, resume)
            instant = now()
            updated = robot.model_copy(update={"lastRun": instant, "nextRun": instant + timedelta(minutes=robot.intervalMinutes) if robot.state == "RUNNING" else None,
                                               "lastScanned": len(vacancies), "lastSelected": selected, "lastError": " ".join(warnings) or None})
            self.store.save_robot(connection, updated)
            return updated

    def submit_pending(self):
        status = self.jobs.browser_status()
        if status.get('state') != 'READY' or status.get('busy'):
            return
        with self.store.database.connection() as connection:
            rows = connection.execute("SELECT a.id,a.candidate_id FROM applications a JOIN robots r ON r.candidate_id=a.candidate_id WHERE a.document::jsonb->>'status'='AWAITING_ACTION' AND a.document::jsonb->>'automaticRequested'='true' AND a.document::jsonb->>'automaticAttemptedAt' IS NULL AND COALESCE(a.document::jsonb->>'resumeReviewPending','false')='false' AND r.state<>'STOPPED' ORDER BY a.created_at LIMIT 50").fetchall()
        for row in rows:
            if self.profiles.get(row['candidate_id']).preferences.automaticApplications:
                SubmissionService(self).submit(row['id'],automatic=True)
                return
            with self.store.database.connection() as connection:
                connection.execute("UPDATE applications SET document=(document::jsonb || '{\"automaticRequested\":false}'::jsonb)::text WHERE id=%s",(row['id'],))

    def documents(self, kind, candidate_id):
        self.robot(candidate_id)
        return self.store.list_documents(kind, candidate_id)

    def application(self, application_id):
        application = self.store.get_application(application_id)
        if not application:
            raise not_found("Candidatura não encontrada.")
        return application

    def update_application(self, application_id, body: StatusInput):
        transitions = {"AWAITING_ACTION": {"SENT", "WITHDRAWN"}, "SENT": {"INTERVIEW", "REJECTED", "HIRED", "WITHDRAWN"},
                       "INTERVIEW": {"REJECTED", "HIRED", "WITHDRAWN"},
                       'SUBMITTING':{'SUBMISSION_UNKNOWN'},'SUBMISSION_UNKNOWN':{'SENT','WITHDRAWN'}}
        with self.store.database.connection() as connection:
            application = self.store.get_application(application_id, connection, lock=True)
            if not application:
                raise not_found("Candidatura não encontrada.")
            if body.status not in transitions.get(application.status, set()):
                raise AppError(409, "Transição de status não permitida.")
            if body.status == "SENT":
                if application.source == "demo":
                    raise AppError(409, "Vagas demonstrativas não recebem candidaturas reais.")
                if not body.receipt or not body.receipt.strip():
                    raise AppError(400, "Informe o comprovante do envio manual.")
            updated = application.model_copy(update={"status": body.status, "receipt": body.receipt or application.receipt,
                                                     "sentAt": now() if body.status == "SENT" else application.sentAt})
            connection.execute("UPDATE applications SET document=%s WHERE id=%s", (updated.model_dump_json(), application_id))
            self.store.event(connection, updated, body.note or "Status atualizado pelo candidato.")
            return updated

    def resume(self, application_id):
        resume = self.store.resume(self.application(application_id).resumeId)
        if not resume:
            raise not_found("Currículo não encontrado.")
        return resume

    def preview_resume(self,application_id):
        application=self.application(application_id)
        candidate=self.profiles.get(application.candidateId)
        job=self.jobs.get(application.jobId)
        return compose_resume(candidate,self.matching.analyze(candidate,job))

    def regenerate_resume(self,application_id):
        with self.store.database.connection() as connection:
            application=self.store.get_application(application_id,connection,lock=True)
            if not application:
                raise not_found('Candidatura não encontrada.')
            if application.status != 'AWAITING_ACTION':
                raise AppError(409,'Somente candidaturas pendentes podem ter o currículo atualizado. O histórico de envios é preservado.')
            candidate=self.profiles.get(application.candidateId)
            job=self.jobs.get(application.jobId)
            analysis=self.matching.analyze(candidate,job)
            resume=compose_resume(candidate,analysis)
            connection.execute('INSERT INTO resumes(id,document) VALUES(%s,%s)',(resume.id,resume.model_dump_json()))
            updated=application.model_copy(update={'resumeId':resume.id,'score':analysis.score,'automaticRequested':False,'resumeReviewPending':True,
                'submissionNote':'Currículo atualizado com os dados atuais. Revise a prévia antes de enviar.',
                'coverLetter':f'Tenho interesse na oportunidade {job.title}, na empresa {job.company}. '+resume.summary})
            connection.execute('UPDATE applications SET document=%s WHERE id=%s',(updated.model_dump_json(),updated.id))
            self.store.event(connection,updated,f'Currículo atualizado. Versão anterior preservada: {application.resumeId}. Nova versão: {resume.id}. Nenhum envio foi realizado.')
        return updated

    def history(self, application_id):
        self.application(application_id)
        return self.store.history(application_id)

    def tick(self):
        for candidate_id in self.store.due():
            try:
                self.run(candidate_id, scheduled=True)
            except AppError as error:
                if error.status != 409:
                    logging.getLogger(__name__).warning("Ciclo não concluído: status %s", error.status)
            except Exception:
                logging.getLogger(__name__).exception("Falha no ciclo agendado")
                self.store.fail(candidate_id, "O ciclo falhou. Consulte os serviços e tente novamente.")
