package br.com.jobhunter.profile.application;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.profile.domain.CandidateStore;
import org.springframework.stereotype.Service;
import java.util.*;
@Service
public class CandidateService {
    private final CandidateStore store;
    public CandidateService(CandidateStore store) { this.store = store; }
    public Candidate create(CandidateInput input) { return store.save(Candidate.from(UUID.randomUUID(), input)); }
    public Candidate update(UUID id, CandidateInput input) { get(id); return store.save(Candidate.from(id, input)); }
    public Candidate get(UUID id) { return store.find(id).orElseThrow(() -> new NotFoundException("Candidato não encontrado.")); }
    public List<Candidate> list() { return store.list(); }
}

