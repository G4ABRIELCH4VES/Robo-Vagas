package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.Candidate;
public interface ResumeComposer { ResumeDocument compose(Candidate candidate, Analysis analysis); }

