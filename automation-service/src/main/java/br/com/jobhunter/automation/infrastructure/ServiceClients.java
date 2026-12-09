package br.com.jobhunter.automation.infrastructure;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import java.net.http.HttpClient;
import java.time.Duration;
final class ServiceClients {
    private ServiceClients() {}
    static RestClient create(RestClient.Builder builder,String url) {
        return create(builder,url,Duration.ofSeconds(30));
    }
    static RestClient create(RestClient.Builder builder,String url,Duration timeout) {
        var factory=new JdkClientHttpRequestFactory(HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build());
        factory.setReadTimeout(timeout);
        return builder.clone().requestFactory(factory).baseUrl(url).build();
    }
}
