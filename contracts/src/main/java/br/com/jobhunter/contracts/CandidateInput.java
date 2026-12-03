package br.com.jobhunter.contracts;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
public record CandidateInput(
    @NotBlank @Size(max=150) String name,
    @NotBlank @Email @Size(max=254) String email,
    @NotBlank @Size(max=40) String phone,
    @NotBlank @Size(max=150) String city,
    @NotNull @Valid ProfessionalProfile profile,
    @NotNull @Valid Preferences preferences) {}

