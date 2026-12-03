package br.com.jobhunter.contracts;
import java.util.UUID;
public record Candidate(UUID id, String name, String email, String phone, String city,
                        ProfessionalProfile profile, Preferences preferences) {
    public static Candidate from(UUID id, CandidateInput input) {
        return new Candidate(id, input.name().strip(), input.email().strip().toLowerCase(java.util.Locale.ROOT),
            input.phone().strip(), input.city().strip(), input.profile(), input.preferences());
    }
}

