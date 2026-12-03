package br.com.jobhunter.automation.domain;
import java.time.Instant;
import java.util.UUID;
public record Robot(UUID candidateId, String state, int intervalMinutes, String source,
                    Instant nextRun, Instant lastRun, String lastError, int lastScanned, int lastSelected) {}

