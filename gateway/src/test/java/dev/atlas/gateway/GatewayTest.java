package dev.atlas.gateway;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {"gateway.api-keys=test-key,limited-key", "gateway.rate-limit-per-minute=5"})
class GatewayTest {
    @Autowired MockMvc mvc;
    @MockBean KafkaTemplate<String, String> kafka;
    @MockBean RagClient rag;

    private MockHttpServletRequestBuilder req(String path, String key, String body) {
        var r = post(path).contentType(MediaType.APPLICATION_JSON).content(body);
        return key == null ? r : r.header("X-API-Key", key);
    }

    @Test
    void rejectsMissingOrWrongKey() throws Exception {
        mvc.perform(req("/api/ask", null, "{\"question\":\"hello there\"}")).andExpect(status().isUnauthorized());
        mvc.perform(req("/api/ask", "nope", "{\"question\":\"hello there\"}")).andExpect(status().isUnauthorized());
    }

    @Test
    void documentIsPublishedToKafkaKeyedByDocId() throws Exception {
        when(kafka.send(eq("documents.ingest"), eq("handbook"), org.mockito.ArgumentMatchers.anyString()))
                .thenReturn(CompletableFuture.completedFuture(null));
        mvc.perform(req("/api/documents", "test-key", "{\"doc_id\":\"handbook\",\"text\":\"Vacation is 25 days.\"}"))
                .andExpect(status().isAccepted())
                .andExpect(jsonPath("$.status").value("queued"));
        verify(kafka).send(eq("documents.ingest"), eq("handbook"),
                argThat((String s) -> s.contains("\"doc_id\":\"handbook\"")));
    }

    @Test
    void kafkaFailureBecomes503() throws Exception {
        when(kafka.send(org.mockito.ArgumentMatchers.anyString(), org.mockito.ArgumentMatchers.anyString(),
                org.mockito.ArgumentMatchers.anyString()))
                .thenReturn(CompletableFuture.failedFuture(new RuntimeException("broker down")));
        mvc.perform(req("/api/documents", "test-key", "{\"doc_id\":\"a\",\"text\":\"b\"}"))
                .andExpect(status().isServiceUnavailable());
    }

    @Test
    void invalidBodyIs400() throws Exception {
        mvc.perform(req("/api/documents", "test-key", "{\"doc_id\":\"\",\"text\":\"b\"}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void askIsProxiedToRagService() throws Exception {
        when(rag.ask("What is the policy?")).thenReturn(new ObjectMapper().readTree("{\"answer\":\"25 days [1]\"}"));
        mvc.perform(req("/api/ask", "test-key", "{\"question\":\"What is the policy?\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.answer").value("25 days [1]"));
    }

    @Test
    void rateLimitReturns429() throws Exception {
        for (int i = 0; i < 5; i++) {
            mvc.perform(req("/api/ask", "limited-key", "{\"question\":\"hello there\"}"));
        }
        mvc.perform(req("/api/ask", "limited-key", "{\"question\":\"hello there\"}"))
                .andExpect(status().isTooManyRequests());
    }
}
