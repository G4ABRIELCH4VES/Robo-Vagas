package br.com.jobhunter.profile.web;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.profile.application.CandidateService;
import jakarta.validation.Valid;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import java.net.URI;
import java.util.*;
@RestController
@RequestMapping("/api/candidates")
public class CandidateController {
    private final CandidateService service;
    public CandidateController(CandidateService service) { this.service = service; }
    @GetMapping public List<Candidate> list() { return service.list(); }
    @GetMapping("/{id}") public Candidate get(@PathVariable UUID id) { return service.get(id); }
    @PostMapping public ResponseEntity<Candidate> create(@Valid @RequestBody CandidateInput input) {
        var candidate = service.create(input);
        return ResponseEntity.created(URI.create("/api/candidates/" + candidate.id())).body(candidate);
    }
    @PutMapping("/{id}") public Candidate update(@PathVariable UUID id, @Valid @RequestBody CandidateInput input) { return service.update(id, input); }
}

