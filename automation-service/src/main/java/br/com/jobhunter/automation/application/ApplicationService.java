package br.com.jobhunter.automation.application;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.*;
@Service
public class ApplicationService {
    private final AutomationStore store;
    public ApplicationService(AutomationStore store) { this.store=store; }
    public List<JobApplication> list(UUID candidateId) { return store.applications(candidateId); }
    public JobApplication get(UUID id) {
        return store.application(id,false).orElseThrow(() -> new NotFoundException("Candidatura não encontrada."));
    }
    @Transactional
    public JobApplication update(UUID id, ApplicationStatus next, String receipt, String note) {
        JobApplication app=store.application(id,true).orElseThrow(() -> new NotFoundException("Candidatura não encontrada."));
        if (next==ApplicationStatus.SENT && (receipt==null || receipt.isBlank()))
            throw new IllegalArgumentException("Informe o comprovante do envio manual.");
        if (app.source().equals("demo") && next==ApplicationStatus.SENT)
            throw new ConflictException("Vagas demonstrativas não recebem candidaturas reais.");
        JobApplication updated=app.transition(next,receipt);
        store.updateApplication(updated,note==null || note.isBlank()?"Status atualizado pelo candidato.":note);
        return updated;
    }
    public ResumeDocument resume(UUID applicationId) {
        return store.resume(get(applicationId).resumeId()).orElseThrow(() -> new NotFoundException("Currículo não encontrado."));
    }
    public List<HistoryEvent> history(UUID id) { get(id); return store.history(id); }
}

