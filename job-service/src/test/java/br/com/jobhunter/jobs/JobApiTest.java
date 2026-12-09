package br.com.jobhunter.jobs;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import br.com.jobhunter.jobs.infrastructure.SeleniumBrowser;
import org.jsoup.Jsoup;
import br.com.jobhunter.contracts.*;
import java.util.List;
import static org.mockito.Mockito.*;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@SpringBootTest @AutoConfigureMockMvc @Testcontainers
class JobApiTest {
    @Container @ServiceConnection static PostgreSQLContainer<?> database=new PostgreSQLContainer<>("postgres:17-alpine");
    @Autowired MockMvc mvc;
    @MockitoBean SeleniumBrowser browser;
    private static final String SEARCH="""
        {"keywords":"Backend Java","location":"Brasil","workModes":[],"seniorities":[]}
        """;
    @Test void deduplicatesAcrossCollectionCycles() throws Exception {
        var session=mock(SeleniumBrowser.Session.class);
        when(browser.open()).thenReturn(session);
        try(var listing=JobApiTest.class.getResourceAsStream("/fixtures/linkedin-search.html");
            var detail=JobApiTest.class.getResourceAsStream("/fixtures/linkedin-detail.html")) {
            when(session.visit(contains("/jobs/search/"),anyString())).thenReturn(Jsoup.parse(new String(listing.readAllBytes(),java.nio.charset.StandardCharsets.UTF_8),"https://www.linkedin.com/jobs/search/"));
            when(session.visit(contains("/jobs/view/"),anyString())).thenReturn(Jsoup.parse(new String(detail.readAllBytes(),java.nio.charset.StandardCharsets.UTF_8),"https://www.linkedin.com/jobs/view/1234567890/"));
        }
        mvc.perform(post("/api/jobs/collect?source=linkedin").contentType("application/json").content(SEARCH)).andExpect(status().isOk()).andExpect(jsonPath("$.inserted").value(1)).andExpect(jsonPath("$.jobs[0].source").value("linkedin"));
        mvc.perform(post("/api/jobs/collect?source=linkedin").contentType("application/json").content(SEARCH)).andExpect(status().isOk()).andExpect(jsonPath("$.inserted").value(0)).andExpect(jsonPath("$.duplicates").value(1));
        mvc.perform(get("/api/jobs?source=linkedin")).andExpect(jsonPath("$",org.hamcrest.Matchers.hasSize(1)));
        mvc.perform(post("/api/jobs/collect?source=unknown")).andExpect(status().isBadRequest());
        mvc.perform(post("/api/jobs/collect?source=demo")).andExpect(status().isBadRequest());
        mvc.perform(post("/api/jobs/collect?source=linkedin")).andExpect(status().isBadRequest());
        mvc.perform(post("/api/jobs/collect?source=linkedin").contentType("application/json").content(SEARCH.replace("Backend Java",""))).andExpect(status().isBadRequest());
    }
    @Test void deduplicatesTrackingUrlsAndRejectsNonHttpUrls() throws Exception {
        String input="""
            {"externalId":"manual-1","title":"Java em São Paulo","company":"Empresa teste","description":"Java e Spring",
             "requirements":["Java"],"location":"São Paulo","workMode":"REMOTE","seniority":"PLENO",
             "url":"https://example.com/teste?utm_source=email&id=42","area":"Backend"}
            """;
        String first=mvc.perform(post("/api/jobs").contentType("application/json").content(input)).andExpect(status().isCreated())
            .andReturn().getResponse().getContentAsString();
        var mapper=new com.fasterxml.jackson.databind.ObjectMapper();
        String id=mapper.readTree(first).get("id").asText();
        mvc.perform(post("/api/jobs").contentType("application/json")
            .content(input.replace("manual-1","manual-2").replace("utm_source=email&id=42","id=42")))
            .andExpect(status().isCreated()).andExpect(jsonPath("$.id").value(id));
        mvc.perform(post("/api/jobs").contentType("application/json")
            .content(input.replace("https://example.com/teste?utm_source=email&id=42","javascript:alert(1)")))
            .andExpect(status().isBadRequest());
    }
}

