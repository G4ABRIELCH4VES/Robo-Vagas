import os
from unittest.mock import Mock
from urllib.parse import quote
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from jobhunter.automation.app import create_app as automation_app
from jobhunter.domain import RuleBasedMatching, compose_resume
from jobhunter.jobs.app import create_app as jobs_app
from jobhunter.jobs.browser import BrowserManager
from jobhunter.jobs.submissions import LinkedInSubmitter
from jobhunter.models import SubmissionRequest, SubmissionResult


def request_for(candidate, job):
    candidate.preferences.automaticApplications = True
    resume = compose_resume(candidate, RuleBasedMatching().analyze(candidate, job))
    from uuid import uuid4

    return SubmissionRequest(
        applicationId=uuid4(),
        candidate=candidate,
        resume=resume,
        coverLetter="Tenho interesse nesta oportunidade.",
    )


@pytest.mark.parametrize(
    "result",
    [
        SubmissionResult(status="SENT", note="Confirmação recebida", receipt="Comprovante da plataforma"),
        SubmissionResult(status="SUBMISSION_UNKNOWN", note="Sem confirmação"),
    ],
)
def test_job_side_claim_prevents_duplicate_external_submission(database, candidate, job, result):
    submitter = Mock()
    submitter.submit.return_value = result
    request = request_for(candidate, job)
    with TestClient(
        jobs_app(database("jobs"), browser=Mock(spec=BrowserManager), submitter=submitter)
    ) as client:
        body = job.model_dump(
            mode="json", exclude={"id", "source", "collectedAt", "active", "automaticSubmissionAllowed"}
        )
        saved = client.post("/api/jobs", json=body).json()
        request.resume.jobId = UUID(saved["id"])
        route = "/api/jobs/" + saved["id"] + "/submit"
        for _ in range(2):
            response = client.post(route, json=request.model_dump(mode="json"))
            assert response.status_code == 200 and response.json()["status"] == result.status
        submitter.submit.assert_called_once()


@pytest.mark.parametrize(
    "result,expected",
    [
        (SubmissionResult(status="SENT", note="Confirmado", receipt="Confirmação LinkedIn"), "SENT"),
        (SubmissionResult(status="SENT", note="Sem comprovante"), "SUBMISSION_UNKNOWN"),
        (SubmissionResult(status="AWAITING_ACTION", note="Pergunta obrigatória pendente"), "AWAITING_ACTION"),
        (TimeoutError("Resposta perdida"), "SUBMISSION_UNKNOWN"),
    ],
)
def test_automation_records_result_and_never_retries_a_claim(database, candidate, job, result, expected):
    candidate.preferences.automaticApplications = True
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    jobs.list.return_value = [job]
    jobs.get.return_value = job
    jobs.browser_status.return_value = {"state": "READY", "busy": False}
    if isinstance(result, Exception):
        jobs.submit.side_effect = result
    else:
        jobs.submit.return_value = result
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        robot = "/api/robots/" + str(candidate.id)
        client.put(robot, json={"source": "manual", "intervalMinutes": 60}).raise_for_status()
        client.post(robot + "/run").raise_for_status()
        app.state.service.submit_pending()
        app.state.service.submit_pending()
        applications = client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()
        assert len(applications) == 1 and applications[0]["status"] == expected
        assert applications[0]["automaticAttemptedAt"]
        assert bool(applications[0]["sentAt"]) == (expected == "SENT")
        jobs.submit.assert_called_once()
        route = "/api/applications/" + applications[0]["id"]
        history = client.get(route + "/history").json()
        assert len(history) == 3 and history[1]["status"] == "SUBMITTING"
        if expected != "AWAITING_ACTION":
            assert client.post(route + "/submit").status_code == 409


def test_authorization_and_changed_preferences_prevent_external_submission(database, candidate, job):
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    jobs.list.return_value = [job]
    jobs.get.return_value = job
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        route = "/api/robots/" + str(candidate.id)
        client.put(route, json={"source": "manual", "intervalMinutes": 60}).raise_for_status()
        client.post(route + "/run").raise_for_status()
        application = client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()[0]
        submit = "/api/applications/" + application["id"] + "/submit"
        assert client.post(submit).status_code == 409
        candidate.preferences.automaticApplications = True
        candidate.preferences.desiredRoles = ["Cibersegurança"]
        assert client.post(submit).json()["status"] == "AWAITING_ACTION"
        jobs.submit.assert_not_called()


def test_reanalyze_uses_saved_real_source_without_external_collection(database, candidate, job):
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    jobs.list.return_value = [job.model_copy(update={"source": "linkedin"})]
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        route = "/api/robots/" + str(candidate.id)
        client.put(route, json={"source": "linkedin", "intervalMinutes": 60}).raise_for_status()
        for _ in range(2):
            result = client.post(route + "/reanalyze")
            assert result.status_code == 200 and result.json()["lastSelected"] == 1
        jobs.collect.assert_not_called()
        assert len(client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()) == 1


