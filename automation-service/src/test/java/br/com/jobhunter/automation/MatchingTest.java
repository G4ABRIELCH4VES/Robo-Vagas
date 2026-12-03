package br.com.jobhunter.automation;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.automation.domain.*;
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.assertj.core.api.Assertions.*;
class MatchingTest {
    final RuleBasedMatching matching=new RuleBasedMatching();
    static Candidate candidate(List<String> skills,List<String> exclusions,int minimum) {
        return new Candidate(UUID.randomUUID(),"João","joao@example.com","11900000000","São Paulo",
            new ProfessionalProfile("Sistemas",skills,List.of("Organização"),List.of("Experiência verificada"),List.of(),List.of()),
            new Preferences(List.of(),exclusions,List.of(),List.of("REMOTE"),List.of(),minimum,false));
    }
    static Job job(String area,List<String> requirements) {
        return Job.from("manual",new JobInput("1","Backend Java","Empresa","Java Spring",requirements,"Brasil","REMOTE","PLENO","https://example.com/job/1",area));
    }
    @Test void excludedAreaWinsEvenWithPerfectSkills() {
        var analysis=matching.analyze(candidate(List.of("Java"),List.of("QA"),0),job("QA",List.of("Java")));
        assertThat(analysis.selected()).isFalse();
        assertThat(analysis.reason()).contains("excluída");
    }
    @Test void missingRequirementReducesScoreWithoutAutomaticRejection() {
        var a=matching.analyze(candidate(List.of("Java","Spring"),List.of(),60),job("Backend",List.of("Java","Spring","AWS")));
        assertThat(a.score()).isEqualTo(67);
        assertThat(a.selected()).isTrue();
        assertThat(a.missingRequirements()).containsExactly("AWS");
    }
    @Test void respectsMinimumAndDoesNotConfuseJavaWithJavaScript() {
        assertThat(matching.analyze(candidate(List.of("JavaScript"),List.of(),50),job("Backend",List.of("Java"))).selected()).isFalse();
        assertThat(Text.containsTerm("JavaScript e testes","Java")).isFalse();
        assertThat(Text.containsTerm("Java, Spring e C++","C++")).isTrue();
    }
    @Test void missingStructuredRequirementsUsesTransparentFallback() {
        var a=matching.analyze(candidate(List.of("Java","Docker"),List.of(),40),job("Backend",List.of()));
        assertThat(a.score()).isEqualTo(50);
        assertThat(a.reason()).contains("indisponíveis");
    }
    @Test void resumeOnlyIncludesProvidedData() {
        var c=candidate(List.of("Java","Spring"),List.of(),60);
        var a=matching.analyze(c,job("Backend",List.of("Java","AWS")));
        var r=new VerifiedResumeComposer().compose(c,a);
        assertThat(r.skills()).containsExactly("Java","Spring");
        assertThat(r.skills()).doesNotContain("AWS");
        assertThat(r.experiences()).containsExactlyElementsOf(c.profile().experiences());
        VerifiedResumeComposer.verify(c,r);
        var forged=new ResumeDocument(r.id(),r.candidateId(),r.jobId(),r.name(),r.email(),r.phone(),r.city(),r.targetTitle(),r.education(),
            List.of("AWS"),r.qualities(),r.experiences(),r.projects(),r.certifications(),r.createdAt());
        assertThatThrownBy(()->VerifiedResumeComposer.verify(c,forged)).isInstanceOf(IllegalArgumentException.class);
    }
    @Test void terminalApplicationStatusesCannotChange() {
        assertThatThrownBy(()->ApplicationStatus.HIRED.requireTransition(ApplicationStatus.SENT)).isInstanceOf(ConflictException.class);
        assertThatThrownBy(()->ApplicationStatus.AWAITING_ACTION.requireTransition(ApplicationStatus.HIRED)).isInstanceOf(ConflictException.class);
        ApplicationStatus.SENT.requireTransition(ApplicationStatus.INTERVIEW);
    }
}

