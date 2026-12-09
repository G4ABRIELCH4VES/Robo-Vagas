package br.com.jobhunter.contracts;

import jakarta.validation.constraints.*;
import java.util.List;
import java.util.stream.Stream;

/** Public search criteria only: personal contact information never goes to a job site. */
public record JobSearch(
    @NotBlank @Size(max=12000) String keywords,
    @NotBlank @Size(max=200) String location,
    @NotNull @Size(max=10) List<@NotBlank @Size(max=50) String> workModes,
    @NotNull @Size(max=10) List<@NotBlank @Size(max=50) String> seniorities) {
    public static JobSearch from(Candidate candidate) {
        var p = candidate.preferences();
        String roles = alternatives(p.desiredRoles());
        String words = alternatives(p.desiredKeywords());
        String query = Stream.of(roles, words).filter(s -> !s.isBlank()).collect(java.util.stream.Collectors.joining(" AND "));
        if (query.isBlank()) query = alternatives(candidate.profile().skills());
        if (query.isBlank()) throw new IllegalArgumentException("Informe cargos, palavras-chave ou habilidades no perfil antes de buscar vagas.");
        String location = p.locations().isEmpty() ? candidate.city() : p.locations().getFirst();
        return new JobSearch(query, location, p.workModes(), p.seniorities());
    }
    private static String alternatives(List<String> values) {
        String terms = values.stream().map(s -> "\"" + s.replace("\"", " ").strip() + "\"")
            .collect(java.util.stream.Collectors.joining(" OR "));
        return values.size() > 1 ? "(" + terms + ")" : terms;
    }
}
