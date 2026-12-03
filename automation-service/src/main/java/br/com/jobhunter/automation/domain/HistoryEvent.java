package br.com.jobhunter.automation.domain;
import java.time.Instant;
import java.util.UUID;
public record HistoryEvent(UUID id, UUID applicationId, String status, String note, Instant at) {}

