package br.com.jobhunter.automation;
import br.com.jobhunter.contracts.*;
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.assertj.core.api.Assertions.*;

class JobSearchTest {
    @Test void combinesAlternativeRolesAndKeywordsWithoutSendingPersonalContactData() {
        var c=MatchingTest.candidate(List.of("SQL"),List.of(),60);
        var p=new Preferences(List.of(),List.of(),List.of("Curitiba","São Paulo"),List.of("HYBRID"),List.of("PLENO"),60,false,
            List.of("Analista de dados","Analista de negócios"),List.of("SQL","Excel"));
        var candidate=new Candidate(c.id(),c.name(),c.email(),c.phone(),c.city(),c.profile(),p);
        var search=JobSearch.from(candidate);
        assertThat(search.keywords()).isEqualTo("(\"Analista de dados\" OR \"Analista de negócios\") AND (\"SQL\" OR \"Excel\")");
        assertThat(search.location()).isEqualTo("Curitiba");
        assertThat(search.workModes()).containsExactly("HYBRID");
        assertThat(search.toString()).doesNotContain(c.name(),c.email(),c.phone());
    }
    @Test void fallsBackToSkillsAndCityWhenNoSearchFiltersWereSaved() {
        var c=MatchingTest.candidate(List.of("Java","Python"),List.of(),60);
        var search=JobSearch.from(c);
        assertThat(search.keywords()).isEqualTo("(\"Java\" OR \"Python\")");
        assertThat(search.location()).isEqualTo(c.city());
        assertThatThrownBy(()->JobSearch.from(MatchingTest.candidate(List.of(),List.of(),60)))
            .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("Informe cargos");
    }
}
