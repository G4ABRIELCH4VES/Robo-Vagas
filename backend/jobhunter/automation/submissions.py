from jobhunter.domain import verify_resume
from jobhunter.models import SubmissionRequest, SubmissionResult, now
from jobhunter.web import AppError


class SubmissionService:
    def __init__(self, service):
        self.service = service

    def submit(self, application_id, automatic=False):
        service = self.service
        with service.store.database.connection() as connection:
            application = service.store.get_application(application_id, connection, lock=True)
            if not application:
                raise AppError(404, "Candidatura não encontrada.")
            if automatic and (not application.automaticRequested or application.automaticAttemptedAt or application.resumeReviewPending):
                return application
            if application.status != "AWAITING_ACTION":
                raise AppError(
                    409,
                    "Este envio já foi iniciado ou finalizado. Consulte o histórico e confirme na plataforma.",
                )
            candidate = service.profiles.get(application.candidateId)
            if not candidate.preferences.automaticApplications:
                raise AppError(409, "Autorize o envio automático no perfil antes de continuar.")
            job = service.jobs.get(application.jobId)
            if service.matching.analyze(candidate, job).decision != "SELECTED":
                updated = application.model_copy(
                    update={
                        "automaticAttemptedAt": now(),
                        "submissionNote": "A vaga não atende às preferências atuais; envio não iniciado.",
                    }
                )
                connection.execute(
                    "UPDATE applications SET document=%s WHERE id=%s", (updated.model_dump_json(), updated.id)
                )
                service.store.event(
                    connection, updated, "Envio não iniciado: a vaga não atende às preferências atuais."
                )
                return updated
            resume = service.store.resume(application.resumeId)
            try:
                verify_resume(candidate, resume)
            except (AppError, AttributeError):
                updated = application.model_copy(
                    update={
                        "automaticAttemptedAt": now(),
                        "submissionNote": "O currículo salvo difere do perfil atual. Revise os dados antes do envio.",
                    }
                )
                connection.execute(
                    "UPDATE applications SET document=%s WHERE id=%s", (updated.model_dump_json(), updated.id)
                )
                service.store.event(connection, updated, updated.submissionNote)
                return updated
            request = SubmissionRequest(
                applicationId=application.id,
                candidate=candidate,
                resume=resume,
                coverLetter=application.coverLetter,
            )
            application = application.model_copy(
                update={"status": "SUBMITTING", "automaticAttemptedAt": now(),'resumeReviewPending':False}
            )
            connection.execute(
                "UPDATE applications SET document=%s WHERE id=%s",
                (application.model_dump_json(), application.id),
            )
            service.store.event(
                connection, application, "Tentativa de envio iniciada. Confirmação externa ainda pendente."
            )
        # The application and claim are committed BEFORE any external side effect.
        try:
            result = service.jobs.submit(application.jobId, request)
        except Exception:
            result = SubmissionResult(
                status="SUBMISSION_UNKNOWN",
                note="A resposta do envio foi interrompida. Confira na plataforma; o robô não repetirá automaticamente.",
            )
        if result.status == "SENT" and not result.receipt:
            result = SubmissionResult(
                status="SUBMISSION_UNKNOWN",
                note="Não há comprovante da confirmação de envio. Verifique na plataforma.",
            )
        with service.store.database.connection() as connection:
            current = service.store.get_application(application_id, connection, lock=True)
            if current.status != "SUBMITTING":
                return current
            updated = current.model_copy(
                update={
                    "status": result.status,
                    "receipt": result.receipt,
                    "submissionNote": result.note,
                    "sentAt": now() if result.status == "SENT" else None,
                }
            )
            connection.execute(
                "UPDATE applications SET document=%s WHERE id=%s", (updated.model_dump_json(), updated.id)
            )
            service.store.event(connection, updated, result.note)
        return updated
