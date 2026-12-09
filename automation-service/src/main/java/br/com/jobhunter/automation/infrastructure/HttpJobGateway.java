package br.com.jobhunter.automation.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.JobGateway;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Component;
import org.springframework.web.client.*;
import java.util.List;
@Component
public class HttpJobGateway implements JobGateway {
    private final RestClient client;
    public HttpJobGateway(RestClient.Builder builder,@Value("${clients.jobs}") String url) { client=ServiceClients.create(builder,url,java.time.Duration.ofSeconds(180)); }
    public List<Job> collect(String source, JobSearch search) {
        try {
            var result=client.post().uri(b->b.path("/api/jobs/collect").queryParam("source",source).build()).body(search).retrieve().body(JobCollection.class);
            if(result==null || result.jobs()==null) throw new DependencyException("A coleta retornou uma resposta vazia ou incompatível. Atualize os serviços de vagas e automação juntos.",null);
            return result.jobs();
        } catch(RestClientResponseException e) {
            String detail=null;
            try { var problem=e.getResponseBodyAs(org.springframework.http.ProblemDetail.class); if(problem!=null) detail=problem.getDetail(); }
            catch(RuntimeException ignored) { }
            throw new DependencyException(detail==null?"Falha na coleta. Verifique o Selenium e a plataforma.":detail,e);
        } catch(RestClientException e) { throw new DependencyException("Falha na coleta de vagas. Verifique o serviço de vagas e o Selenium.",e); }
    }
    public List<Job> list(String source) {
        try {
            var result=client.get().uri(b->b.path("/api/jobs").queryParam("source",source).build()).retrieve().body(new ParameterizedTypeReference<List<Job>>() {});
            if(result==null) throw new DependencyException("Serviço de vagas retornou resposta vazia.",null);
            return result;
        } catch(RestClientException e) { throw new DependencyException("Serviço de vagas indisponível.",e); }
    }
}
