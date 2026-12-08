package com.swe307.rag.engine;

import com.swe307.rag.engine.EngineDtos.Answer;
import com.swe307.rag.engine.EngineDtos.AskRequest;
import com.swe307.rag.engine.EngineDtos.DocumentInfo;
import com.swe307.rag.engine.EngineDtos.IngestResult;
import com.swe307.rag.engine.EngineDtos.RetrieveResult;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/**
 * HTTP client for the Python RAG engine. The engine does the AI work
 * (Docling, chunking, qwen3 embeddings, ChromaDB, Llama 3.2); this backend
 * handles the API, validation, history and serving the UI.
 */
@Component
public class RagEngineClient {

    /** For questions, health and browsing: answers arrive within seconds. */
    private final RestClient http;
    /** For ingestion: Docling conversion of a new PDF can take minutes. */
    private final RestClient slow;

    public RagEngineClient(@Value("${rag.engine.url}") String baseUrl,
                           @Value("${rag.engine.connect-timeout}") Duration connectTimeout,
                           @Value("${rag.engine.read-timeout}") Duration readTimeout,
                           @Value("${rag.engine.ingest-timeout}") Duration ingestTimeout) {
        HttpClient jdk = HttpClient.newBuilder()
                .connectTimeout(connectTimeout)
                .version(HttpClient.Version.HTTP_1_1)
                .build();
        this.http = RestClient.builder().baseUrl(baseUrl).requestFactory(factory(jdk, readTimeout)).build();
        this.slow = RestClient.builder().baseUrl(baseUrl).requestFactory(factory(jdk, ingestTimeout)).build();
    }

    private static JdkClientHttpRequestFactory factory(HttpClient client, Duration readTimeout) {
        JdkClientHttpRequestFactory f = new JdkClientHttpRequestFactory(client);
        f.setReadTimeout(readTimeout);
        return f;
    }

    public Map<String, Object> health() {
        return http.get().uri("/health").retrieve().body(new ParameterizedTypeReference<>() {
        });
    }

    public Answer ask(AskRequest request) {
        return http.post().uri("/ask").contentType(MediaType.APPLICATION_JSON)
                .body(request).retrieve().body(Answer.class);
    }

    public RetrieveResult retrieve(AskRequest request) {
        return http.post().uri("/retrieve").contentType(MediaType.APPLICATION_JSON)
                .body(request).retrieve().body(RetrieveResult.class);
    }

    public List<DocumentInfo> documents() {
        return http.get().uri("/documents").retrieve().body(new ParameterizedTypeReference<>() {
        });
    }

    public Map<String, Object> chunks(String source, String q, int limit) {
        return http.get().uri(b -> b.path("/chunks")
                        .queryParamIfPresent("source", java.util.Optional.ofNullable(blankToNull(source)))
                        .queryParamIfPresent("q", java.util.Optional.ofNullable(blankToNull(q)))
                        .queryParam("limit", limit).build())
                .retrieve().body(new ParameterizedTypeReference<>() {
                });
    }

    public IngestResult upload(MultipartFile file) throws IOException {
        ByteArrayResource resource = new ByteArrayResource(file.getBytes()) {
            @Override
            public String getFilename() {
                return file.getOriginalFilename();
            }
        };
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("file", resource);
        return slow.post().uri("/documents").contentType(MediaType.MULTIPART_FORM_DATA)
                .body(form).retrieve().body(IngestResult.class);
    }

    public IngestResult reingest(String name) {
        return slow.post().uri("/documents/{name}/reingest", name).retrieve().body(IngestResult.class);
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s;
    }
}
