package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.DependencyException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import static org.assertj.core.api.Assertions.*;

@EnabledIfEnvironmentVariable(named="SELENIUM_TEST_URL",matches=".+")
class SeleniumBrowserSmokeTest {
    @Test void actualRemoteChromiumRendersJavaScriptDetectsBlockingAndReleasesSessions() {
        var browser=new SeleniumBrowser(System.getenv("SELENIUM_TEST_URL"),15);
        String html="<title>Fixture local Selenium</title><main id='jobs'></main><script>document.getElementById('jobs').innerHTML='<article class=job_seen_beacon>Vaga de teste local</article>';</script>";
        try(var session=browser.open()) {
            assertThatThrownBy(browser::open).isInstanceOf(DependencyException.class).hasMessageContaining("ocupado");
            assertThat(session.visit(data(html),".job_seen_beacon").select(".job_seen_beacon").text()).isEqualTo("Vaga de teste local");
        }
        try(var session=browser.open()) {
            assertThatThrownBy(()->session.visit(data("<title>Access Denied</title><h1>Blocked fixture</h1>"),".job_seen_beacon"))
                .isInstanceOf(DependencyException.class).hasMessageContaining("bloqueou");
        }
        try(var session=browser.open()) {
            assertThat(session.visit(data("<div class='jobs-search-no-results-banner'>No matching jobs</div>"),".base-search-card").text()).contains("No matching jobs");
        }
    }
    private static String data(String html) { return "data:text/html;charset=utf-8,"+URLEncoder.encode(html,StandardCharsets.UTF_8).replace("+","%20"); }
}
