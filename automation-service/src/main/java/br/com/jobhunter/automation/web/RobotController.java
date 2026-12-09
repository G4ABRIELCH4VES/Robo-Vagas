package br.com.jobhunter.automation.web;
import br.com.jobhunter.automation.application.RobotService;
import br.com.jobhunter.automation.domain.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import java.util.*;
@RestController
@RequestMapping("/api/robots/{candidateId}")
public class RobotController {
    private final RobotService service;
    public RobotController(RobotService service) { this.service=service; }
    public record Configuration(@Min(5) @Max(1440) int intervalMinutes, @NotBlank @Pattern(regexp="linkedin|indeed|linkedin_indeed|arbeitnow|manual") String source) {}
    @GetMapping public Robot get(@PathVariable UUID candidateId) { return service.get(candidateId); }
    @PutMapping public Robot configure(@PathVariable UUID candidateId,@Valid @RequestBody Configuration input) {
        return service.configure(candidateId,input.intervalMinutes(),input.source());
    }
    @PostMapping("/start") public Robot start(@PathVariable UUID candidateId) { return service.change(candidateId,"RUNNING"); }
    @PostMapping("/pause") public Robot pause(@PathVariable UUID candidateId) { return service.change(candidateId,"PAUSED"); }
    @PostMapping("/stop") public Robot stop(@PathVariable UUID candidateId) { return service.change(candidateId,"STOPPED"); }
    @PostMapping("/run") public Robot run(@PathVariable UUID candidateId) { return service.run(candidateId,false); }
    @GetMapping("/analyses") public List<Analysis> analyses(@PathVariable UUID candidateId) { return service.analyses(candidateId); }
}