@pytest.mark.parametrize("case", ["old-resume", "unapproved-history"])
def test_queue_reaches_new_application_after_old_unprocessable_records(database, candidate, job, case):
    from uuid import uuid4

    profiles, jobs = Mock(), Mock()
    candidate.preferences.automaticApplications = case == "old-resume"
    profiles.get.return_value = candidate
    jobs.list.return_value = [job]
    jobs.browser_status.return_value = {"state": "READY", "busy": False}
    jobs.submit.return_value = SubmissionResult(
        status="SENT", note="Confirmado", receipt="Confirmação da plataforma"
    )
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        route = "/api/robots/" + str(candidate.id)
        client.put(route, json={"source": "manual", "intervalMinutes": 60}).raise_for_status()
        client.post(route + "/run").raise_for_status()
        if case == "unapproved-history":
            from jobhunter.models import Application

            with app.state.service.store.database.connection() as connection:
                row = connection.execute("SELECT * FROM applications LIMIT 1").fetchone()
                original = Application.model_validate_json(row["document"])
                for _ in range(49):
                    clone = original.model_copy(update={"id": uuid4(), "jobId": uuid4()})
                    connection.execute(
                        "INSERT INTO applications(id,candidate_id,job_id,resume_id,document) VALUES(%s,%s,%s,%s,%s)",
                        (clone.id, clone.candidateId, clone.jobId, clone.resumeId, clone.model_dump_json()),
                    )
        else:
            candidate.name = "Nome atualizado de teste"
        candidate.preferences.automaticApplications = True
        fresh = job.model_copy(update={"id": uuid4(), "externalId": "new", "url": "https://example.com/new"})
        jobs.list.return_value = [fresh]
        jobs.get.return_value = fresh
        client.post(route + "/run").raise_for_status()
        app.state.service.submit_pending()
        app.state.service.submit_pending()
        applications = client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()
        assert next(a for a in applications if a["jobId"] == str(fresh.id))["status"] == "SENT"
        jobs.submit.assert_called_once()


def test_submitter_never_clicks_another_jobs_easy_apply_button(candidate, job, monkeypatch):
    from jobhunter.jobs.providers import LinkedInProvider

    monkeypatch.setattr(LinkedInProvider, "read_detail", lambda *args: None)
    request = request_for(candidate, job)
    browser = Mock(spec=BrowserManager)
    browser.driver = Mock()
    browser.collection.return_value.__enter__ = Mock(return_value=browser)
    browser.collection.return_value.__exit__ = Mock(return_value=False)
    wrong = Mock()
    wrong.is_displayed.return_value = True
    wrong.get_attribute.return_value = "Easy Apply to Another Role at Another Company"
    wrong.text = "Easy Apply"
    browser.driver.find_elements.return_value = [wrong]
    result = LinkedInSubmitter(browser).submit(job.model_copy(update={"source": "linkedin"}), request)
    assert result.status == "AWAITING_ACTION"
    wrong.click.assert_not_called()


@pytest.mark.selenium
@pytest.mark.skipif(not os.getenv("SELENIUM_TEST_URL"), reason="Selenium real não configurado")
@pytest.mark.parametrize("mode", ["confirmed", "question", "unconfirmed", "default-answer", "old-heading"])
def test_real_form_uploads_resume_confirms_send_or_pauses_for_unknown_fact(candidate, job, monkeypatch, mode):
    monkeypatch.setenv("SELENIUM_URL", os.environ["SELENIUM_TEST_URL"])
    request = request_for(candidate, job)
    required = (
        '<label for="years">Quantos anos de experiência em Java?</label><input id="years" required>'
        if mode == "question"
        else ""
    )
    if mode == "default-answer":
        required = '<label for="permit">Autorização de trabalho</label><select id="permit" required><option value="yes" selected>Sim</option></select>'
    html = (
        "<h2>Application sent</h2>" * (mode == "old-heading")
        + """<div role="dialog"><label for="email">E-mail</label><input id="email" autocomplete="email" type="email" required value="obsolete@example.test">
    <label for="resume">Currículo</label><input id="resume" name="resume" type="file" required>"""
        + required
        + (
            """
    <button onclick="document.querySelector('[role=dialog]').innerHTML='<h2>Candidatura enviada</h2>';window.sent=true">Enviar candidatura</button></div>"""
            if mode not in {"unconfirmed", "old-heading"}
            else '<button onclick="window.sent=true">Enviar candidatura</button></div>'
        )
    )
    manager = BrowserManager()
    try:
        with manager.collection() as browser:
            browser.driver.get("data:text/html;charset=utf-8," + quote(html))
            result = LinkedInSubmitter(manager).complete_form(browser.driver, request)
            assert (
                result.status
                == {
                    "question": "AWAITING_ACTION",
                    "confirmed": "SENT",
                    "unconfirmed": "SUBMISSION_UNKNOWN",
                    "old-heading": "SUBMISSION_UNKNOWN",
                    "default-answer": "AWAITING_ACTION",
                }[mode]
            )
            assert bool(browser.driver.execute_script("return window.sent")) is (
                mode not in {"question", "default-answer"}
            )
            if mode == "question":
                assert manager.state == "MANUAL" and "experiencia" in result.note
            if mode in {"question", "default-answer"}:
                assert browser.driver.find_element("id", "email").get_attribute("value") == str(
                    candidate.email
                )
            if mode in {"unconfirmed", "old-heading"}:
                assert manager.state == "MANUAL" and result.receipt is None
    finally:
        manager.close()
