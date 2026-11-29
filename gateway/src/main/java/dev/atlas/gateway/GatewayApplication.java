package dev.atlas.gateway;

import java.time.Duration;
import java.util.List;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@SpringBootApplication
@ConfigurationPropertiesScan
public class GatewayApplication {

    @ConfigurationProperties("gateway")
    public record GatewayProperties(List<String> apiKeys, String ragBaseUrl, String ingestTopic,
                                    int rateLimitPerMinute, Duration upstreamTimeout) {}

    @Bean
    RestClient ragRestClient(GatewayProperties p) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(p.upstreamTimeout());
        factory.setReadTimeout(p.upstreamTimeout());
        return RestClient.builder().baseUrl(p.ragBaseUrl()).requestFactory(factory).build();
    }

    public static void main(String[] args) {
        SpringApplication.run(GatewayApplication.class, args);
    }
}
