import os
import re
import time
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
from pydantic import ValidationError

from jobhunter.domain import normalize
from jobhunter.models import Job, JobSearch
from jobhunter.web import AppError, dependency

from .browser import BrowserManager, no_results


class JobProvider(Protocol):
    name: str
    def collect(self, search: JobSearch | None) -> list[Job]: ...


@dataclass(frozen=True)
class Card:
    id: str
    title: str
    company: str
    location: str
    url: str


def text(page, selector):
    element = page.select_one(selector)
    return element.get_text(" ", strip=True) if element else ""


def level(value):
    value = normalize(value)
    for pattern, code in [(r"intern|estagio|estagiario", "ESTAGIO"), (r"director|executive|diretor|lideranca|lead", "LEAD"),
                          (r"senior|\bsr\b", "SENIOR"), (r"associate|mid.level|pleno", "PLENO"), (r"entry.level|junior|\bjr\b", "JUNIOR")]:
        if re.search(pattern, value):
            return code
    return "UNSPECIFIED"


def mode(value):
    value = normalize(value)
    for pattern, code in [(r"hybrid|hibrid[oa]", "HYBRID"), (r"remote|remot[oa]|home office|telecommut", "REMOTE"), (r"on.site|onsite|presencial", "ONSITE")]:
        if re.search(pattern, value):
            return code
    return "UNSPECIFIED"


class SeleniumProvider:
    name: str
    card_selector: str
    detail_selector: str

    def __init__(self, browser: BrowserManager, max_jobs=None, max_pages=2, timeout=90):
        self.browser = browser
        self.max_jobs = int(max_jobs or os.getenv("SCRAPING_MAX_JOBS", "10"))
        self.max_pages, self.timeout = max_pages, timeout
        if not 1 <= self.max_jobs <= 25 or not 1 <= max_pages <= 5:
            raise ValueError("Limites inválidos para a coleta.")

    def collect(self, search):
        if not search:
            raise AppError(400, "Informe os critérios da busca.")
        jobs, seen = {}, set()
        deadline = time.monotonic() + self.timeout
        with self.browser.collection() as browser:
            for page in range(self.max_pages):
                if len(jobs) >= self.max_jobs or time.monotonic() >= deadline:
                    break
                listing = browser.visit(self.search_url(search, page), self.card_selector)
                cards = self.cards(listing)
                if not cards:
                    if no_results(listing):
                        break
                    raise dependency(f"{self.name}: a listagem mudou ou não contém vagas legíveis.")
                fresh = 0
                for card in cards:
                    if len(jobs) >= self.max_jobs or time.monotonic() >= deadline:
                        break
                    if card.id in seen:
                        continue
                    seen.add(card.id)
                    fresh += 1
                    detail = browser.visit(card.url, self.detail_selector)
                    try:
                        jobs[card.id] = self.detail(card, detail)
                    except ValidationError as error:
                        raise dependency(f"{self.name}: a fonte retornou uma descrição incompleta ou inválida.") from error
                if not fresh:
                    break
        if not jobs and time.monotonic() >= deadline:
            raise dependency(f"{self.name}: tempo de coleta excedido.")
        return list(jobs.values())

    @staticmethod
    def allowed(url, domain):
        uri = urlsplit(url)
        return uri.scheme == "https" and not uri.username and not uri.password and not uri.port and uri.hostname and (uri.hostname == domain or uri.hostname.endswith("." + domain))


