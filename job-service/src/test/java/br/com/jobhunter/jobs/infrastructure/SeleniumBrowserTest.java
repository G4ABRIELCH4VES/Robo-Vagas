package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.DependencyException;
import org.jsoup.Jsoup;
import org.junit.jupiter.api.Test;
import org.openqa.selenium.WebDriver;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class SeleniumBrowserTest {
    @Test void detectsChallengesAndLoginButNotOrdinaryPublicListings() {
        assertThat(SeleniumBrowser.blocked(Jsoup.parse("<title>Blocked - Indeed.com</title>","https://br.indeed.com/jobs"))).isTrue();
        assertThat(SeleniumBrowser.blocked(Jsoup.parse("<meta http-equiv='refresh' content='1;url=https://www.linkedin.com'>","https://www.linkedin.com/jobs/search/"))).isTrue();
        assertThat(SeleniumBrowser.blocked(Jsoup.parse("<h1>Sign in</h1>","https://www.linkedin.com/authwall"))).isTrue();
        assertThat(SeleniumBrowser.blocked(Jsoup.parse("<h1>Jobs</h1><div class='base-search-card'>Public job</div>","https://www.linkedin.com/jobs/search/"))).isFalse();
    }
    @Test void closesDriverWhenPageIsBlocked() {
        WebDriver driver=mock(WebDriver.class);
        when(driver.getCurrentUrl()).thenReturn("https://br.indeed.com/jobs");
        when(driver.getPageSource()).thenReturn("<title>Blocked - Indeed.com</title><h1>Access Denied</h1>");
        var browser=new SeleniumBrowser("http://localhost:4444",15);
        assertThatThrownBy(()->{try(var session=browser.session(driver)){ session.visit("https://br.indeed.com/jobs",".job_seen_beacon"); }})
            .isInstanceOf(DependencyException.class).hasMessageContaining("bloqueou");
        verify(driver).quit();
    }
}
