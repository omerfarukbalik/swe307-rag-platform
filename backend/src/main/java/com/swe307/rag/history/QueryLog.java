package com.swe307.rag.history;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;

/** One answered question, stored so the UI can show a history and statistics. */
@Entity
@Table(name = "query_log")
public class QueryLog {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 1000)
    private String question;

    @Column(length = 4000)
    private String answer;

    @Column(length = 4000)
    private String evidence;

    /** Articles of the retrieved chunks, e.g. "MADDE 14; MADDE 13". */
    @Column(length = 1000)
    private String articles;

    private String mode;
    private int topK;
    private long retrievalMs;
    private long generationMs;
    private String model;
    private Instant createdAt = Instant.now();

    protected QueryLog() {
    }

    public QueryLog(String question, String answer, String evidence, String articles, String mode,
                    int topK, long retrievalMs, long generationMs, String model) {
        this.question = cut(question, 1000);
        this.answer = cut(answer, 4000);
        this.evidence = cut(evidence, 4000);
        this.articles = cut(articles, 1000);
        this.mode = mode;
        this.topK = topK;
        this.retrievalMs = retrievalMs;
        this.generationMs = generationMs;
        this.model = model;
    }

    private static String cut(String s, int max) {
        return s == null || s.length() <= max ? s : s.substring(0, max);
    }

    public Long getId() { return id; }
    public String getQuestion() { return question; }
    public String getAnswer() { return answer; }
    public String getEvidence() { return evidence; }
    public String getArticles() { return articles; }
    public String getMode() { return mode; }
    public int getTopK() { return topK; }
    public long getRetrievalMs() { return retrievalMs; }
    public long getGenerationMs() { return generationMs; }
    public String getModel() { return model; }
    public Instant getCreatedAt() { return createdAt; }
}
