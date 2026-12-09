package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.*;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.junit.jupiter.api.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class SeleniumProvidersTest {
    SeleniumBrowser browser=mock(SeleniumBrowser.class);
    SeleniumBrowser.Session session=mock(SeleniumBrowser.Session.class);
    JobSearch search=new JobSearch("\"Backend\" AND \"Java\"","São Paulo",List.of("REMOTE"),List.of());
    @BeforeEach void configure() { when(browser.open()).thenReturn(session); }
    static Document fixture(String name,String url) throws Exception {
        try(var file=SeleniumProvidersTest.class.getResourceAsStream("/fixtures/"+name+".html")) {
            return Jsoup.parse(new String(Objects.requireNonNull(file).readAllBytes(),StandardCharsets.UTF_8),url);
        }
    }
    void linkedinPages() throws Exception {
        when(session.visit(contains("/jobs/search/"),anyString())).thenReturn(fixture("linkedin-search","https://www.linkedin.com/jobs/search/"));
        when(session.visit(contains("/jobs/view/"),anyString())).thenReturn(fixture("linkedin-detail","https://www.linkedin.com/jobs/view/1234567890/"));
    }
    @Test void linkedinUsesCriteriaReadsFullDescriptionAndCanonicalIdentity() throws Exception {
        linkedinPages();
        var provider=new LinkedInJobProvider(browser,10,2,90);
        Job job=provider.collect(search).getFirst();
        assertThat(job.source()).isEqualTo("linkedin");
        assertThat(job.externalId()).isEqualTo("1234567890");
        assertThat(job.url()).isEqualTo("https://www.linkedin.com/jobs/view/1234567890/");
        assertThat(job.description()).contains("Java e Spring","PostgreSQL");
        assertThat(job.seniority()).isEqualTo("SENIOR");
        assertThat(job.workMode()).isEqualTo("REMOTE");
        assertThat(job.requirements()).isEmpty();
        assertThat(job.automaticSubmissionAllowed()).isFalse();
        verify(session).visit(contains("keywords=%22Backend%22+AND+%22Java%22&location=S%C3%A3o+Paulo&start=0&f_WT=2"),anyString());
        verify(session,times(1)).visit(contains("/jobs/view/"),anyString());
        verify(session).close();
    }
    @Test void indeedReadsStructuredCardAndFullDescription() throws Exception {
        when(session.visit(contains("/jobs?"),anyString())).thenReturn(fixture("indeed-search","https://br.indeed.com/jobs"));
        when(session.visit(contains("/viewjob?"),anyString())).thenReturn(fixture("indeed-detail","https://br.indeed.com/viewjob?jk=abc123def456"));
        Job job=new IndeedJobProvider(browser,10,2,90).collect(search).getFirst();
        assertThat(job.externalId()).isEqualTo("abc123def456");
        assertThat(job.title()).isEqualTo("Analista de dados pleno");
        assertThat(job.description()).contains("SQL e Python");
        assertThat(job.workMode()).isEqualTo("HYBRID");
        assertThat(job.seniority()).isEqualTo("PLENO");
        assertThat(job.url()).isEqualTo("https://br.indeed.com/viewjob?jk=abc123def456");
        verify(session).close();
    }
    @Test void resultLimitStopsBeforeOpeningMorePages() throws Exception {
        linkedinPages();
        assertThat(new LinkedInJobProvider(browser,1,2,90).collect(search)).hasSize(1);
        verify(session,times(1)).visit(contains("/jobs/search/"),anyString());
    }
    @Test void genuineEmptySearchIsNotACollectionFailure() {
        when(session.visit(anyString(),anyString())).thenReturn(Jsoup.parse("<div class='jobs-search-no-results-banner'>No matching jobs</div>"));
        assertThat(new LinkedInJobProvider(browser,10,2,90).collect(search)).isEmpty();
        verify(session).close();
    }
    @Test void changedLayoutFailsInsteadOfReturningFakeOrEmptyJobs() {
        when(session.visit(anyString(),anyString())).thenReturn(Jsoup.parse("<main>Unknown layout</main>"));
        assertThatThrownBy(()->new LinkedInJobProvider(browser,10,2,90).collect(search)).isInstanceOf(DependencyException.class).hasMessageContaining("listagem");
        verify(session).close();
    }
    @Test void blockedSearchPropagatesFailureAndClosesSession() {
        when(session.visit(anyString(),anyString())).thenThrow(new DependencyException("Verificação humana obrigatória",null));
        assertThatThrownBy(()->new IndeedJobProvider(browser,10,2,90).collect(search)).isInstanceOf(DependencyException.class).hasMessageContaining("Verificação humana");
        verify(session).close();
    }
    @Test void linksOutsideThePlatformAreNeverOpened() throws Exception {
        Document listing=fixture("linkedin-search","https://www.linkedin.com/jobs/search/");
        listing.select("a").attr("href","https://www.linkedin.com.attacker.example/jobs/view/1234567890/");
        when(session.visit(anyString(),anyString())).thenReturn(listing);
        assertThatThrownBy(()->new LinkedInJobProvider(browser,10,2,90).collect(search)).isInstanceOf(DependencyException.class);
        verify(session,times(1)).visit(anyString(),anyString());
    }
    @Test void missingMetadataStaysUnknownInsteadOfClaimingOnsiteOrSeniority() throws Exception {
        Document listing=fixture("linkedin-search","https://www.linkedin.com/jobs/search/");
        listing.selectFirst("h3").text("Backend Java");
        when(session.visit(contains("/jobs/search/"),anyString())).thenReturn(listing);
        when(session.visit(contains("/jobs/view/"),anyString())).thenReturn(Jsoup.parse("<div class='show-more-less-html__markup'>Java</div>"));
        var job=new LinkedInJobProvider(browser,10,1,90).collect(search).getFirst();
        assertThat(job.workMode()).isEqualTo("REMOTE"); // Explicit card location remains available.
        assertThat(job.seniority()).isEqualTo("UNSPECIFIED");
        assertThat(SeleniumJobProvider.mode("São Paulo")).isEqualTo("UNSPECIFIED");
    }
}
