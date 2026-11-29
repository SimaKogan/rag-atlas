package dev.atlas.gateway;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import dev.atlas.gateway.Dto.DocumentRequest;
import dev.atlas.gateway.GatewayApplication.GatewayProperties;
import java.util.concurrent.TimeUnit;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class IngestService {
    private final KafkaTemplate<String, String> kafka;
    private final GatewayProperties props;
    private final ObjectMapper mapper;

    public IngestService(KafkaTemplate<String, String> kafka, GatewayProperties props, ObjectMapper mapper) {
        this.kafka = kafka;
        this.props = props;
        this.mapper = mapper;
    }

    /** Keyed by doc_id so updates to one document stay ordered. Returns only after the broker acked. */
    public void publish(DocumentRequest doc) {
        try {
            String json = mapper.writeValueAsString(doc);
            kafka.send(props.ingestTopic(), doc.docId(), json).get(5, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new ApiErrors.IngestUnavailableException(e);
        } catch (JsonProcessingException | java.util.concurrent.ExecutionException
                 | java.util.concurrent.TimeoutException e) {
            throw new ApiErrors.IngestUnavailableException(e);
        }
    }
}
