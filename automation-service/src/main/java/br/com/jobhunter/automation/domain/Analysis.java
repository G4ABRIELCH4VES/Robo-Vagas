package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.Job;
import java.time.Instant;
import java.util.*;
public record Analysis(UUID candidateId, Job job, int score, List<String> matchedRequirements,
    List<String> missingRequirements, String decision, String reason, Instant analyzedAt) {
    public boolean selected() { return "SELECTED".equals(decision); }
}

