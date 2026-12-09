package br.com.jobhunter.jobs.web;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.jobs.application.JobService;
import jakarta.validation.Valid;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import java.net.URI;
import java.util.*;
@RestController
@RequestMapping("/api/jobs")
public class JobController {
    private final JobService service;
    public JobController(JobService service) { this.service = service; }
    @GetMapping public List<Job> list(@RequestParam(required=false) String source) { return service.list(source); }
    @GetMapping("/{id}") public Job get(@PathVariable UUID id) { return service.get(id); }
    @PostMapping public ResponseEntity<Job> importJob(@Valid @RequestBody JobInput input) {
        var job = service.importJob(input);
        return ResponseEntity.created(URI.create("/api/jobs/" + job.id())).body(job);
    }
    @PostMapping("/collect") public JobCollection collect(@RequestParam(defaultValue="linkedin") String source,
            @Valid @RequestBody(required=false) JobSearch search) { return service.collect(source, search); }
}

