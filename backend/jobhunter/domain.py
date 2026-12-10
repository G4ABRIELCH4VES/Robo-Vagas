import hashlib
import math
import re
import unicodedata
from typing import Protocol
from urllib.parse import urlsplit, urlunsplit

from .career import match_track, searches
from .models import Analysis, Candidate, Job, JobSearch, Resume
from .web import AppError


def normalize(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", value) if not unicodedata.category(c).startswith("M")).lower().strip()


def contains_term(text: str, term: str) -> bool:
    term = normalize(term)
    return bool(term and re.search(r"(?<![^\W_])" + re.escape(term) + r"(?![^\W_])", normalize(text)))


def canonical_url(value: str) -> str:
    uri = urlsplit(value)
    if uri.scheme.lower() not in {"http", "https"} or not uri.hostname or uri.username or uri.password:
        raise AppError(400, "URL inválida.")
    query = "&".join(sorted(p for p in uri.query.split("&") if p and not re.match(r"(?i)(utm_[^=]*|ref|source|fbclid|gclid)=", p)))
    host = uri.hostname.lower()
    if uri.port and not (uri.port == 443 and uri.scheme == "https" or uri.port == 80 and uri.scheme == "http"):
        host += f":{uri.port}"
    return urlunsplit((uri.scheme.lower(), host, uri.path.rstrip("/"), query, ""))


def fingerprint(job: Job) -> str:
    value = re.sub(r"\s+", " ", normalize(f"{job.title}|{job.company}|{job.location}|{job.description}"))
    return hashlib.sha256(value.encode()).hexdigest()


def search_for(candidate: Candidate) -> JobSearch:
    if candidate.preferences.careerTracks:
        return searches(candidate)[0]
    def alternatives(values):
        terms = " OR ".join('"' + value.replace('"', " ").strip() + '"' for value in values)
        return f"({terms})" if len(values) > 1 else terms
    p = candidate.preferences
    query = " AND ".join(filter(None, [alternatives(p.desiredRoles), alternatives(p.desiredKeywords)]))
    query = query or alternatives(candidate.profile.skills)
    if not query:
        raise AppError(400, "Informe cargos, palavras-chave ou habilidades antes de buscar vagas.")
    return JobSearch(keywords=query, location=p.locations[0] if p.locations else candidate.city,
                     workModes=p.workModes, seniorities=p.seniorities)


def searches_for(candidate: Candidate) -> list[JobSearch]:
    return searches(candidate) if candidate.preferences.careerTracks else [search_for(candidate)]


class MatchingStrategy(Protocol):
    def analyze(self, candidate: Candidate, job: Job) -> Analysis: ...


class RuleBasedMatching:
    def analyze(self, candidate: Candidate, job: Job) -> Analysis:
        p = candidate.preferences
        searchable = job.area + " " + job.title
        text = searchable + " " + job.description + " " + " ".join(job.requirements)
        track = match_track(job, p.careerTracks, normalize, contains_term) if p.careerTracks else None
        checks = [
            (not job.active, "Vaga inativa."),
            (bool(p.careerTracks) and not track, "Área, tecnologia ou nível fora das trilhas escolhidas; nível ausente não é presumido."),
            (any(contains_term(searchable, x) for x in p.excludedAreas), "Área excluída pelo candidato."),
            (bool(p.desiredRoles) and not any(contains_term(job.title, x) for x in p.desiredRoles), "Título fora dos cargos ou tipos de vaga desejados."),
            (bool(p.desiredKeywords) and not any(contains_term(text, x) for x in p.desiredKeywords), "Vaga sem as palavras-chave desejadas."),
            (bool(p.interestAreas) and not any(contains_term(searchable + " " + job.description, x) for x in p.interestAreas), "Fora das áreas de interesse."),
            (bool(p.workModes) and job.workMode.lower() not in [x.lower() for x in p.workModes], "Modalidade fora das preferências."),
            (bool(p.locations) and not any(contains_term(job.location, x) for x in p.locations), "Localização fora das preferências."),
            (bool(p.seniorities) and job.seniority.lower() not in [x.lower() for x in p.seniorities], "Senioridade fora das preferências ou não informada."),
        ]
        for discarded, reason in checks:
            if discarded:
                return Analysis(candidateId=candidate.id, job=job, score=0, matchedRequirements=[],
                                missingRequirements=[], decision="DISCARDED", reason=reason)
        requirements = job.requirements or candidate.profile.skills
        matched, missing = [], []
        for requirement in requirements:
            found = (any(normalize(s) == normalize(requirement) for s in candidate.profile.skills)
                     if job.requirements else contains_term(job.title + " " + job.description, requirement))
            (matched if found else missing).append(requirement)
        score = math.floor(100 * len(matched) / len(requirements) + .5) if requirements else 0
        reason = ("Cobertura dos requisitos informados pela fonte; requisitos ausentes reduzem a pontuação."
                  if job.requirements else "Cobertura das habilidades cadastradas no texto da vaga; requisitos estruturados indisponíveis.")
        if track:
            reason = f"Trilha compatível: {track}. " + reason
        return Analysis(candidateId=candidate.id, job=job, score=score, matchedRequirements=matched,
                        missingRequirements=missing, decision="SELECTED" if score >= p.minimumScore else "DISCARDED", reason=reason)


def compose_resume(candidate: Candidate, analysis: Analysis) -> Resume:
    p, job = candidate.profile, analysis.job
    text = job.title + " " + job.description + " " + " ".join(job.requirements)
    skills = [skill for skill in p.skills if contains_term(text, skill)]
    if not skills and not candidate.preferences.careerTracks:
        skills = p.skills.copy()
    resume = Resume(candidateId=candidate.id, jobId=job.id, name=candidate.name, email=str(candidate.email),
                    phone=candidate.phone, city=candidate.city, targetTitle=f"Candidatura: {job.title} | {job.company}",
                    education=p.education, skills=skills, qualities=p.qualities.copy(), experiences=p.experiences.copy(),
                    projects=p.projects.copy(), certifications=p.certifications.copy())
    verify_resume(candidate, resume)
    return resume


def verify_resume(candidate: Candidate, resume: Resume):
    same = resume.candidateId == candidate.id and all(getattr(resume, f) == getattr(candidate, f) for f in ["name", "email", "phone", "city"])
    same = same and resume.education == candidate.profile.education
    same = same and all(set(getattr(resume, f)) <= set(getattr(candidate.profile, f)) for f in ["skills", "qualities", "experiences", "projects", "certifications"])
    if not same:
        raise AppError(400, "Currículo contém informações ausentes do perfil.")
