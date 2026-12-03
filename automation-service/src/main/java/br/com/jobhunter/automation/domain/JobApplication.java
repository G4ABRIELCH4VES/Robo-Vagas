package br.com.jobhunter.automation.domain;
import java.time.Instant;
import java.util.UUID;
public record JobApplication(UUID id, UUID candidateId, UUID jobId, UUID resumeId,
    String title, String company, String url, String source, int score, ApplicationStatus status,
    String coverLetter, String receipt, Instant createdAt, Instant sentAt) {
    public JobApplication transition(ApplicationStatus next, String receipt) {
        status.requireTransition(next);
        return new JobApplication(id,candidateId,jobId,resumeId,title,company,url,source,score,next,
            coverLetter,receipt == null || receipt.isBlank() ? this.receipt : receipt,
            createdAt,next == ApplicationStatus.SENT ? Instant.now() : sentAt);
    }
}

