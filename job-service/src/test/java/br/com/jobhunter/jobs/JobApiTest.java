package br.com.jobhunter.jobs;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@SpringBootTest @AutoConfigureMockMvc @Testcontainers
class JobApiTest {
    @Container @ServiceConnection static PostgreSQLContainer<?> database=new PostgreSQLContainer<>("postgres:17-alpine");
    @Autowired MockMvc mvc;
    @Test void deduplicatesAcrossCollectionCycles() throws Exception {
        mvc.perform(post("/api/jobs/collect?source=demo")).andExpect(status().isOk()).andExpect(jsonPath("$.inserted").value(4));
        mvc.perform(post("/api/jobs/collect?source=demo")).andExpect(status().isOk()).andExpect(jsonPath("$.inserted").value(0)).andExpect(jsonPath("$.duplicates").value(4));
        mvc.perform(get("/api/jobs")).andExpect(jsonPath("$[?(@.source == 'demo')]",org.hamcrest.Matchers.hasSize(4)));
        mvc.perform(post("/api/jobs/collect?source=unknown")).andExpect(status().isBadRequest());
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

