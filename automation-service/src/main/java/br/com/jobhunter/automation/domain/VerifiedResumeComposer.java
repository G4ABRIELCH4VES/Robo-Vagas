package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.*;
import org.springframework.stereotype.Component;
import java.time.Instant;
import java.util.*;
@Component
public class VerifiedResumeComposer implements ResumeComposer {
    public ResumeDocument compose(Candidate c, Analysis a) {
        String text = a.job().title()+" "+a.job().description()+" "+String.join(" ",a.job().requirements());
        var skills = c.profile().skills().stream().filter(s -> Text.containsTerm(text,s)).toList();
        if (skills.isEmpty()) skills = c.profile().skills();
        var p = c.profile();
        var resume = new ResumeDocument(UUID.randomUUID(), c.id(), a.job().id(), c.name(), c.email(),
            c.phone(),c.city(),"Candidatura: "+a.job().title()+" | "+a.job().company(),p.education(),
            List.copyOf(skills),List.copyOf(p.qualities()),List.copyOf(p.experiences()),List.copyOf(p.projects()),
            List.copyOf(p.certifications()),Instant.now());
        verify(c,resume);
        return resume;
    }
    public static void verify(Candidate c, ResumeDocument r) {
        var p = c.profile();
        if (!r.candidateId().equals(c.id()) || !r.name().equals(c.name()) || !r.email().equals(c.email())
            || !r.phone().equals(c.phone()) || !r.city().equals(c.city()) || !r.education().equals(p.education())
            || !p.skills().containsAll(r.skills()) || !p.qualities().containsAll(r.qualities())
            || !p.experiences().containsAll(r.experiences()) || !p.projects().containsAll(r.projects())
            || !p.certifications().containsAll(r.certifications()))
            throw new IllegalArgumentException("Currículo contém informações ausentes do perfil.");
    }
}

