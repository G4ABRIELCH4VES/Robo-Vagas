package br.com.jobhunter.jobs.domain;
import br.com.jobhunter.contracts.*;
import java.util.List;
/** Strategy: each provider owns its collection protocol and permissions. */
public interface JobProvider {
    String name();
    List<Job> collect(JobSearch search);
}

