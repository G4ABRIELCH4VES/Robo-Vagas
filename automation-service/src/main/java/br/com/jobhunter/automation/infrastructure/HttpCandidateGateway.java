package br.com.jobhunter.automation.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.CandidateGateway;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.*;
import java.util.UUID;
@Component
public class HttpCandidateGateway implements CandidateGateway {
    private final RestClient client;
    public HttpCandidateGateway(RestClient.Builder builder,@Value("${clients.profiles}") String url) {
        client=ServiceClients.create(builder,url);
    }
    public Candidate get(UUID id) {
        try {
            var c=client.get().uri("/api/candidates/{id}",id).retrieve().body(Candidate.class);
            if(c==null) throw new DependencyException("Serviço de perfis retornou resposta vazia.",null);
            return c;
        } catch(HttpClientErrorException.NotFound e) { throw new NotFoundException("Candidato não encontrado."); }
        catch(RestClientException e) { throw new DependencyException("Serviço de perfis indisponível.",e); }
    }
}
