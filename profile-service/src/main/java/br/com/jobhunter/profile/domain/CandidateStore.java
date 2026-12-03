package br.com.jobhunter.profile.domain;
import br.com.jobhunter.contracts.Candidate;
import java.util.*;
public interface CandidateStore {
    Candidate save(Candidate candidate);
    Optional<Candidate> find(UUID id);
    List<Candidate> list();
}

