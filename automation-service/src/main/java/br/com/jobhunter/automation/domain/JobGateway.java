package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.Job;
import java.util.List;
public interface JobGateway { void collect(String source); List<Job> list(); }

