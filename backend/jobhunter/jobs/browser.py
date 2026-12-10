import os
import re
import threading
import time
from contextlib import contextmanager
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.remote.client_config import ClientConfig
from selenium.webdriver.support.ui import WebDriverWait

from jobhunter.web import AppError, dependency


def blocked(html: str | BeautifulSoup, url: str) -> bool:
    page = html if isinstance(html, BeautifulSoup) else BeautifulSoup(html, "html.parser")
    title = page.title.get_text(" ", strip=True).lower() if page.title else ""
    path = urlsplit(url).path.lower()
    return bool(re.search(r"/(checkpoint|authwall|login|signin|challenge|captcha)(/|$)", path)
                or any(term in title for term in ["access denied", "blocked -", "just a moment", "security verification", "verify you are human", "attention required"])
                or (page.select_one("meta[http-equiv=refresh]") and not page.get_text(strip=True)))


def no_results(page: BeautifulSoup) -> bool:
    return bool(page.select_one(".jobs-search-no-results-banner, .jobs-search__no-results, .jobsearch-NoResult-messageContainer, [data-testid=no-results]"))


class BrowserManager:
    """One local browser. Gates pause automation until the user explicitly resumes it."""
    def __init__(self, factory=None, ttl=None):
        self.endpoint = os.getenv("SELENIUM_URL", "http://localhost:4444")
        self.viewer = os.getenv("SELENIUM_VIEW_URL", "http://localhost:7900/vnc.html?autoconnect=true&resize=scale")
        self.timeout = int(os.getenv("SCRAPING_PAGE_TIMEOUT", "15"))
        self.ttl = ttl or int(os.getenv("BROWSER_SESSION_SECONDS", "1800"))
        self.factory = factory or self._create_driver
        self.driver = None
        self.state = "CLOSED"
        self.site = None
        self.expires = 0.0
        self.lock = threading.Lock()

    def _create_driver(self):
        options = webdriver.ChromeOptions()
        # A visible window is required for the user's manual login/verification.
        # No stealth flags, identity changes or automated challenge solving.
        options.add_argument("--window-size=1440,1000")
        options.add_argument("--lang=pt-BR")
        options.page_load_strategy = "eager"
        config = ClientConfig(remote_server_addr=self.endpoint, timeout=self.timeout + 15)
        driver = webdriver.Remote(command_executor=self.endpoint, options=options, client_config=config)
        try:
            driver.set_page_load_timeout(self.timeout)
            driver.set_script_timeout(self.timeout)
            driver.implicitly_wait(0)
            return driver
        except Exception:
            driver.quit()
            raise

    def status(self):
        return {"state": self.state, "site": self.site, "busy": self.lock.locked(), "viewerUrl": self.viewer,
                "remainingSeconds": max(0, int(self.expires - time.monotonic())) if self.driver else 0}

    def _ensure(self):
        if self.driver and time.monotonic() >= self.expires:
            self._close()
        if not self.driver:
            try:
                self.driver = self.factory()
            except WebDriverException as error:
                raise dependency("Não foi possível iniciar o Selenium. Verifique o container selenium.") from error
            self.state = "READY"
        self.expires = time.monotonic() + self.ttl

    @contextmanager
    def _exclusive(self):
        if not self.lock.acquire(blocking=False):
            raise AppError(409, "O navegador está ocupado com outra operação. Aguarde a conclusão.")
        try:
            yield
        except WebDriverException as error:
            self._close()
            raise dependency("A sessão do navegador foi encerrada ou não respondeu. Abra o navegador novamente.") from error
        finally:
            self.lock.release()

    @contextmanager
    def collection(self):
        with self._exclusive():
            if self.driver and time.monotonic() >= self.expires:
                self._close()
            if self.state == "MANUAL":
                raise dependency("Acesso aguardando sua intervenção. Abra o navegador, conclua o login/verificação e clique em ‘Concluí o acesso’.")
            self._ensure()
            yield self

    def open_manual(self):
        with self._exclusive():
            self._ensure()
            self.state = "MANUAL"
            # Keep the exact page shown by the platform. Do not navigate around a gate.
            return {**self.status(), "busy": False}

    def confirm(self):
        with self._exclusive():
            if not self.driver or time.monotonic() >= self.expires:
                self._close()
                raise AppError(409, "A sessão expirou. Abra o navegador novamente.")
            handles = self.driver.window_handles
            if handles:
                self.driver.switch_to.window(handles[-1])
            url = self.driver.current_url
            host = urlsplit(url).hostname or ""
            if not any(host == domain or host.endswith("." + domain) for domain in ["linkedin.com", "indeed.com"]):
                raise AppError(409, "Abra LinkedIn ou Indeed no navegador e conclua o acesso antes de continuar.")
            if blocked(self.driver.page_source, url):
                raise AppError(409, "A plataforma ainda mostra bloqueio, login ou verificação. Conclua o acesso manualmente; se persistir, a coleta permanece indisponível.")
            self.state, self.site = "READY", host
            self.expires = time.monotonic() + self.ttl
            return {**self.status(), "busy": False}

    def visit(self, url: str, selector: str, ready=None):
        self.site = urlsplit(url).hostname
        try:
            self.driver.get(url)
        except TimeoutException:
            self.driver.execute_script("window.stop()")

        def matches(page, current):
            return bool(ready(page, current)) if ready else bool(page.select_one(selector))

        def inspect(_):
            page = BeautifulSoup(self.driver.page_source, "html.parser")
            current = self.driver.current_url
            return blocked(page, current) or matches(page, current) or no_results(page)
        try:
            WebDriverWait(self.driver, self.timeout).until(inspect)
        except TimeoutException:
            pass
        html, current = self.driver.page_source, self.driver.current_url
        page = BeautifulSoup(html, "html.parser")
        gate = blocked(page, current)
        if not matches(page, current):
            gate = gate or any(element.is_displayed() for element in self.driver.find_elements(
                "css selector", "#challenge-running, #cf-challenge-running, iframe[src*='captcha']"))
        if gate:
            self.state = "MANUAL"
            self.expires = time.monotonic() + self.ttl
            raise dependency(f"{self.site}: a plataforma restringiu o acesso. Abra o navegador para concluir o login/verificação manualmente e só então retome a busca.")
        if not matches(page, current) and not no_results(page):
            raise dependency(f"{self.site}: a página não apresentou vagas no formato esperado; o layout pode ter mudado.")
        return page

    def _close(self):
        driver, self.driver = self.driver, None
        self.state, self.site, self.expires = "CLOSED", None, 0
        if driver:
            try:
                driver.quit()
            except WebDriverException:
                pass

    def close(self):
        with self._exclusive():
            self._close()
        return self.status()

    def expire(self):
        if self.lock.acquire(blocking=False):
            try:
                if self.driver and time.monotonic() >= self.expires:
                    self._close()
            finally:
                self.lock.release()
