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
    private Candidate searching(Candidate c,List<String> roles,List<String> keywords) {
        var p=c.preferences();
        return new Candidate(c.id(),c.name(),c.email(),c.phone(),c.city(),c.profile(),
            new Preferences(p.interestAreas(),p.excludedAreas(),p.locations(),p.workModes(),p.seniorities(),p.minimumScore(),p.automaticApplications(),roles,keywords));
    }
    @Test void anyDesiredRoleCanMatchButOnlyInTheTitle() {
        var c=searching(candidate(List.of("Java"),List.of(),0),List.of("Vendedor","Backend"),List.of());
        assertThat(matching.analyze(c,job("Desenvolvimento",List.of("Java"))).selected()).isTrue();
        var frontend=Job.from("manual",new JobInput("2","Frontend","Empresa","Colaboração com backend Java",
            List.of("Java"),"Brasil","REMOTE","PLENO","https://example.com/job/2","Desenvolvimento"));
        var result=matching.analyze(c,frontend);
        assertThat(result.selected()).isFalse();
        assertThat(result.reason()).contains("cargos");
    }
    @Test void keywordsAreAlternativesAndMustAlsoMatchTheChosenRole() {
        var c=searching(candidate(List.of("Java"),List.of(),0),List.of("Backend"),List.of("Python","Java"));
        assertThat(matching.analyze(c,job("Desenvolvimento",List.of("Java"))).selected()).isTrue();
        var pythonOnly=searching(c,List.of("Backend"),List.of("Python"));
        var result=matching.analyze(pythonOnly,job("Desenvolvimento",List.of("Java")));
        assertThat(result.selected()).isFalse();
        assertThat(result.reason()).contains("palavras-chave");
        var otherRole=searching(c,List.of("Vendedor"),List.of("Java"));
        assertThat(matching.analyze(otherRole,job("Desenvolvimento",List.of("Java"))).selected()).isFalse();
    }
    @Test void arbitraryProfessionsAndKeywordsAreSupported() {
        var c=searching(candidate(List.of("Photoshop"),List.of(),60),List.of("Designer"),List.of("Photoshop"));
        var design=Job.from("manual",new JobInput("3","Designer gráfico","Empresa","Criação de peças visuais.",
            List.of("Photoshop"),"Brasil","REMOTE","PLENO","https://example.com/job/3","Design"));
        assertThat(matching.analyze(c,design).selected()).isTrue();
        assertThat(c.profile().skills()).containsExactly("Photoshop");
    }
    @Test void exclusionsStillWinOverDesiredRolesAndKeywords() {
        var c=searching(candidate(List.of("Java"),List.of("QA"),0),List.of("Backend"),List.of("Java"));
        var result=matching.analyze(c,job("QA",List.of("Java")));
        assertThat(result.selected()).isFalse();
        assertThat(result.reason()).contains("excluída");
    }
}

