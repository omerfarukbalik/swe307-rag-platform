package com.swe307.rag.history;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

import java.util.List;

public interface QueryLogRepository extends JpaRepository<QueryLog, Long> {

    List<QueryLog> findAllByOrderByCreatedAtDesc(Pageable pageable);

    @Query("select coalesce(avg(q.retrievalMs), 0) from QueryLog q")
    double averageRetrievalMs();

    @Query("select coalesce(avg(q.generationMs), 0) from QueryLog q")
    double averageGenerationMs();
}
