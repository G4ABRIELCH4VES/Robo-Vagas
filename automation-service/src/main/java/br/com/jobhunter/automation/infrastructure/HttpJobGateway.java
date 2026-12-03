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
    public HttpJobGateway(RestClient.Builder builder,@Value("${clients.jobs}") String url) { client=ServiceClients.create(builder,url); }
    public void collect(String source) {
        try { client.post().uri(b->b.path("/api/jobs/collect").queryParam("source",source).build()).retrieve().toBodilessEntity(); }
        catch(RestClientException e) { throw new DependencyException("Falha na coleta de vagas. Verifique o serviço de vagas e a fonte selecionada.",e); }
    }
    public List<Job> list() {
        try {
            var result=client.get().uri("/api/jobs").retrieve().body(new ParameterizedTypeReference<List<Job>>() {});
            if(result==null) throw new DependencyException("Serviço de vagas retornou resposta vazia.",null);
            return result;
        } catch(RestClientException e) { throw new DependencyException("Serviço de vagas indisponível.",e); }
    }
}
