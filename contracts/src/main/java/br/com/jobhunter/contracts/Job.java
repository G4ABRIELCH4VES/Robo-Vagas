package br.com.jobhunter.contracts;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
public record Job(UUID id, String source, String externalId, String title, String company,
                  String description, List<String> requirements, String location, String workMode,
                  String seniority, String url, String area, Instant collectedAt,
                  boolean active, boolean automaticSubmissionAllowed) {
    public static Job from(String source, JobInput i) {
        return new Job(UUID.randomUUID(), source, i.externalId(), i.title(), i.company(), i.description(),
            i.requirements(), i.location(), i.workMode(), i.seniority(), i.url(), i.area(), Instant.now(), true, false);
    }
}

