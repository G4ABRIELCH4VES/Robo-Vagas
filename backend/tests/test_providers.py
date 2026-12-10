from pathlib import Path
from unittest.mock import Mock

import pytest
from bs4 import BeautifulSoup
from jobhunter.jobs.browser import BrowserManager
from jobhunter.jobs.providers import IndeedProvider, LinkedInProvider
from jobhunter.models import JobSearch
from jobhunter.web import AppError


@pytest.mark.parametrize("provider,prefix", [(LinkedInProvider, "linkedin"), (IndeedProvider, "indeed")])
def test_platform_parsing_pagination_and_dedup(provider, prefix):
    browser, reader = Mock(spec=BrowserManager), Mock()
    browser.collection.return_value.__enter__ = Mock(return_value=reader)
    browser.collection.return_value.__exit__ = Mock(return_value=False)
    folder = Path(__file__).parent / "fixtures"
    listing = BeautifulSoup((folder / f"{prefix}-search.html").read_text(), "html.parser")
    detail = BeautifulSoup((folder / f"{prefix}-detail.html").read_text(), "html.parser")
    reader.visit.side_effect = lambda url, selector, **kwargs: listing if ("/search/" in url or "/jobs?" in url) else detail
    collector = provider(browser)
    search = JobSearch(keywords='"Backend" AND "Java"', location="São Paulo", workModes=["REMOTE"], seniorities=[])
    result = collector.collect(search)
    assert len(result) == 1 and result[0].source == prefix
    assert result[0].requirements == [] and not result[0].automaticSubmissionAllowed
    assert result[0].workMode == ("REMOTE" if prefix == "linkedin" else "HYBRID")
    assert result[0].seniority == ("SENIOR" if prefix == "linkedin" else "PLENO")
    assert "trackingId" not in result[0].url
    assert "S%C3%A3o+Paulo" in reader.visit.call_args_list[0].args[0]
    assert len(reader.visit.call_args_list) == 3


def test_malicious_link_and_unrecognized_page_never_become_fake_results():
    page = BeautifulSoup("<div class=base-search-card><a href='https://linkedin.com.attacker.example/jobs/view/123/'>Fake</a><h3>Job</h3><h4>Company</h4></div>", "html.parser")
    assert LinkedInProvider(Mock()).cards(page) == []
    browser, reader = Mock(spec=BrowserManager), Mock()
    browser.collection.return_value.__enter__ = Mock(return_value=reader)
    browser.collection.return_value.__exit__ = Mock(return_value=False)
    reader.visit.return_value = page
    with pytest.raises(AppError, match="listagem"):
        LinkedInProvider(browser).collect(JobSearch(keywords="Java", location="Brasil", workModes=[], seniorities=[]))


def sdui_fixture(name):
    return BeautifulSoup((Path(__file__).parent / "fixtures" / f"linkedin-sdui-{name}.html").read_text(), "html.parser")


def test_authenticated_sdui_uses_component_ids_without_duplicate_or_selected_text():
    provider = LinkedInProvider(Mock())
    cards = provider.cards(sdui_fixture("search"))
    assert len(cards) == 2
    assert cards[0].id == "1234567890"
    assert cards[0].title == "Backend Java Jr"
    assert cards[0].company == "Empresa de teste"
    assert cards[0].url == "https://www.linkedin.com/jobs/view/1234567890/"
    assert cards[1].location == "Curitiba (Híbrido)"


def test_sdui_description_includes_sibling_lists_but_not_profile_or_company_text():
    provider = LinkedInProvider(Mock())
    card = provider.cards(sdui_fixture("search"))[0]
    page = sdui_fixture("detail")
    job = provider.detail(card, page)
    assert "Java e Spring" in job.description
    assert "integrações com PostgreSQL" in job.description
    assert "Docker e Git" in job.description
    assert "Informação privada" not in job.description
    assert "Texto institucional" not in job.description
    assert job.workMode == "REMOTE" and job.seniority == "JUNIOR"
    assert provider.detail_ready(page, "https://www.linkedin.com/jobs/search-results/", card)


def test_sdui_waits_for_the_requested_job_instead_of_accepting_stale_detail():
    provider = LinkedInProvider(Mock())
    card = provider.cards(sdui_fixture("search"))[0]
    page = sdui_fixture("detail")
    page.select_one('a[href*="/jobs/view/"]')["href"] = "https://www.linkedin.com/jobs/view/9876543210/"
    assert not provider.detail_ready(page, card.url, card)
    page.select_one("a").decompose()
    assert provider.detail_ready(page, card.url, card)
    assert not provider.detail_ready(page, "https://www.linkedin.com/jobs/view/9876543210/", card)


def test_company_only_expandable_box_is_not_a_job_description():
    provider = LinkedInProvider(Mock())
    page = BeautifulSoup('<section><h2>Sobre a empresa</h2><span data-testid="expandable-text-box">Institucional</span></section>', "html.parser")
    assert provider.description(page) == ""
