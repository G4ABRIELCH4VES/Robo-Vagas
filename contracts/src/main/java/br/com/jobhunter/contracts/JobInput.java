package br.com.jobhunter.contracts;
import jakarta.validation.constraints.*;
import java.util.List;
public record JobInput(
    @NotBlank @Size(max=200) String externalId,
    @NotBlank @Size(max=250) String title,
    @NotBlank @Size(max=200) String company,
    @NotBlank @Size(max=30000) String description,
    @NotNull @Size(max=100) List<@NotBlank @Size(max=200) String> requirements,
    @NotBlank @Size(max=200) String location,
    @NotBlank @Pattern(regexp="REMOTE|HYBRID|ONSITE|UNSPECIFIED") String workMode,
    @NotBlank @Size(max=50) String seniority,
    @NotBlank @Size(max=2000) @Pattern(regexp="https?://[^\\s]+") String url,
    @NotBlank @Size(max=100) String area) {}

