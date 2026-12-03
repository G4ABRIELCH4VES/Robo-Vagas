package br.com.jobhunter.profile;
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
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CandidateApiTest {
    @Container @ServiceConnection static PostgreSQLContainer<?> database=new PostgreSQLContainer<>("postgres:17-alpine");
    @Autowired MockMvc mvc;
    @Test void persistsValidatesAndRejectsDuplicateEmail() throws Exception {
        String input="""
            {"name":"Ana Silva","email":"ana@example.com","phone":"11900000000","city":"São Paulo",
             "profile":{"education":"Sistemas","skills":["Java"],"qualities":[],"experiences":[],"projects":[],"certifications":[]},
             "preferences":{"interestAreas":["Backend"],"excludedAreas":["QA"],"locations":[],"workModes":["REMOTE"],"seniorities":[],"minimumScore":60,"automaticApplications":false}}
            """;
        var response=mvc.perform(post("/api/candidates").contentType("application/json").content(input))
            .andExpect(status().isCreated()).andExpect(jsonPath("$.name").value("Ana Silva")).andReturn();
        String location=response.getResponse().getHeader("Location");
        mvc.perform(get(location)).andExpect(status().isOk()).andExpect(jsonPath("$.profile.skills[0]").value("Java"));
        mvc.perform(post("/api/candidates").contentType("application/json").content(input)).andExpect(status().isConflict());
        mvc.perform(put(location).contentType("application/json").content(input.replace("Ana Silva","Ana Souza")))
            .andExpect(status().isOk()).andExpect(jsonPath("$.name").value("Ana Souza"));
        mvc.perform(post("/api/candidates").contentType("application/json").content(input.replace("ana@example.com","invalid"))).andExpect(status().isBadRequest());
        mvc.perform(post("/api/candidates").contentType("application/json").content(input.replace("\"minimumScore\":60","\"minimumScore\":101"))).andExpect(status().isBadRequest());
        mvc.perform(get("/api/candidates/"+java.util.UUID.randomUUID())).andExpect(status().isNotFound());
    }
}

