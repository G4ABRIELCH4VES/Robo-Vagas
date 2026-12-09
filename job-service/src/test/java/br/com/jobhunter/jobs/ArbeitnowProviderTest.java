package br.com.jobhunter.jobs;
import br.com.jobhunter.jobs.infrastructure.ArbeitnowJobProvider;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import java.util.List;
import static org.mockito.Mockito.*;
import static org.assertj.core.api.Assertions.*;
class ArbeitnowProviderTest {
    @Test void missingLocationIsExplicitAndTagsAreNotClaimedAsRequirements() {
        var builder=mock(RestClient.Builder.class);
        var client=mock(RestClient.class,RETURNS_DEEP_STUBS);
        when(builder.requestFactory(any())).thenReturn(builder);
        when(builder.baseUrl(anyString())).thenReturn(builder);
        when(builder.build()).thenReturn(client);
        var item=new ArbeitnowJobProvider.Item("1","Backend Java","Empresa","<p>Java &amp; Spring</p>","",
            "https://www.arbeitnow.com/jobs/1",true,List.of("Technology"));
        when(client.get().uri("/api/job-board-api").retrieve().body(ArbeitnowJobProvider.Feed.class))
            .thenReturn(new ArbeitnowJobProvider.Feed(List.of(item)));
        var job=new ArbeitnowJobProvider(builder).collect(null).getFirst();
        assertThat(job.location()).isEqualTo("Não informada");
        assertThat(job.description()).isEqualTo("Java & Spring");
        assertThat(job.requirements()).isEmpty();
        assertThat(job.automaticSubmissionAllowed()).isFalse();
    }
}
