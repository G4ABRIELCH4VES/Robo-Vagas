package br.com.jobhunter.automation.web;
import br.com.jobhunter.automation.application.ApplicationService;
import br.com.jobhunter.automation.domain.*;
import br.com.jobhunter.automation.infrastructure.PdfResumeRenderer;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import java.util.*;
@RestController
@RequestMapping("/api/applications")
public class ApplicationController {
    private final ApplicationService service;
    private final PdfResumeRenderer pdf;
    public ApplicationController(ApplicationService service,PdfResumeRenderer pdf) { this.service=service;this.pdf=pdf; }
    public record StatusInput(@NotNull ApplicationStatus status,@Size(max=2000) String receipt,@Size(max=2000) String note) {}
    @GetMapping public List<JobApplication> list(@RequestParam UUID candidateId) { return service.list(candidateId); }
    @GetMapping("/{id}") public JobApplication get(@PathVariable UUID id) { return service.get(id); }
    @PatchMapping("/{id}/status") public JobApplication update(@PathVariable UUID id,@Valid @RequestBody StatusInput input) {
        return service.update(id,input.status(),input.receipt(),input.note());
    }
    @GetMapping("/{id}/history") public List<HistoryEvent> history(@PathVariable UUID id) { return service.history(id); }
    @GetMapping("/{id}/resume") public ResumeDocument resume(@PathVariable UUID id) { return service.resume(id); }
    @GetMapping(value="/{id}/resume.pdf",produces=MediaType.APPLICATION_PDF_VALUE)
    public ResponseEntity<byte[]> pdf(@PathVariable UUID id) {
        return ResponseEntity.ok().header(HttpHeaders.CONTENT_DISPOSITION,"attachment; filename=curriculo-"+id+".pdf")
            .contentType(MediaType.APPLICATION_PDF).body(pdf.render(service.resume(id)));
    }
}

