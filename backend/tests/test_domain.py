from io import BytesIO

import pytest
from jobhunter.automation.pdf import render_pdf
from jobhunter.domain import (
    RuleBasedMatching,
    canonical_url,
    compose_resume,
    contains_term,
    search_for,
    verify_resume,
)
from jobhunter.models import CandidateInput, JobSearch
from jobhunter.web import AppError
from pydantic import ValidationError
from pypdf import PdfReader


def test_matching_filters_and_scores(candidate, job):
    matching = RuleBasedMatching()
    assert matching.analyze(candidate, job).score == 100
    assert matching.analyze(candidate, job.model_copy(update={"area": "QA"})).decision == "DISCARDED"
    missing = matching.analyze(candidate, job.model_copy(update={"requirements": ["Java", "Spring", "AWS"]}))
    assert missing.score == 67
    assert missing.missingRequirements == ["AWS"]
    assert contains_term("JavaScript", "Java") is False
    assert contains_term("Java, C++ e São Paulo", "C++")
    assert contains_term("São Paulo", "sao paulo")


def test_missing_requirements_preserves_explicit_fallback(candidate, job):
    analysis = RuleBasedMatching().analyze(candidate, job.model_copy(update={"requirements": []}))
    assert analysis.score == 50
    assert "indisponíveis" in analysis.reason


def test_search_uses_preferences_and_never_contact_data(candidate):
    candidate.preferences.desiredRoles = ["Analista de dados", "Assistente administrativo"]
    candidate.preferences.desiredKeywords = ["Excel", "SQL"]
    candidate.preferences.locations = ["Curitiba", "São Paulo"]
    search = search_for(candidate)
    assert search.keywords == '("Analista de dados" OR "Assistente administrativo") AND ("Excel" OR "SQL")'
    assert search.location == "Curitiba"
    assert candidate.email not in search.model_dump_json()
    assert candidate.phone not in search.model_dump_json()


def test_search_fallback_and_empty_criteria(candidate):
    assert search_for(candidate).location == candidate.city
    candidate.profile.skills = []
    with pytest.raises(AppError, match="Informe cargos"):
        search_for(candidate)


def test_resume_is_factual_and_pdf_paginates(candidate, job):
    candidate.profile.experiences = ["Experiência verdadeira: João trabalhou com APIs. " * 90] * 10
    analysis = RuleBasedMatching().analyze(candidate, job)
    resume = compose_resume(candidate, analysis)
    verify_resume(candidate, resume)
    assert set(resume.skills) <= set(candidate.profile.skills)
    with pytest.raises(AppError, match="ausentes"):
        verify_resume(candidate, resume.model_copy(update={"skills": ["Habilidade inventada"]}))
    pdf = render_pdf(resume)
    assert pdf.startswith(b"%PDF")
    document = PdfReader(BytesIO(pdf))
    assert len(document.pages) > 1
    text = "\n".join(page.extract_text() for page in document.pages)
    assert "João" in text and "Java" in text


def test_url_identity_and_contract_validation(candidate):
    assert canonical_url("https://EXAMPLE.com:443/jobs/1/?utm_source=email&id=42#top") == "https://example.com/jobs/1?id=42"
    with pytest.raises(AppError):
        canonical_url("javascript:alert(1)")
    body = candidate.model_dump(exclude={"id"})
    body["preferences"].pop("desiredRoles")
    body["preferences"].pop("desiredKeywords")
    assert CandidateInput.model_validate(body).preferences.desiredRoles == []
    with pytest.raises(ValidationError):
        CandidateInput.model_validate({**body, "unrecognized": True})
    with pytest.raises(ValidationError):
        JobSearch(keywords="", location="Brasil", workModes=[], seniorities=[])
