"""Explicit career tracks: role, technology and seniority are independent gates."""
import re

from .models import JobSearch

TRACKS = {
    "BACKEND_JAVA_PYTHON": ('Backend Java/Python — estágio ou júnior', '("backend" OR "back-end" OR "desenvolvedor" OR "software engineer") AND ("Java" OR "Python")', ["ESTAGIO", "JUNIOR"]),
    "CYBERSECURITY_INTERNSHIP": ('Cibersegurança — estágio', '("cibersegurança" OR "cybersecurity" OR "segurança da informação" OR "information security" OR "SOC" OR "pentest")', ["ESTAGIO"]),
    "DATA_INTERNSHIP": ('Dados — estágio', '("analista de dados" OR "data analyst" OR "ciência de dados" OR "data science" OR "engenharia de dados" OR "data engineer" OR "business intelligence")', ["ESTAGIO"]),
}


def searches(candidate):
    p = candidate.preferences
    return [JobSearch(keywords=TRACKS[track][1], location=p.locations[0] if p.locations else "",
                      workModes=p.workModes, seniorities=TRACKS[track][2]) for track in dict.fromkeys(p.careerTracks)]


def match_track(job, tracks, normalize, contains):
    title = normalize(job.title)
    body = title + " " + normalize(job.description)
    level = job.seniority.upper()
    # An explicit senior/pleno title always takes precedence over a stray junior mention.
    if re.search(r"\b(senior|sr|pleno|mid.level|lead|principal|staff)\b", title):
        level = "SENIOR"
    elif re.search(r"\b(estagio|estagiari[oa]|intern|internship)\b", title):
        level = "ESTAGIO"
    elif re.search(r"\b(junior|jr)\b", title):
        level = "JUNIOR"
    data = bool(re.search(r"\b(analise de dados|analista de dados|ciencia de dados|cientista de dados|engenharia de dados|engenheir[oa] de dados|data analyst|data scien\w*|data engineer\w*|business intelligence|analytics|analista de bi|estagio (em |de )?dados|estagiari[oa] (em |de )?dados)\b", title))
    cyber = bool(re.search(r"\b(ciberseguranca|cyber\s?security|seguranca (da informacao|cibernetica)|information security|security (analyst|engineer)|pentest\w*|soc|infosec)\b", title))
    backend = bool(re.search(r"\bback[\s-]?end\b", title))
    developer = bool(re.search(r"\b(desenvolvedor\w*|desenvolvimento|developer|software engineer|engenheir[oa] de software|engenharia de software|programador\w*)\b", title))
    server = bool(re.search(r"\b(back[\s-]?end|apis?|rest|spring\w*|django|fastapi|flask)\b", body))
    unrelated = bool(re.search(r"\b(front[\s-]?end|android|ios|mobile|sre|devops)\b", title))
    backend = not unrelated and (backend or (not data and not cyber and developer and server))
    technology = any(contains(body, language) for language in ["Java", "Python"])
    for track in tracks:
        relevant = {"BACKEND_JAVA_PYTHON": backend and technology, "CYBERSECURITY_INTERNSHIP": cyber, "DATA_INTERNSHIP": data}[track]
        if relevant and level in TRACKS[track][2]:
            return TRACKS[track][0]
    return None
