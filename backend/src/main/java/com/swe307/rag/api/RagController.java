package com.swe307.rag.api;

import com.swe307.rag.engine.EngineDtos.Answer;
import com.swe307.rag.engine.EngineDtos.AskRequest;
import com.swe307.rag.engine.EngineDtos.DocumentInfo;
import com.swe307.rag.engine.EngineDtos.IngestResult;
import com.swe307.rag.engine.EngineDtos.RetrieveResult;
import com.swe307.rag.engine.EngineDtos.SourceChunk;
import com.swe307.rag.engine.RagEngineClient;
import com.swe307.rag.history.QueryLog;
import com.swe307.rag.history.QueryLogRepository;
import jakarta.validation.Valid;
import org.springframework.boot.SpringBootVersion;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/** REST API used by the web UI (served from /static by this same application). */
@RestController
@RequestMapping("/api")
public class RagController {

    private static final List<String> MODES = List.of("vector", "mmr", "hybrid");

    private final RagEngineClient engine;
    private final QueryLogRepository history;

    public RagController(RagEngineClient engine, QueryLogRepository history) {
        this.engine = engine;
        this.history = history;
    }

    /** Health of the whole system: this backend + the Python engine + Ollama + ChromaDB. */
    @GetMapping("/status")
    public Map<String, Object> status() {
        Map<String, Object> backend = new LinkedHashMap<>();
        backend.put("status", "UP");
        backend.put("springBoot", SpringBootVersion.getVersion());
        backend.put("java", Runtime.version().toString());
        backend.put("uptimeSeconds", ManagementFactory.getRuntimeMXBean().getUptime() / 1000);
        backend.put("questionsAnswered", history.count());
        backend.put("avgRetrievalMs", Math.round(history.averageRetrievalMs()));
        backend.put("avgGenerationMs", Math.round(history.averageGenerationMs()));

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("backend", backend);
        try {
            result.put("engine", engine.health());
        } catch (Exception e) {
            result.put("engine", Map.of("status", "DOWN",
                    "error", "RAG engine not reachable. Start it with: python rag_api.py"));
        }
        return result;
    }

    /** Full RAG: retrieve chunks, generate an answer with Llama 3.2, save it to history. */
    @PostMapping("/ask")
    public Answer ask(@Valid @RequestBody AskRequest request) {
        Answer answer = engine.ask(request);
        String articles = answer.sources().stream()
                .map(SourceChunk::articles)
                .filter(a -> a != null && !a.isBlank())
                .distinct()
                .collect(Collectors.joining("; "));
        history.save(new QueryLog(answer.question(), answer.answer(), answer.evidence(), articles,
                answer.mode(), answer.k(), answer.retrievalMs(), answer.generationMs(), answer.model()));
        return answer;
    }

    /** Retrieval only (no LLM). */
    @PostMapping("/retrieve")
    public RetrieveResult retrieve(@Valid @RequestBody AskRequest request) {
        return engine.retrieve(request);
    }

    /** Same question through vector, MMR and hybrid retrieval, side by side. */
    @PostMapping("/compare")
    public Map<String, RetrieveResult> compare(@Valid @RequestBody AskRequest request) {
        Map<String, RetrieveResult> out = new LinkedHashMap<>();
        for (String mode : MODES) {
            out.put(mode, engine.retrieve(new AskRequest(request.question(), request.k(), mode)));
        }
        return out;
    }

    @GetMapping("/documents")
    public List<DocumentInfo> documents() {
        return engine.documents();
    }

    /** Upload a PDF: the engine runs Docling → chunking → embedding → ChromaDB on it. */
    @PostMapping(value = "/documents", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public IngestResult upload(@RequestPart("file") MultipartFile file) throws IOException {
        String name = file.getOriginalFilename();
        if (file.isEmpty() || name == null || !name.toLowerCase().endsWith(".pdf")) {
            throw new IllegalArgumentException("Please choose a non-empty .pdf file.");
        }
        return engine.upload(file);
    }

    @PostMapping("/documents/{name}/reingest")
    public IngestResult reingest(@PathVariable String name) {
        return engine.reingest(name);
    }

    /** Browse the chunks stored in ChromaDB (optionally filtered by document or text). */
    @GetMapping("/chunks")
    public Map<String, Object> chunks(@RequestParam(required = false) String source,
                                      @RequestParam(required = false) String q,
                                      @RequestParam(defaultValue = "200") int limit) {
        return engine.chunks(source, q, Math.min(Math.max(limit, 1), 500));
    }

    @GetMapping("/history")
    public List<QueryLog> history(@RequestParam(defaultValue = "50") int limit) {
        return history.findAllByOrderByCreatedAtDesc(PageRequest.of(0, Math.min(Math.max(limit, 1), 500)));
    }

    @DeleteMapping("/history")
    public Map<String, Object> clearHistory() {
        long n = history.count();
        history.deleteAll();
        return Map.of("deleted", n);
    }
}
