package br.com.jobhunter.jobs.domain;
import br.com.jobhunter.contracts.Job;
import java.util.*;
public interface JobStore {
    record Saved(Job job, boolean inserted) {}
    Saved save(Job job);
    Optional<Job> find(UUID id);
    List<Job> list(String source);
}

