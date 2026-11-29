package dev.atlas.gateway;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/** Thin client for the Python RAG service. The answer is passed through untouched. */
@Component
public class RagClient {
    private final RestClient http;

    public RagClient(RestClient http) {
        this.http = http;
    }

    public JsonNode ask(String question) {
        try {
            return http.post().uri("/ask").contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of("question", question)).retrieve().body(JsonNode.class);
        } catch (RestClientException e) {
            throw new ApiErrors.UpstreamException(e);
        }
    }
}