class LinkedInProvider(SeleniumProvider):
    name = "linkedin"
    card_selector = ".base-search-card, .job-search-card, .jobs-search-results__list, .job-card-container"
    detail_selector = ".show-more-less-html__markup, .description__text, .jobs-description__content"

    def search_url(self, search, page):
        params = {"keywords": search.keywords, "location": search.location, "start": page * 25}
        modes = [{"REMOTE": "2", "HYBRID": "3", "ONSITE": "1"}[m] for m in search.workModes if m in {"REMOTE", "HYBRID", "ONSITE"}]
        if modes:
            params["f_WT"] = ",".join(modes)
        return "https://www.linkedin.com/jobs/search/?" + urlencode(params)

    def cards(self, page):
        cards = []
        for item in page.select(".base-search-card, .job-search-card, .job-card-container"):
            link = item.select_one("a.base-card__full-link, a[href*='/jobs/view/']")
            url = urljoin("https://www.linkedin.com", link.get("href", "")) if link else ""
            if not self.allowed(url, "linkedin.com"):
                continue
            match = re.search(r"(?:-|/)(\d+)(?:[/?#]|$)", url)
            title, company = text(item, ".base-search-card__title, h3, .job-card-list__title"), text(item, ".base-search-card__subtitle, h4, .job-card-container__primary-description")
            if match and title and company:
                job_id = match[1]
                cards.append(Card(job_id, title[:250], company[:200], text(item, ".job-search-card__location, .job-card-container__metadata-item"), f"https://www.linkedin.com/jobs/view/{job_id}/"))
        return cards

    def detail(self, card, page):
        location = text(page, ".topcard__flavor--bullet, .job-details-jobs-unified-top-card__primary-description-container") or card.location
        seniority = ""
        for item in page.select(".description__job-criteria-item"):
            if any(term in normalize(text(item, ".description__job-criteria-subheader")) for term in ["seniority", "experiencia"]):
                seniority = text(item, ".description__job-criteria-text")
        return Job(source=self.name, externalId=card.id, title=card.title, company=card.company,
                   description=text(page, self.detail_selector)[:30000], requirements=[], location=(location or "Não informada")[:200],
                   workMode=mode(location + " " + text(page, ".topcard__workplace-type")), seniority=level(seniority or card.title), url=card.url, area="Outros")


class IndeedProvider(SeleniumProvider):
    name = "indeed"
    card_selector = ".job_seen_beacon, .cardOutline, .jobsearch-ResultsList"
    detail_selector = "#jobDescriptionText, [data-testid=jobsearch-JobComponent-description]"

    def search_url(self, search, page):
        return "https://br.indeed.com/jobs?" + urlencode({"q": search.keywords, "l": search.location, "start": page * 10})

    def cards(self, page):
        cards = []
        for item in page.select(".job_seen_beacon, .cardOutline"):
            link = item.select_one("a.jcs-JobTitle, .jobTitle a, a[data-jk]")
            url = urljoin("https://br.indeed.com", link.get("href", "")) if link else ""
            if not self.allowed(url, "indeed.com"):
                continue
            job_id = link.get("data-jk") or parse_qs(urlsplit(url).query).get("jk", [""])[0]
            title, company = text(item, ".jobTitle span[title], .jobTitle, a.jcs-JobTitle"), text(item, "[data-testid=company-name], .companyName")
            if re.fullmatch(r"[A-Za-z0-9]{1,200}", job_id) and title and company:
                cards.append(Card(job_id, title[:250], company[:200], text(item, "[data-testid=text-location], [data-testid=job-location], .companyLocation"), f"https://br.indeed.com/viewjob?jk={job_id}"))
        return cards

    def detail(self, card, page):
        location = text(page, "[data-testid=job-location], [data-testid=inlineHeader-companyLocation]") or card.location
        return Job(source=self.name, externalId=card.id, title=card.title, company=card.company,
                   description=text(page, self.detail_selector)[:30000], requirements=[], location=(location or "Não informada")[:200],
                   workMode=mode(location + " " + text(page, "[data-testid=jobDetails-workplaceType]")), seniority=level(card.title), url=card.url, area="Outros")


class ArbeitnowProvider:
    name = "arbeitnow"

    def collect(self, search):
        try:
            response = httpx.get("https://www.arbeitnow.com/api/job-board-api", timeout=20)
            response.raise_for_status()
            jobs = []
            for item in response.json()["data"][:100]:
                jobs.append(Job(source=self.name, externalId=item["slug"], title=item["title"], company=item["company_name"],
                                description=BeautifulSoup(item["description"], "html.parser").get_text(" ", strip=True), requirements=[],
                                location=item.get("location") or "Não informada", workMode="REMOTE" if item.get("remote") else "ONSITE",
                                seniority="UNSPECIFIED", url=item["url"], area=", ".join(item.get("tags") or ["Outros"])[:100]))
            return jobs
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise dependency("Não foi possível consultar a API Arbeitnow.") from error
