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
    return (
        "".join(c for c in unicodedata.normalize("NFD", value) if not unicodedata.category(c).startswith("M"))
        .lower()
        .strip()
    )


def contains_term(text: str, term: str) -> bool:
    term = normalize(term)
    return bool(term and re.search(r"(?<![^\W_])" + re.escape(term) + r"(?![^\W_])", normalize(text)))


def skill_matches(text: str, skill: str) -> bool:
    term = re.sub(r"^framework\s+", "", normalize(skill))
    if term in {"springboot", "spring boot", "spring-boot"}:
        return bool(re.search(r"\bspring[\s-]*boot\b", normalize(text)))
    aliases = {
        "microsservicos": ["microsservicos", "microservicos", "microservices", "microservice"],
        "arquitetura monolitica": ["arquitetura monolitica", "monolito", "monolitico", "monolithic"],
        "design patterns": ["design patterns", "padroes de projeto"],
        "html": ["html", "html5"],
        "css": ["css", "css3"],
        "javascript": ["javascript", "js"],
    }
    if term in aliases:
        return any(contains_term(text, alias) for alias in aliases[term])
    return contains_term(text, term)


def display_skill(skill: str) -> str:
    term = re.sub(r"^framework\s+", "", normalize(skill))
    return {
        "springboot": "Spring Boot",
        "spring boot": "Spring Boot",
        "spring-boot": "Spring Boot",
        "github": "GitHub",
        "docker": "Docker",
        "linux": "Linux",
        "django": "Django",
    }.get(term, skill)


def resume_summary(base: str, skills: list[str]) -> str:
    paragraphs = [base] if base else []
    if skills:
        highlights = [
            skill
            for skill in skills
            if not (
                normalize(skill) == "spring"
                and any(normalize(display_skill(other)) == "spring boot" for other in skills)
            )
        ][:3]
        paragraphs.append(
            "Foco técnico nesta oportunidade: "
            + ", ".join(display_skill(skill) for skill in highlights)
            + "."
        )
    return "\n".join(paragraphs)


def resume_skills(profile, job):
    text = job.title + " " + job.description + " " + " ".join(job.requirements)
    primary = [skill for skill in profile.skills if skill_matches(text, skill)]
    title = normalize(job.title)
    base = set()
    if re.search(r"dados|data analyst|data science|data engineer|analytics|business intelligence", title):
        base = {"python", "sql", "git", "github", "linux"}
    elif re.search(r"ciberseguranca|cybersecurity|seguranca|information security|pentest|\bsoc\b", title):
        base = {"linux", "python", "aws", "git", "docker"}
    elif re.search(r"backend|back-end|desenvolv|developer|software|programador", title) or any(
        skill_matches(text, f) for f in ["Spring Boot", "Django"]
    ):
        base = {
            "git",
            "github",
            "docker",
            "linux",
            "sql",
            "arquitetura de software",
            "design patterns",
            "solid",
            "microsservicos",
            "arquitetura monolitica",
        }
        if contains_term(text, "Java"):
            base |= {"spring", "spring boot", "springboot"}
        if contains_term(text, "Python"):
            base.add("django")
    supporting = [
        skill for skill in profile.skills if skill not in primary and normalize(display_skill(skill)) in base
    ]
    return (primary + supporting)[:16]


