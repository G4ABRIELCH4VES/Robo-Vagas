from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from jobhunter.automation.app import create_app
from jobhunter.automation.pdf import render_pdf
from jobhunter.domain import RuleBasedMatching, compose_resume, verify_resume
from jobhunter.models import ProfessionalProfile, Resume
from jobhunter.web import AppError
from pydantic import ValidationError
from pypdf import PdfReader


def test_fixed_facts_and_job_specific_skills_projects_and_aliases(candidate, job):
    p = candidate.profile
    p.summary = "Formação em desenvolvimento de sistemas, com projetos pessoais."
    p.skills = ["Python", "Java", "framework springboot", "Docker", "Django"]
    p.projects = ["Aplicação Django com Python.", "API Java com Spring Boot e Docker."]
    p.languages = ["Português - nativo", "Inglês - básico"]
    from pydantic import HttpUrl

    p.links = [HttpUrl("https://github.com/example")]
    # Revalidate URLs just as a real profile API update does.
    candidate.profile = ProfessionalProfile.model_validate(p.model_dump())
    java = job.model_copy(
        update={
            "title": "Backend Java Jr",
            "description": "APIs Java com Spring Boot e Docker",
            "requirements": [],
        }
    )
    python = job.model_copy(
        update={"title": "Estágio Python", "description": "Python e Django", "requirements": []}
    )
    first = compose_resume(candidate, RuleBasedMatching().analyze(candidate, java))
    second = compose_resume(candidate, RuleBasedMatching().analyze(candidate, python))
    assert first.skills == ["Java", "framework springboot", "Docker"]
    assert second.skills == ["Python", "Django", "Docker"]
    assert first.projects[0].startswith("API Java") and second.projects[0].startswith("Aplicação Django")
    assert first.education == second.education == p.education
    assert first.languages == second.languages == p.languages
    assert first.links == second.links == candidate.profile.links
    assert first.summary.startswith(p.summary) and "Spring Boot" in first.summary
    assert first.targetTitle != second.targetTitle
    assert first.qualities == p.qualities[:4]
    assert first.templateVersion == "targeted-v1"
    for field, value in [
        ("summary", "Tenho experiência profissional que não cadastrei."),
        ("languages", ["Inglês - fluente"]),
    ]:
        with pytest.raises(AppError, match="ausentes"):
            verify_resume(candidate, first.model_copy(update={field: value}))


def test_new_profile_fields_are_optional_and_urls_cannot_embed_credentials(candidate):
    old = candidate.profile.model_dump(exclude={"summary", "languages", "links"})
    parsed = ProfessionalProfile.model_validate(old)
    assert parsed.summary == "" and parsed.languages == [] and parsed.links == []
    for url in ["javascript:alert(1)", "https://user:secret@example.com/profile"]:
        with pytest.raises(ValidationError):
            ProfessionalProfile.model_validate({**old, "links": [url]})


def test_preview_is_read_only_and_regeneration_preserves_old_snapshot_and_sent_copy(database, candidate, job):
    from unittest.mock import Mock

    profiles, jobs = Mock(), Mock()
    profiles.get.return_value = candidate
    jobs.get.return_value = job
    jobs.list.return_value = [job]
    db = database("automation")
    app = create_app(db, profiles, jobs, scheduler=False)
    with TestClient(app) as client:
        route = "/api/robots/" + str(candidate.id)
        client.put(route, json={"source": "manual", "intervalMinutes": 60}).raise_for_status()
        client.post(route + "/run").raise_for_status()
        application = client.get("/api/applications", params={"candidateId": str(candidate.id)}).json()[0]
        path = "/api/applications/" + application["id"]
        with db.connection() as c:
            old = c.execute("SELECT id,document FROM resumes").fetchone()
            old_document = old["document"]
        candidate.profile.summary = "Resumo revisado e cadastrado pelo candidato."
        response = client.get(path + "/resume-preview.pdf")
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert candidate.profile.summary in "\n".join(
            p.extract_text() for p in PdfReader(BytesIO(response.content)).pages
        )
        with db.connection() as c:
            assert c.execute("SELECT count(*) AS n FROM resumes").fetchone()["n"] == 1
        updated = client.post(path + "/resume/regenerate").json()
        assert updated["resumeId"] != str(old["id"]) and updated["status"] == "AWAITING_ACTION"
        assert not updated["automaticRequested"]
        assert updated['resumeReviewPending']
        from jobhunter.automation.submissions import SubmissionService
        candidate.preferences.automaticApplications=True
        # A worker may have selected this ID before regeneration cleared the request.
        SubmissionService(app.state.service).submit(updated['id'],automatic=True)
        jobs.submit.assert_not_called()
        client.post(route+'/run').raise_for_status()
        after_search=client.get(path).json()
        assert after_search['resumeId']==updated['resumeId']
        assert after_search['resumeReviewPending'] and not after_search['automaticRequested']
        with db.connection() as c:
            assert (
                c.execute("SELECT document FROM resumes WHERE id=%s", (old["id"],)).fetchone()["document"]
                == old_document
            )
            assert c.execute("SELECT count(*) AS n FROM resumes").fetchone()["n"] == 2
        client.patch(
            path + "/status", json={"status": "SENT", "receipt": "Envio manual informado pelo candidato"}
        ).raise_for_status()
        sent_pdf = client.get(path + "/resume.pdf").content
        candidate.profile.summary = "Outra edição posterior ao envio."
        assert client.post(path + "/resume/regenerate").status_code == 409
        text = "\n".join(
            p.extract_text() for p in PdfReader(BytesIO(client.get(path + "/resume.pdf").content)).pages
        )
        assert candidate.profile.summary not in text
        assert "Resumo revisado" in text
        assert (
            PdfReader(BytesIO(sent_pdf)).metadata.title
            == PdfReader(BytesIO(client.get(path + "/resume.pdf").content)).metadata.title
        )


def test_historic_resume_keeps_classic_template_and_new_pdf_escapes_markup(candidate, job):
    resume = compose_resume(candidate, RuleBasedMatching().analyze(candidate, job))
    old = resume.model_dump(exclude={"summary", "languages", "links", "targetCompany", "templateVersion"})
    old["qualities"] = ["Qualidade cadastrada"]
    classic = Resume.model_validate(old)
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_pdf(classic))).pages)
    assert "Qualidades" in text and classic.templateVersion == "classic"
    resume.projects = ["API <b>texto literal</b> & dados"]
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_pdf(resume))).pages)
    assert "<b>texto literal</b>" in text and "HARD SKILLS" in text
