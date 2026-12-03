package br.com.jobhunter.automation.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
@Repository
public class JdbcAutomationStore implements AutomationStore {
    private final JdbcClient db;
    private final JsonDocuments json;
    public JdbcAutomationStore(JdbcClient db, ObjectMapper mapper) { this.db=db; json=new JsonDocuments(mapper); }
    public void ensureRobot(UUID id) {
        db.sql("INSERT INTO robots(candidate_id) VALUES(:id) ON CONFLICT DO NOTHING").param("id",id).update();
    }
    public Optional<Robot> robot(UUID id, boolean lock) {
        return db.sql("SELECT * FROM robots WHERE candidate_id=:id"+(lock?" FOR UPDATE SKIP LOCKED":"")).param("id",id)
            .query((r,n) -> new Robot(r.getObject("candidate_id",UUID.class),r.getString("state"),r.getInt("interval_minutes"),
                r.getString("source"), instant(r.getTimestamp("next_run")),instant(r.getTimestamp("last_run")),
                r.getString("last_error"),r.getInt("last_scanned"),r.getInt("last_selected"))).optional();
    }
    private static Instant instant(Timestamp t) { return t==null?null:t.toInstant(); }
    public void saveRobot(Robot r) {
        db.sql("UPDATE robots SET state=:state,interval_minutes=:interval,source=:source,next_run=:next,last_run=:last,last_error=:error,last_scanned=:scanned,last_selected=:selected WHERE candidate_id=:id")
            .param("id",r.candidateId()).param("state",r.state()).param("interval",r.intervalMinutes()).param("source",r.source())
            .param("next",r.nextRun()==null?null:Timestamp.from(r.nextRun())).param("last",r.lastRun()==null?null:Timestamp.from(r.lastRun()))
            .param("error",r.lastError()).param("scanned",r.lastScanned()).param("selected",r.lastSelected()).update();
    }
    public List<UUID> dueRobots() {
        return db.sql("SELECT candidate_id FROM robots WHERE state='RUNNING' AND next_run<=now() ORDER BY next_run LIMIT 50").query(UUID.class).list();
    }
    public void recordFailure(UUID id, String error) {
        db.sql("UPDATE robots SET last_error=:error,next_run=now()+interval_minutes*interval '1 minute' WHERE candidate_id=:id")
            .param("id",id).param("error",error).update();
    }
    public void saveAnalysis(Analysis a) {
        db.sql("INSERT INTO analyses(candidate_id,job_id,score,document) VALUES(:c,:j,:s,:doc) ON CONFLICT(candidate_id,job_id) DO UPDATE SET score=excluded.score,document=excluded.document")
            .param("c",a.candidateId()).param("j",a.job().id()).param("s",a.score()).param("doc",json.write(a)).update();
    }
    public List<Analysis> analyses(UUID id) {
        return db.sql("SELECT document FROM analyses WHERE candidate_id=:id ORDER BY score DESC,job_id LIMIT 1000").param("id",id)
            .query((r,n) -> json.read(r.getString(1),Analysis.class)).list();
    }
    public boolean applicationExists(UUID c, UUID j) {
        return db.sql("SELECT count(*) FROM applications WHERE candidate_id=:c AND job_id=:j").param("c",c).param("j",j).query(Long.class).single()>0;
    }
    public void createApplication(JobApplication a, ResumeDocument resume) {
        db.sql("INSERT INTO resumes(id,document) VALUES(:id,:doc)").param("id",resume.id()).param("doc",json.write(resume)).update();
        db.sql("INSERT INTO applications(id,candidate_id,job_id,resume_id,document) VALUES(:id,:c,:j,:r,:doc)")
            .param("id",a.id()).param("c",a.candidateId()).param("j",a.jobId()).param("r",a.resumeId()).param("doc",json.write(a)).update();
        event(a,"Currículo gerado. Aguardando ação do candidato; envio externo não realizado.");
    }
    public Optional<JobApplication> application(UUID id, boolean lock) {
        return db.sql("SELECT document FROM applications WHERE id=:id"+(lock?" FOR UPDATE":"")).param("id",id)
            .query((r,n) -> json.read(r.getString(1),JobApplication.class)).optional();
    }
    public List<JobApplication> applications(UUID id) {
        return db.sql("SELECT document FROM applications WHERE candidate_id=:id ORDER BY created_at DESC,id LIMIT 1000").param("id",id)
            .query((r,n) -> json.read(r.getString(1),JobApplication.class)).list();
    }
    public void updateApplication(JobApplication a, String note) {
        db.sql("UPDATE applications SET document=:doc WHERE id=:id").param("id",a.id()).param("doc",json.write(a)).update();
        event(a,note);
    }
    private void event(JobApplication a, String note) {
        var h=new HistoryEvent(UUID.randomUUID(),a.id(),a.status().name(),note,Instant.now());
        db.sql("INSERT INTO history(id,application_id,document) VALUES(:id,:app,:doc)").param("id",h.id())
            .param("app",a.id()).param("doc",json.write(h)).update();
    }
    public Optional<ResumeDocument> resume(UUID id) {
        return db.sql("SELECT document FROM resumes WHERE id=:id").param("id",id).query((r,n) -> json.read(r.getString(1),ResumeDocument.class)).optional();
    }
    public List<HistoryEvent> history(UUID id) {
        return db.sql("SELECT document FROM history WHERE application_id=:id ORDER BY created_at,id").param("id",id)
            .query((r,n) -> json.read(r.getString(1),HistoryEvent.class)).list();
    }
}