def canonical_url(value: str) -> str:
    uri = urlsplit(value)
    if uri.scheme.lower() not in {"http", "https"} or not uri.hostname or uri.username or uri.password:
        raise AppError(400, "URL inválida.")
    query = "&".join(
        sorted(
            p
            for p in uri.query.split("&")
            if p and not re.match(r"(?i)(utm_[^=]*|ref|source|fbclid|gclid)=", p)
        )
    )
    host = uri.hostname.lower()
    if uri.port and not (
        uri.port == 443 and uri.scheme == "https" or uri.port == 80 and uri.scheme == "http"
    ):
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
    return JobSearch(
        keywords=query,
        location=p.locations[0] if p.locations else candidate.city,
        workModes=p.workModes,
        seniorities=p.seniorities,
    )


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
            (
                bool(p.careerTracks) and not track,
                "Área, tecnologia ou nível fora das trilhas escolhidas; nível ausente não é presumido.",
            ),
            (any(contains_term(searchable, x) for x in p.excludedAreas), "Área excluída pelo candidato."),
            (
                bool(p.desiredRoles) and not any(contains_term(job.title, x) for x in p.desiredRoles),
                "Título fora dos cargos ou tipos de vaga desejados.",
            ),
            (
                bool(p.desiredKeywords) and not any(contains_term(text, x) for x in p.desiredKeywords),
                "Vaga sem as palavras-chave desejadas.",
            ),
            (
                bool(p.interestAreas)
                and not any(contains_term(searchable + " " + job.description, x) for x in p.interestAreas),
                "Fora das áreas de interesse.",
            ),
            (
                bool(p.workModes) and job.workMode.lower() not in [x.lower() for x in p.workModes],
                "Modalidade fora das preferências.",
            ),
            (
                bool(p.locations) and not any(contains_term(job.location, x) for x in p.locations),
                "Localização fora das preferências.",
            ),
            (
                bool(p.seniorities) and job.seniority.lower() not in [x.lower() for x in p.seniorities],
                "Senioridade fora das preferências ou não informada.",
            ),
        ]
        for discarded, reason in checks:
            if discarded:
                return Analysis(
                    candidateId=candidate.id,
                    job=job,
                    score=0,
                    matchedRequirements=[],
                    missingRequirements=[],
                    decision="DISCARDED",
                    reason=reason,
                )
        requirements = job.requirements or candidate.profile.skills
        matched, missing = [], []
        for requirement in requirements:
            found = (
                any(normalize(s) == normalize(requirement) for s in candidate.profile.skills)
                if job.requirements
                else skill_matches(job.title + " " + job.description, requirement)
            )
            (matched if found else missing).append(requirement)
        score = math.floor(100 * len(matched) / len(requirements) + 0.5) if requirements else 0
        reason = (
            "Cobertura dos requisitos informados pela fonte; requisitos ausentes reduzem a pontuação."
            if job.requirements
            else "Cobertura das habilidades cadastradas no texto da vaga; requisitos estruturados indisponíveis."
        )
        if track:
            reason = f"Trilha compatível: {track}. " + reason
        return Analysis(
            candidateId=candidate.id,
            job=job,
            score=score,
            matchedRequirements=matched,
            missingRequirements=missing,
            decision="SELECTED" if score >= p.minimumScore else "DISCARDED",
            reason=reason,
        )


def compose_resume(candidate: Candidate, analysis: Analysis) -> Resume:
    p, job = candidate.profile, analysis.job
    skills = resume_skills(p, job)
    requested = job.title + " " + job.description + " " + " ".join(job.requirements)

    def rank(value):
        return sum(
            (4 if skill_matches(requested, skill) else 1) for skill in skills if skill_matches(value, skill)
        )

    def prioritize(values, limit):
        ranked = sorted(values, key=lambda value: -rank(value))
        return ranked[:limit]

    resume = Resume(
        candidateId=candidate.id,
        jobId=job.id,
        name=candidate.name,
        email=str(candidate.email),
        phone=candidate.phone,
        city=candidate.city,
        targetTitle=job.title,
        targetCompany=job.company,
        templateVersion="targeted-v1",
        education=p.education,
        skills=skills,
        qualities=p.qualities[:4],
        experiences=prioritize(p.experiences, 4),
        projects=prioritize(p.projects, 3),
        certifications=prioritize(p.certifications, 5),
        summary=resume_summary(p.summary, skills),
        languages=p.languages.copy(),
        links=p.links.copy(),
    )
    verify_resume(candidate, resume)
    return resume


def verify_resume(candidate: Candidate, resume: Resume):
    same = resume.candidateId == candidate.id and all(
        getattr(resume, f) == getattr(candidate, f) for f in ["name", "email", "phone", "city"]
    )
    same = same and resume.education == candidate.profile.education
    same = same and all(
        set(getattr(resume, f)) <= set(getattr(candidate.profile, f))
        for f in ["skills", "qualities", "experiences", "projects", "certifications"]
    )
    same = (
        same and resume.languages == candidate.profile.languages and resume.links == candidate.profile.links
    )
    # Historic snapshots have no generated summary. A present summary is reproducible from saved facts.
    same = same and (
        not resume.summary or resume.summary == resume_summary(candidate.profile.summary, resume.skills)
    )
    if not same:
        raise AppError(400, "Currículo contém informações ausentes do perfil.")
