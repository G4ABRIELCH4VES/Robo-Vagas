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
    reader.visit.side_effect = lambda url, selector: listing if ("/search/" in url or "/jobs?" in url) else detail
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
