package br.com.jobhunter.jobs.application;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.jobs.domain.*;
import jakarta.validation.Validator;
import org.springframework.stereotype.Service;
import java.util.*;
@Service
public class JobService {
    private final JobStore store;
    private final Map<String, JobProvider> providers;
    private final Validator validator;
    public JobService(JobStore store, List<JobProvider> providers, Validator validator) {
        this.store = store; this.validator = validator;
        this.providers = providers.stream().collect(java.util.stream.Collectors.toUnmodifiableMap(JobProvider::name, p -> p));
    }
    public record CollectionResult(String source, int collected, int inserted, int duplicates) {}
    public CollectionResult collect(String source) {
        JobProvider provider = providers.get(source);
        if (provider == null) throw new IllegalArgumentException("Fonte desconhecida");
        var jobs = provider.collect();
        int inserted = 0;
        for (var job : jobs) {
            var input = new JobInput(job.externalId(),job.title(),job.company(),job.description(),job.requirements(),job.location(),job.workMode(),job.seniority(),job.url(),job.area());
            if (!validator.validate(input).isEmpty()) throw new DependencyException("A fonte retornou dados inválidos.", null);
            if (store.save(job).inserted()) inserted++;
        }
        return new CollectionResult(source, jobs.size(), inserted, jobs.size()-inserted);
    }
    public Job importJob(JobInput input) { return store.save(Job.from("manual", input)).job(); }
    public Job get(UUID id) { return store.find(id).orElseThrow(() -> new NotFoundException("Vaga não encontrada.")); }
    public List<Job> list() { return store.list(); }
}

