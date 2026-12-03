package br.com.jobhunter.automation;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.*;
import br.com.jobhunter.automation.application.RobotService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.*;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@SpringBootTest(properties="robot.poll-ms=3600000") @AutoConfigureMockMvc @Testcontainers
class AutomationApiTest {
    @Container @ServiceConnection static PostgreSQLContainer<?> database=new PostgreSQLContainer<>("postgres:17-alpine");
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired AutomationStore store;
    @Autowired RobotService robots;
    @MockitoBean CandidateGateway candidates;
    @MockitoBean JobGateway jobs;
    @Test void completeCycleIsIdempotentAndManualSubmissionRequiresReceipt() throws Exception {
        Candidate c=MatchingTest.candidate(List.of("Java","Spring"),List.of("QA"),60);
        Job j=MatchingTest.job("Backend",List.of("Java","Spring"));
        when(candidates.get(c.id())).thenReturn(c);
        when(jobs.list()).thenReturn(List.of(j));
        String path="/api/robots/"+c.id();
        mvc.perform(put(path).contentType("application/json").content("{\"intervalMinutes\":60,\"source\":\"manual\"}")).andExpect(status().isOk());
        mvc.perform(post(path+"/run")).andExpect(status().isOk()).andExpect(jsonPath("$.lastSelected").value(1));
        mvc.perform(post(path+"/run")).andExpect(status().isOk());
        assertThat(store.applications(c.id())).hasSize(1);
        var a=store.applications(c.id()).getFirst();
        assertThat(a.status()).isEqualTo(ApplicationStatus.AWAITING_ACTION);
        assertThat(store.history(a.id())).hasSize(1);
        String app="/api/applications/"+a.id();
        mvc.perform(patch(app+"/status").contentType("application/json").content("{\"status\":\"SENT\"}")).andExpect(status().isBadRequest());
        mvc.perform(patch(app+"/status").contentType("application/json").content("{\"status\":\"SENT\",\"receipt\":\"Protocolo 123\"}"))
            .andExpect(status().isOk()).andExpect(jsonPath("$.sentAt").isNotEmpty());
        mvc.perform(patch(app+"/status").contentType("application/json").content("{\"status\":\"HIRED\"}")).andExpect(status().isOk());
        mvc.perform(patch(app+"/status").contentType("application/json").content("{\"status\":\"SENT\",\"receipt\":\"x\"}")).andExpect(status().isConflict());
        var pdf=mvc.perform(get(app+"/resume.pdf")).andExpect(status().isOk()).andExpect(content().contentType("application/pdf")).andReturn().getResponse().getContentAsByteArray();
        try(var document=org.apache.pdfbox.Loader.loadPDF(pdf)) {
            String text=new org.apache.pdfbox.text.PDFTextStripper().getText(document);
            assertThat(text).contains("João","Experiência verificada","Java");
            assertThat(text).doesNotContain("AWS");
        }
        mvc.perform(post(path+"/stop")).andExpect(jsonPath("$.state").value("STOPPED"));
        mvc.perform(post(path+"/run")).andExpect(status().isConflict());
        verify(jobs,never()).collect(anyString());
    }
    @Test void failedDependencyRollsBackAndRecordsFailureForRetry() {
        Candidate c=MatchingTest.candidate(List.of("Java"),List.of(),60);
        when(candidates.get(c.id())).thenReturn(c);
        robots.get(c.id());
        doThrow(new DependencyException("Fonte temporariamente indisponível",null)).when(jobs).collect("demo");
        assertThatThrownBy(()->robots.run(c.id(),false)).isInstanceOf(DependencyException.class);
        assertThat(store.analyses(c.id())).isEmpty();
        assertThat(store.robot(c.id(),false).orElseThrow().lastError()).contains("indisponível");
    }
    @Test void scheduledCycleRespectsIntervalAndPause() {
        Candidate c=MatchingTest.candidate(List.of("Java"),List.of(),60);
        when(candidates.get(c.id())).thenReturn(c);
        when(jobs.list()).thenReturn(List.of(MatchingTest.job("Backend",List.of("Java"))));
        robots.configure(c.id(),60,"manual");
        robots.change(c.id(),"RUNNING");
        var first=robots.run(c.id(),true);
        assertThat(first.lastRun()).isNotNull();
        var persisted=store.robot(c.id(),false).orElseThrow().lastRun();
        assertThat(robots.run(c.id(),true).lastRun()).isEqualTo(persisted);
        robots.change(c.id(),"PAUSED");
        assertThat(robots.run(c.id(),true).lastRun()).isEqualTo(persisted);
        verify(jobs,times(1)).list();
    }
    @Test void concurrentCyclesCannotCreateDuplicateApplications() throws Exception {
        Candidate c=MatchingTest.candidate(List.of("Java"),List.of(),60);
        when(candidates.get(c.id())).thenReturn(c);
        robots.configure(c.id(),60,"manual");
        var entered=new java.util.concurrent.CountDownLatch(1);
        var release=new java.util.concurrent.CountDownLatch(1);
        when(jobs.list()).thenAnswer(invocation -> {
            entered.countDown();
            if(!release.await(10,java.util.concurrent.TimeUnit.SECONDS)) throw new IllegalStateException("Teste expirou");
            return List.of(MatchingTest.job("Backend",List.of("Java")));
        });
        try(var executor=java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
            var first=executor.submit(()->robots.run(c.id(),false));
            try {
                assertThat(entered.await(10,java.util.concurrent.TimeUnit.SECONDS)).isTrue();
                assertThatThrownBy(()->robots.run(c.id(),false)).isInstanceOf(ConflictException.class);
            } finally { release.countDown(); }
            first.get(10,java.util.concurrent.TimeUnit.SECONDS);
        }
        assertThat(store.applications(c.id())).hasSize(1);
    }
}

