package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.DependencyException;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.openqa.selenium.*;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.remote.*;
import org.openqa.selenium.remote.http.ClientConfig;
import org.openqa.selenium.remote.http.HttpClient;
import org.openqa.selenium.support.ui.WebDriverWait;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import java.net.URI;
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.Semaphore;

/** Owns a fresh browser session per collection and always releases its resources. */
@Component
public class SeleniumBrowser {
    public interface Session extends AutoCloseable {
        Document visit(String url, String readySelector);
        @Override void close();
    }
    private final String endpoint;
    private final Duration timeout;
    private final Semaphore available = new Semaphore(1);

    public SeleniumBrowser(@Value("${scraping.selenium-url}") String endpoint,
                           @Value("${scraping.page-timeout-seconds}") int timeout) {
        this.endpoint = endpoint;
        this.timeout = Duration.ofSeconds(timeout);
    }

    public Session open() {
        if (!available.tryAcquire()) throw new DependencyException("O navegador está ocupado com outra coleta. Tente novamente ao concluir a busca atual.", null);
        try {
            var options = new ChromeOptions();
            options.addArguments("--headless=new", "--window-size=1440,1000", "--lang=pt-BR");
            options.setPageLoadStrategy(PageLoadStrategy.EAGER);
            var url = URI.create(endpoint).toURL();
            var config = ClientConfig.defaultConfig().baseUrl(url).connectionTimeout(Duration.ofSeconds(5))
                .readTimeout(timeout.plusSeconds(15));
            var client = HttpClient.Factory.createDefault().createClient(config);
            WebDriver driver;
            try { driver = new RemoteWebDriver(new HttpCommandExecutor(client, url), options); }
            catch (RuntimeException e) { client.close(); throw e; }
            try { driver.manage().timeouts().pageLoadTimeout(timeout).scriptTimeout(timeout).implicitlyWait(Duration.ZERO); }
            catch (RuntimeException e) { driver.quit(); throw e; }
            return session(driver);
        } catch (Exception e) {
            available.release();
            throw new DependencyException("Não foi possível iniciar o Selenium. Verifique o container selenium e tente novamente.", e);
        }
    }

    Session session(WebDriver driver) {
        return new Session() {
            private boolean closed;
            public Document visit(String url, String readySelector) {
                try {
                    try { driver.get(url); }
                    catch (TimeoutException e) { ((JavascriptExecutor) driver).executeScript("window.stop()"); }
                    try {
                        new WebDriverWait(driver, Duration.ofSeconds(8)).until(d -> {
                            Document page = Jsoup.parse(d.getPageSource(), d.getCurrentUrl());
                            return !page.select(readySelector).isEmpty() || blocked(page) || noResults(page);
                        });
                    } catch (TimeoutException ignored) { /* Inspect the actual page before reporting a layout failure. */ }
                    Document page = Jsoup.parse(driver.getPageSource(), driver.getCurrentUrl());
                    if (blocked(page)) throw new DependencyException("A plataforma bloqueou a consulta ou exige login/verificação humana. A coleta foi interrompida; nenhuma vaga de exemplo foi usada.", null);
                    if (page.select(readySelector).isEmpty() && !noResults(page))
                        throw new DependencyException("A página não apresentou as vagas no formato esperado. A plataforma pode estar indisponível ou ter alterado o layout.", null);
                    return page;
                } catch (WebDriverException e) {
                    throw new DependencyException("O Selenium não conseguiu carregar a página de vagas dentro do tempo disponível.", e);
                }
            }
            public void close() {
                if (closed) return;
                closed = true;
                try { driver.quit(); }
                catch (WebDriverException ignored) { /* The Grid also expires abandoned sessions. */ }
                finally { available.release(); }
            }
        };
    }

    static boolean blocked(Document page) {
        String path = java.util.Objects.toString(URI.create(page.location()).getPath(), "").toLowerCase(Locale.ROOT);
        String title = page.title().toLowerCase(Locale.ROOT);
        return path.matches(".*(/checkpoint|/authwall|/login|/signin|/account/login|/challenge|/captcha).*")
            || title.contains("just a moment") || title.contains("access denied") || title.contains("security verification")
            || title.contains("verify you are human") || title.contains("attention required") || title.contains("blocked -")
            || (page.body()!=null && page.body().text().isBlank() && !page.select("meta[http-equiv=refresh]").isEmpty())
            || !page.select("#challenge-running, #cf-challenge-running, form[action*='/challenge'], iframe[src*='captcha']").isEmpty();
    }
    static boolean noResults(Document page) {
        String text = page.text().toLowerCase(Locale.ROOT);
        return !page.select(".jobs-search-no-results-banner, .jobs-search__no-results, .jobsearch-NoResult-messageContainer, [data-testid=no-results]").isEmpty()
            || text.contains("no matching jobs") || text.contains("no jobs found") || text.contains("did not match any jobs")
            || text.contains("nenhuma vaga encontrada") || text.contains("não encontramos vagas") || text.contains("não encontrámos vagas");
    }
}
