package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.*;
public interface MatchingStrategy { Analysis analyze(Candidate candidate, Job job); }

