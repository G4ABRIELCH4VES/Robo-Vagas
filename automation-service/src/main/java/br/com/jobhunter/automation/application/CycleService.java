package br.com.jobhunter.automation.application;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.*;
@Service
public class CycleService {
    private final AutomationStore store;
    private final CandidateGateway candidates;
    private final JobGateway jobs;
    private final MatchingStrategy matching;
    private final ResumeComposer resumes;
    public CycleService(AutomationStore store, CandidateGateway candidates, JobGateway jobs, MatchingStrategy matching, ResumeComposer resumes) {
        this.store=store; this.candidates=candidates; this.jobs=jobs; this.matching=matching; this.resumes=resumes;
    }
    @Transactional
    public Robot run(UUID id, boolean scheduled) {
        Robot robot = store.robot(id,true).orElseThrow(() -> new ConflictException("Um ciclo ou uma alteração do robô já está em execução."));
        if (scheduled && (!robot.state().equals("RUNNING") || robot.nextRun()==null || robot.nextRun().isAfter(Instant.now()))) return robot;
        if (!scheduled && robot.state().equals("STOPPED")) throw new ConflictException("Inicie ou configure o robô antes de executar outro ciclo.");
        Candidate c = candidates.get(id);
        List<Job> vacancies;
        List<String> warnings=new ArrayList<>();
        if(robot.source().equals("manual")) vacancies=jobs.list("manual");
        else {
            var sources=robot.source().equals("linkedin_indeed")?List.of("linkedin","indeed"):List.of(robot.source());
            Map<UUID,Job> collected=new LinkedHashMap<>();
            int succeeded=0;
            for(String source:sources) {
                try {
                    for(Job job:jobs.collect(source,JobSearch.from(c))) collected.put(job.id(),job);
                    succeeded++;
                } catch(DependencyException e) { warnings.add(source+": "+e.getMessage()); }
            }
            if(succeeded==0) throw new DependencyException(String.join(" ",warnings),null);
            vacancies=List.copyOf(collected.values());
        }
        int selected=0;
        for (Job j : vacancies) {
            Analysis a = matching.analyze(c,j);
            store.saveAnalysis(a);
            if (!a.selected()) continue;
            selected++;
            if (store.applicationExists(id,j.id())) continue;
            ResumeDocument resume = resumes.compose(c,a);
            // No provider in this version is authorized to submit applications.
            // Consent alone must never be interpreted as platform permission.
            var app = new JobApplication(UUID.randomUUID(),id,j.id(),resume.id(),j.title(),j.company(),j.url(),j.source(),a.score(),
                ApplicationStatus.AWAITING_ACTION,
                "Tenho interesse na oportunidade "+j.title()+". Minhas habilidades cadastradas incluem "+String.join(", ",resume.skills())+".",
                null,Instant.now(),null);
            store.createApplication(app,resume);
        }
        Instant now = Instant.now();
        var updated = new Robot(id,robot.state(),robot.intervalMinutes(),robot.source(),
            robot.state().equals("RUNNING")?now.plus(robot.intervalMinutes(),ChronoUnit.MINUTES):null,
            now,warnings.isEmpty()?null:String.join(" ",warnings),vacancies.size(),selected);
        store.saveRobot(updated);
        return updated;
    }
}

