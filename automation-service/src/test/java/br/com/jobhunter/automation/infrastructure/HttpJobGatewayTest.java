package br.com.jobhunter.automation.infrastructure;

import br.com.jobhunter.contracts.*;
import com.sun.net.httpserver.HttpServer;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.*;
import org.springframework.web.client.RestClient;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import static org.assertj.core.api.Assertions.*;

class HttpJobGatewayTest {
    HttpServer server;
    HttpJobGateway gateway;
    JobSearch search=new JobSearch("\"Enfermeiro\"","Curitiba",List.of(),List.of());
    @BeforeEach void start() throws Exception {
        server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        gateway=new HttpJobGateway(RestClient.builder(),"http://127.0.0.1:"+server.getAddress().getPort());
        server.start();
    }
    @AfterEach void stop() { server.stop(0); }
    void response(String path,int status,String json,AtomicReference<String> request) {
        server.createContext(path, exchange->{
            if(request!=null) request.set(exchange.getRequestMethod()+" "+exchange.getRequestURI()+" "+new String(exchange.getRequestBody().readAllBytes(),StandardCharsets.UTF_8));
            byte[] bytes=json.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type",status==200?"application/json":"application/problem+json");
            exchange.sendResponseHeaders(status,bytes.length);
            try(var output=exchange.getResponseBody()) { output.write(bytes); }
        });
    }
    @Test void collectionPostsSearchCriteriaAndReturnsPersistedJobs() throws Exception {
        Job job=Job.from("linkedin",new JobInput("123","Enfermeiro","Empresa teste","Cuidados de enfermagem",List.of(),"Curitiba","UNSPECIFIED","UNSPECIFIED","https://www.linkedin.com/jobs/view/123/","Saúde"));
        var mapper=new ObjectMapper().findAndRegisterModules();
        var request=new AtomicReference<String>();
        response("/api/jobs/collect",200,mapper.writeValueAsString(new JobCollection("linkedin",1,1,0,List.of(job))),request);
        assertThat(gateway.collect("linkedin",search)).containsExactly(job);
        assertThat(request.get()).contains("POST /api/jobs/collect?source=linkedin","Enfermeiro","Curitiba");
    }
    @Test void preservesThePlatformFailureInsteadOfReplacingItWithAGenericMessage() {
        response("/api/jobs/collect",503,"{\"status\":503,\"detail\":\"indeed: Access Denied; verificação necessária.\"}",null);
        assertThatThrownBy(()->gateway.collect("indeed",search)).isInstanceOf(DependencyException.class)
            .hasMessageContaining("indeed: Access Denied");
    }
    @Test void legacyCollectionResponseFailsExplicitlyInsteadOfDereferencingNull() {
        response("/api/jobs/collect",200,"{\"source\":\"linkedin\",\"collected\":1,\"inserted\":1,\"duplicates\":0}",null);
        assertThatThrownBy(()->gateway.collect("linkedin",search)).isInstanceOf(DependencyException.class).hasMessageContaining("incompatível");
    }
    @Test void manualListingFiltersAtTheJobServiceBeforeItsResultLimit() {
        var request=new AtomicReference<String>();
        response("/api/jobs",200,"[]",request);
        assertThat(gateway.list("manual")).isEmpty();
        assertThat(request.get()).startsWith("GET /api/jobs?source=manual");
    }
}
