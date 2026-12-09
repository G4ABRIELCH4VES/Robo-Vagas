package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.*;
import java.util.List;
public interface JobGateway { List<Job> collect(String source, JobSearch search); List<Job> list(String source); }

