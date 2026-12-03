package br.com.jobhunter.automation.infrastructure;
import br.com.jobhunter.automation.application.RobotService;
import br.com.jobhunter.automation.domain.AutomationStore;
import br.com.jobhunter.contracts.ConflictException;
import org.slf4j.*;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
@Component
public class RobotScheduler {
    private static final Logger log=LoggerFactory.getLogger(RobotScheduler.class);
    private final RobotService service;
    private final AutomationStore store;
    public RobotScheduler(RobotService service, AutomationStore store) { this.service=service; this.store=store; }
    @Scheduled(fixedDelayString="${robot.poll-ms:15000}")
    public void tick() {
        for (var id : store.dueRobots()) {
            try { service.run(id,true); }
            catch (ConflictException ignored) { /* Another instance owns the row lock. */ }
            catch (RuntimeException e) {
                log.warn("Ciclo agendado falhou para robô {}: {}",id,e.getClass().getSimpleName());
                store.recordFailure(id,"O ciclo falhou. Consulte os serviços e tente novamente.");
            }
        }
    }
}

