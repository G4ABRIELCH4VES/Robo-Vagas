import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

from fastapi.testclient import TestClient
from jobhunter.automation.app import create_app as automation_app
from jobhunter.jobs.app import create_app as jobs_app
from jobhunter.jobs.browser import BrowserManager
from jobhunter.models import Job
from jobhunter.profiles.app import create_app as profiles_app
from jobhunter.web import AppError


def test_profile_crud_validation_and_duplicate_email(database, candidate):
    with TestClient(profiles_app(database("profiles"))) as client:
        body = candidate.model_dump(mode="json", exclude={"id"})
        created = client.post("/api/candidates", json=body)
        assert created.status_code == 201
        candidate_id = created.json()["id"]
        assert created.headers["location"].endswith(candidate_id)
        assert client.get("/actuator/health").json()["runtime"] == "python"
        assert client.post("/api/candidates", json=body).status_code == 409
        assert client.post("/api/candidates", json={**body, "unexpected": True}).status_code == 400
        assert client.post("/api/candidates", json={**body, "name": " "}).status_code == 400
        updated = client.put("/api/candidates/" + candidate_id, json={**body, "name": "Nome atualizado"})
        assert updated.json()["name"] == "Nome atualizado"
        assert len(client.get("/api/candidates").json()) == 1


def test_job_collection_deduplication_and_source_filter(database, job):
    provider = Mock()
    provider.name = "linkedin"
    collected = Job(**{**job.model_dump(), "source": "linkedin"})
    provider.collect.return_value = [collected]
    manager = Mock(spec=BrowserManager)
    with TestClient(jobs_app(database("jobs"), browser=manager, providers=[provider])) as client:
        search = {"keywords": "Java", "location": "Brasil", "workModes": [], "seniorities": []}
        first = client.post("/api/jobs/collect?source=linkedin", json=search)
        assert first.status_code == 200 and first.json()["inserted"] == 1
        assert client.post("/api/jobs/collect?source=linkedin", json=search).json()["duplicates"] == 1
        assert client.post("/api/jobs/collect?source=demo").status_code == 400
        assert client.get("/api/jobs?source=manual").json() == []
        assert len(client.get("/api/jobs?source=linkedin").json()) == 1
        body = job.model_dump(mode="json", exclude={"id", "source", "collectedAt", "active", "automaticSubmissionAllowed"})
        body["url"] += "?utm_source=test"
        assert client.post("/api/jobs", json=body).json()["id"] == str(collected.id)
        assert client.post("/api/jobs", json={**body, "url": "javascript:alert(1)"}).status_code == 400


