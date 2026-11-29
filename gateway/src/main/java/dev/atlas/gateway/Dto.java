package dev.atlas.gateway;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public final class Dto {
    private Dto() {}

    /** Wire format matches the Python service and Kafka consumer: {"doc_id", "text"}. */
    public record DocumentRequest(
            @JsonProperty("doc_id") @NotBlank @Size(max = 200) String docId,
            @NotBlank @Size(max = 500_000) String text) {}

    public record AskRequest(@NotBlank @Size(min = 3, max = 2000) String question) {}
}
