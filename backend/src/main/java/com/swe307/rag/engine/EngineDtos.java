package com.swe307.rag.engine;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.util.List;

/**
 * Data transfer objects exchanged with the Python RAG engine (rag_api.py).
 * The engine speaks snake_case JSON, mapped here with {@link JsonProperty}.
 */
public final class EngineDtos {

    private EngineDtos() {
    }

    /** A question from the UI. {@code k} and {@code mode} are optional. */
    public record AskRequest(
            @NotBlank @Size(min = 2, max = 1000) String question,
            @Min(1) @Max(20) Integer k,
            @Pattern(regexp = "hybrid|vector|mmr") String mode) {
    }

    /** One retrieved chunk with its score and article metadata. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record SourceChunk(
            int rank,
            Double score,
            String kind,
            String source,
            String chapter,
            String section,
            String articles,
            @JsonProperty("chunk_index") int chunkIndex,
            String text) {
    }

    /** The engine's full answer: generated text, quoted evidence, sources and timings. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Answer(
            String question,
            String answer,
            String evidence,
            String raw,
            List<SourceChunk> sources,
            String mode,
            int k,
            @JsonProperty("retrieval_ms") long retrievalMs,
            @JsonProperty("generation_ms") long generationMs,
            String model,
            @JsonProperty("embed_model") String embedModel) {
    }

    /** Retrieval-only result (no LLM), used for comparing retrieval modes. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record RetrieveResult(
            String question,
            String mode,
            int k,
            @JsonProperty("retrieval_ms") long retrievalMs,
            List<SourceChunk> sources) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record DocumentInfo(
            String source,
            int chunks,
            @JsonProperty("size_bytes") Long sizeBytes,
            boolean ingested) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record IngestResult(
            String source,
            @JsonProperty("markdown_chars") long markdownChars,
            int chunks,
            @JsonProperty("conversion_ms") long conversionMs,
            @JsonProperty("embedding_ms") long embeddingMs) {
    }
}
