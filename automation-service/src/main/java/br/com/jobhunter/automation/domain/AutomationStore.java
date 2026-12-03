package br.com.jobhunter.automation.domain;
import java.util.*;
public interface AutomationStore {
    void ensureRobot(UUID candidateId);
    Optional<Robot> robot(UUID candidateId, boolean lock);
    void saveRobot(Robot robot);
    List<UUID> dueRobots();
    void recordFailure(UUID candidateId, String message);
    void saveAnalysis(Analysis analysis);
    List<Analysis> analyses(UUID candidateId);
    boolean applicationExists(UUID candidateId, UUID jobId);
    void createApplication(JobApplication application, ResumeDocument resume);
    Optional<JobApplication> application(UUID id, boolean lock);
    List<JobApplication> applications(UUID candidateId);
    void updateApplication(JobApplication application, String note);
    Optional<ResumeDocument> resume(UUID id);
    List<HistoryEvent> history(UUID applicationId);
}

