package br.com.jobhunter.automation.application;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Instant;
import java.util.*;
@Service
public class RobotService {
    private final AutomationStore store;
    private final CandidateGateway candidates;
    private final CycleService cycles;
    public RobotService(AutomationStore store, CandidateGateway candidates, CycleService cycles) {
        this.store=store; this.candidates=candidates; this.cycles=cycles;
    }
    public Robot get(UUID id) {
        candidates.get(id);
        return store.robot(id,false).orElseGet(() -> {
            store.ensureRobot(id);
            return store.robot(id,false).orElseThrow(() -> new NotFoundException("Robô não encontrado."));
        });
    }
    @Transactional
    public Robot configure(UUID id, int interval, String source) {
        get(id);
        Robot r=locked(id);
        var updated=new Robot(id,"PAUSED",interval,source,null,r.lastRun(),r.lastError(),r.lastScanned(),r.lastSelected());
        store.saveRobot(updated); return updated;
    }
    @Transactional
    public Robot change(UUID id, String state) {
        get(id);
        Robot r=locked(id);
        var updated=new Robot(id,state,r.intervalMinutes(),r.source(),state.equals("RUNNING")?Instant.now():null,r.lastRun(),r.lastError(),r.lastScanned(),r.lastSelected());
        store.saveRobot(updated); return updated;
    }
    private Robot locked(UUID id) {
        return store.robot(id,true).orElseThrow(() -> new ConflictException("Robô ocupado. Aguarde o ciclo atual terminar."));
    }
    public Robot run(UUID id, boolean scheduled) {
        if (!scheduled) get(id);
        try { return cycles.run(id,scheduled); }
        catch (DependencyException e) { store.recordFailure(id,e.getMessage()); throw e; }
    }
    public List<Analysis> analyses(UUID id) { get(id); return store.analyses(id); }
}

