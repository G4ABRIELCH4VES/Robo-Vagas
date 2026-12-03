package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.Candidate;
import java.util.UUID;
public interface CandidateGateway { Candidate get(UUID id); }

