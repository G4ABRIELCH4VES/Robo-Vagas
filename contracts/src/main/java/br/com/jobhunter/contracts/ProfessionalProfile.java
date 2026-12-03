package br.com.jobhunter.contracts;
import jakarta.validation.constraints.*;
import java.util.List;
public record ProfessionalProfile(
    @NotBlank @Size(max=2000) String education,
    @NotNull @Size(max=100) List<@NotBlank @Size(max=100) String> skills,
    @NotNull @Size(max=100) List<@NotBlank @Size(max=500) String> qualities,
    @NotNull @Size(max=100) List<@NotBlank @Size(max=2000) String> experiences,
    @NotNull @Size(max=100) List<@NotBlank @Size(max=2000) String> projects,
    @NotNull @Size(max=100) List<@NotBlank @Size(max=500) String> certifications) {}

