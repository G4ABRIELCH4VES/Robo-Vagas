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
    public JobCollection collect(String source, JobSearch search) {
        JobProvider provider = providers.get(source);
        if (provider == null) throw new IllegalArgumentException("Fonte desconhecida");
        if ((source.equals("linkedin") || source.equals("indeed")) && search == null)
            throw new IllegalArgumentException("Informe os critérios da busca.");
        var jobs = provider.collect(search);
        int inserted = 0;
        List<Job> saved = new ArrayList<>();
        for (var job : jobs) {
            var input = new JobInput(job.externalId(),job.title(),job.company(),job.description(),job.requirements(),job.location(),job.workMode(),job.seniority(),job.url(),job.area());
            if (!validator.validate(input).isEmpty()) throw new DependencyException("A fonte retornou dados inválidos.", null);
            var result = store.save(job);
            if (result.inserted()) inserted++;
            saved.add(result.job());
        }
        return new JobCollection(source, jobs.size(), inserted, jobs.size()-inserted, List.copyOf(saved));
    }
    public Job importJob(JobInput input) { return store.save(Job.from("manual", input)).job(); }
    public Job get(UUID id) { return store.find(id).orElseThrow(() -> new NotFoundException("Vaga não encontrada.")); }
    public List<Job> list(String source) { return store.list(source); }
}

