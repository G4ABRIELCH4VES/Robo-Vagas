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
    boolean automaticApplications,
    @NotNull @Size(max=50) List<@NotBlank @Size(max=100) String> desiredRoles,
    @NotNull @Size(max=50) List<@NotBlank @Size(max=100) String> desiredKeywords) {
    public Preferences {
        // Profiles saved before these filters existed retain unrestricted searches.
        desiredRoles = desiredRoles == null ? List.of() : List.copyOf(desiredRoles);
        desiredKeywords = desiredKeywords == null ? List.of() : List.copyOf(desiredKeywords);
    }
    public Preferences(List<String> interestAreas, List<String> excludedAreas, List<String> locations,
                       List<String> workModes, List<String> seniorities, int minimumScore, boolean automaticApplications) {
        this(interestAreas,excludedAreas,locations,workModes,seniorities,minimumScore,automaticApplications,List.of(),List.of());
    }
}

