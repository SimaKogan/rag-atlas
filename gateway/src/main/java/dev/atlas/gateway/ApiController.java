package dev.atlas.gateway;

import com.fasterxml.jackson.databind.JsonNode;
import dev.atlas.gateway.Dto.AskRequest;
import dev.atlas.gateway.Dto.DocumentRequest;
import jakarta.validation.Valid;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class ApiController {
    private final IngestService ingest;
    private final RagClient rag;

    public ApiController(IngestService ingest, RagClient rag) {
        this.ingest = ingest;
        this.rag = rag;
    }

    @PostMapping("/documents")
    public ResponseEntity<Map<String, String>> addDocument(@Valid @RequestBody DocumentRequest doc) {
        ingest.publish(doc);
        return ResponseEntity.accepted().body(Map.of("status", "queued", "doc_id", doc.docId()));
    }

    @PostMapping("/ask")
    public JsonNode ask(@Valid @RequestBody AskRequest req) {
        return rag.ask(req.question());
    }
}
