package br.com.jobhunter.jobs.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.jobs.domain.JobProvider;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import org.jsoup.Jsoup;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.*;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.*;
@Component
public class ArbeitnowJobProvider implements JobProvider {
    private final RestClient client;
    public ArbeitnowJobProvider(RestClient.Builder builder) {
        var factory = new JdkClientHttpRequestFactory(HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build());
        factory.setReadTimeout(Duration.ofSeconds(20));
        client = builder.requestFactory(factory).baseUrl("https://www.arbeitnow.com").build();
    }
    public String name() { return "arbeitnow"; }
    public List<Job> collect(JobSearch search) {
        try {
            Feed feed = client.get().uri("/api/job-board-api").retrieve().body(Feed.class);
            if (feed == null || feed.data() == null) throw new IllegalStateException("Resposta vazia");
            return feed.data().stream().limit(100).map(i -> Job.from(name(), new JobInput(
                i.slug(), i.title(), i.company_name(), Jsoup.parse(i.description()).text(), List.of(),
                i.location()==null || i.location().isBlank() ? "Não informada" : i.location(),
                i.remote() ? "REMOTE" : "ONSITE", "UNSPECIFIED", i.url(),
                i.tags() == null || i.tags().isEmpty() ? "Outros" : String.join(", ", i.tags())))).toList();
        } catch (RestClientException | IllegalStateException e) {
            throw new DependencyException("Não foi possível consultar a API Arbeitnow. Tente novamente mais tarde.", e);
        }
    }
    @JsonIgnoreProperties(ignoreUnknown=true) public record Feed(List<Item> data) {}
    @JsonIgnoreProperties(ignoreUnknown=true) public record Item(String slug, String title, String company_name,
        String description, String location, String url, boolean remote, List<String> tags) {}
}

