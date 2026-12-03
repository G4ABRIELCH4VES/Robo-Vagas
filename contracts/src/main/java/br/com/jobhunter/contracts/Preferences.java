package br.com.jobhunter.contracts;
import jakarta.validation.constraints.*;
import java.util.List;
public record Preferences(
    @NotNull @Size(max=50) List<@NotBlank @Size(max=100) String> interestAreas,
    @NotNull @Size(max=50) List<@NotBlank @Size(max=100) String> excludedAreas,
    @NotNull @Size(max=50) List<@NotBlank @Size(max=100) String> locations,
    @NotNull @Size(max=10) List<@NotBlank @Size(max=50) String> workModes,
    @NotNull @Size(max=10) List<@NotBlank @Size(max=50) String> seniorities,
    @Min(0) @Max(100) int minimumScore,
    boolean automaticApplications) {}

