package br.com.jobhunter.automation.domain;
import java.time.Instant;
import java.util.*;
public record ResumeDocument(UUID id, UUID candidateId, UUID jobId, String name, String email,
    String phone, String city, String targetTitle, String education, List<String> skills,
    List<String> qualities, List<String> experiences, List<String> projects,
    List<String> certifications, Instant createdAt) {}