def test_viewer_secret_is_local_only_and_never_cached(database, monkeypatch):
    monkeypatch.setenv("SELENIUM_VNC_PASSWORD", "test-only-viewer-password")
    browser = Mock(spec=BrowserManager)
    with TestClient(jobs_app(database("jobs"), browser=browser)) as client:
        response = client.get("/api/browser/viewer-password", headers={"Origin": "http://localhost:8080"})
        assert response.json() == {"password": "test-only-viewer-password"}
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/api/browser/viewer-password", headers={"Origin": "https://untrusted.example"}).status_code == 403
        assert client.post("/api/browser/open", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        browser.open_manual.assert_not_called()


def test_robot_cycle_status_pdf_history_and_pause(database, candidate, job):
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value, jobs.list.return_value = candidate, [job]
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        path = "/api/robots/" + str(candidate.id)
        assert client.get(path).json()["source"] == "linkedin_indeed"
        assert client.put(path, json={"source": "demo", "intervalMinutes": 60}).status_code == 400
        assert client.put(path, json={"source": "manual", "intervalMinutes": 60}).status_code == 200
        assert client.post(path + "/run").json()["lastSelected"] == 1
        client.post(path + "/run").raise_for_status()
        applications = client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()
        assert len(applications) == 1
        route = "/api/applications/" + applications[0]["id"]
        assert client.get(route + "/resume.pdf").content.startswith(b"%PDF")
        assert set(client.get(route + "/resume").json()["skills"]) <= set(candidate.profile.skills)
        assert client.patch(route + "/status", json={"status": "SENT"}).status_code == 400
        assert client.patch(route + "/status", json={"status": "SENT", "receipt": "Envio manual comprovado"}).json()["sentAt"]
        assert client.patch(route + "/status", json={"status": "INTERVIEW"}).status_code == 200
        assert client.patch(route + "/status", json={"status": "HIRED"}).status_code == 200
        assert len(client.get(route + "/history").json()) == 4
        assert client.patch(route + "/status", json={"status": "SENT", "receipt": "Não permitido"}).status_code == 409
        client.post(path + "/start").raise_for_status()
        first = app.state.service.run(candidate.id, scheduled=True)
        assert app.state.service.run(candidate.id, scheduled=True) == first
        client.post(path + "/pause").raise_for_status()
        client.post(path + "/stop").raise_for_status()
        assert client.post(path + "/run").status_code == 409


def test_partial_collection_and_total_failure_rollback(database, candidate, job):
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    collected = job.model_copy(update={"source": "linkedin"})
    def collect(source, search):
        if source == "linkedin":
            return [collected]
        raise AppError(503, "Verificação manual pendente")
    jobs.collect.side_effect = collect
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        path = "/api/robots/" + str(candidate.id)
        result = client.post(path + "/run").json()
        assert result["lastSelected"] == 1 and "indeed" in result["lastError"]
        assert jobs.collect.call_args.args[1].location == candidate.city
        jobs.collect.side_effect = AppError(503, "Acesso restrito")
        assert client.post(path + "/run").status_code == 503
        assert "Acesso restrito" in client.get(path).json()["lastError"]
        assert len(client.get(path + "/analyses").json()) == 1


def test_concurrent_cycles_cannot_create_duplicate_applications(database, candidate, job):
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    entered, release = threading.Event(), threading.Event()
    def collect(source):
        entered.set()
        assert release.wait(10)
        return [job]
    jobs.list.side_effect = collect
    app = automation_app(database("automation"), profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        path = "/api/robots/" + str(candidate.id)
        client.put(path, json={"source": "manual", "intervalMinutes": 60}).raise_for_status()
        with ThreadPoolExecutor() as executor:
            first = executor.submit(client.post, path + "/run")
            try:
                assert entered.wait(5)
                assert client.post(path + "/run").status_code == 409
            finally:
                release.set()
            assert first.result(10).status_code == 200
        assert len(client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()) == 1


def test_career_tracks_collect_separately_and_create_one_application(database, candidate, job):
    from jobhunter.models import CandidateInput
    preferences = candidate.preferences.model_copy(update={
        'careerTracks':['BACKEND_JAVA_PYTHON','CYBERSECURITY_INTERNSHIP','DATA_INTERNSHIP'],
        'desiredRoles':[], 'desiredKeywords':[], 'interestAreas':[], 'excludedAreas':[],
        'locations':[], 'workModes':[], 'seniorities':[], 'minimumScore':0,
    })
    candidate = candidate.model_copy(update={'preferences':preferences})
    with TestClient(profiles_app(database('profiles'))) as client:
        body = CandidateInput.model_validate(candidate.model_dump(exclude={'id'})).model_dump(mode='json')
        result = client.post('/api/candidates', json=body)
        assert result.status_code == 201
        assert client.get(result.headers['location']).json()['preferences']['careerTracks'] == preferences.careerTracks
    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    jobs.collect.return_value = [job.model_copy(update={'source':'linkedin', 'seniority':'JUNIOR'})]
    with TestClient(automation_app(database('automation'), profiles, jobs, scheduler=False)) as client:
        route = '/api/robots/' + str(candidate.id)
        client.put(route, json={'source':'linkedin','intervalMinutes':60}).raise_for_status()
        result = client.post(route+'/run')
        assert result.status_code == 200 and result.json()['lastScanned'] == 1
        assert jobs.collect.call_count == 3
        assert len(client.get('/api/applications', params={'candidateId':str(candidate.id)}).json()) == 1
