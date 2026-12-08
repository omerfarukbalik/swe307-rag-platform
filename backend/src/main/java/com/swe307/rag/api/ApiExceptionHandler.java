package com.swe307.rag.api;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;

import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/** Turns errors into JSON (RFC 9457 problem details) that the UI can show to the user. */
@RestControllerAdvice
public class ApiExceptionHandler {

    private static final Pattern DETAIL = Pattern.compile("\"detail\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"");

    /** The Python engine is not running or did not answer in time. */
    @ExceptionHandler(ResourceAccessException.class)
    public ProblemDetail engineDown(ResourceAccessException e) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE,
                "The RAG engine is not reachable. Start it with:  python rag_api.py");
        p.setTitle("RAG engine unavailable");
        return p;
    }

    /** The engine answered with an error: pass its status and message through. */
    @ExceptionHandler(HttpStatusCodeException.class)
    public ProblemDetail engineError(HttpStatusCodeException e) {
        String body = e.getResponseBodyAsString();
        Matcher m = DETAIL.matcher(body);
        String detail = m.find() ? m.group(1).replace("\\\"", "\"") : body;
        ProblemDetail p = ProblemDetail.forStatusAndDetail(e.getStatusCode(), detail);
        p.setTitle("RAG engine error");
        return p;
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail invalid(MethodArgumentNotValidException e) {
        String detail = e.getBindingResult().getFieldErrors().stream()
                .map(f -> f.getField() + ": " + f.getDefaultMessage())
                .collect(Collectors.joining(", "));
        ProblemDetail p = ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, detail);
        p.setTitle("Invalid request");
        return p;
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ProblemDetail badRequest(IllegalArgumentException e) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, e.getMessage());
        p.setTitle("Invalid request");
        return p;
    }
}
