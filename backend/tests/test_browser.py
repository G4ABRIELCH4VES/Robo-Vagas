import os
from unittest.mock import Mock, PropertyMock
from urllib.parse import quote

import pytest
from jobhunter.jobs.browser import BrowserManager, blocked
from jobhunter.web import AppError


def driver(url="https://br.indeed.com/jobs", html="<title>Blocked - Indeed.com</title><h1>Access Denied</h1>"):
    result = Mock()
    result.current_url, result.page_source = url, html
    result.window_handles = ["tab1"]
    result.find_elements.return_value = []
    return result


def test_gate_detection_and_public_content():
    assert blocked("<title>Blocked - Indeed.com</title>", "https://br.indeed.com/jobs")
    assert blocked("<meta http-equiv=refresh content='1;url=https://www.linkedin.com'>", "https://www.linkedin.com/jobs/search")
    assert blocked("<h1>Login</h1>", "https://www.linkedin.com/authwall")
    assert not blocked("<title>Jobs</title><article class=job_seen_beacon>Vaga pública</article><iframe src='captcha' hidden></iframe>", "https://br.indeed.com/jobs")


def test_block_keeps_browser_for_human_and_prevents_automatic_retry():
    fake = driver()
    manager = BrowserManager(factory=lambda: fake)
    with pytest.raises(AppError, match="restringiu"):
        with manager.collection() as browser:
            browser.visit("https://br.indeed.com/jobs", ".job_seen_beacon")
    assert manager.state == "MANUAL"
    fake.quit.assert_not_called()
    with pytest.raises(AppError, match="intervenção"):
        with manager.collection():
            pass
    assert fake.get.call_count == 1
    assert manager.open_manual()["state"] == "MANUAL"
    assert fake.get.call_count == 1
    with pytest.raises(AppError, match="ainda mostra"):
        manager.confirm()
    assert fake.get.call_count == 1


def test_user_confirms_access_and_browser_is_reused_then_closed():
    fake = driver("https://www.linkedin.com/feed/", "<title>LinkedIn</title><main>Acesso concluído manualmente</main>")
    factory = Mock(return_value=fake)
    manager = BrowserManager(factory=factory)
    manager.open_manual()
    assert manager.confirm()["state"] == "READY"
    with manager.collection():
        pass
    factory.assert_called_once()
    fake.get.assert_not_called()
    manager.close()
    fake.quit.assert_called_once()
    assert manager.status()["state"] == "CLOSED"


def test_expiry_concurrency_and_no_confirmation_on_unrelated_site():
    fake = driver("https://example.com", "<h1>Unrelated site</h1>")
    manager = BrowserManager(factory=lambda: fake)
    manager.open_manual()
    with pytest.raises(AppError, match="Abra LinkedIn"):
        manager.confirm()
    manager.lock.acquire()
    try:
        with pytest.raises(AppError, match="ocupado"):
            manager.open_manual()
    finally:
        manager.lock.release()
    manager.expires = 0
    manager.expire()
    assert manager.state == "CLOSED"
    fake.quit.assert_called_once()


def test_detail_predicate_waits_past_a_present_but_incomplete_container():
    fake = driver("https://www.linkedin.com/jobs/view/123/", "")
    stale = '<main class="placeholder">Carregando</main>'
    complete = '<main class="placeholder" data-complete="true">Descrição correta</main>'
    source = PropertyMock(side_effect=[stale, complete, complete])
    type(fake).page_source = source
    manager = BrowserManager(factory=lambda: fake)
    try:
        with manager.collection() as browser:
            page = browser.visit(fake.current_url, ".placeholder", ready=lambda page, url: bool(page.select_one("[data-complete]")))
        assert "Descrição correta" in page.get_text()
        assert source.call_count == 3
    finally:
        manager.close()


@pytest.mark.selenium
@pytest.mark.skipif(not os.getenv("SELENIUM_TEST_URL"), reason="Selenium real não configurado")
def test_real_chromium_renders_and_preserves_blocked_page(monkeypatch):
    monkeypatch.setenv("SELENIUM_URL", os.environ["SELENIUM_TEST_URL"])
    manager = BrowserManager()
    try:
        html = "<main id=jobs></main><script>document.getElementById('jobs').innerHTML='<article class=job_seen_beacon>Fixture local</article>';</script>"
        with manager.collection() as browser:
            assert "Fixture local" in browser.visit("data:text/html," + quote(html), ".job_seen_beacon").get_text()
        with pytest.raises(AppError, match="restringiu"):
            with manager.collection() as browser:
                browser.visit("data:text/html," + quote("<title>Access Denied</title><h1>Fixture de bloqueio</h1>"), ".job_seen_beacon")
        assert manager.state == "MANUAL" and manager.driver is not None
        with pytest.raises(AppError, match="intervenção"):
            with manager.collection():
                pass
    finally:
        manager.close()
