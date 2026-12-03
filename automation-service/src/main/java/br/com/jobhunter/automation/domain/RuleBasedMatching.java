package br.com.jobhunter.automation.domain;
import br.com.jobhunter.contracts.*;
import org.springframework.stereotype.Component;
import java.time.Instant;
import java.util.*;
@Component
public class RuleBasedMatching implements MatchingStrategy {
    public Analysis analyze(Candidate c, Job j) {
        var p = c.preferences();
        String searchable = j.area()+" "+j.title();
        if (!j.active()) return discarded(c,j,"Vaga inativa.");
        if (p.excludedAreas().stream().anyMatch(a -> Text.containsTerm(searchable,a)))
            return discarded(c,j,"Área excluída pelo candidato.");
        if (!p.desiredRoles().isEmpty() && p.desiredRoles().stream().noneMatch(role -> Text.containsTerm(j.title(),role)))
            return discarded(c,j,"Título fora dos cargos ou tipos de vaga desejados.");
        String vacancyText = searchable+" "+j.description()+" "+String.join(" ",j.requirements());
        if (!p.desiredKeywords().isEmpty() && p.desiredKeywords().stream().noneMatch(keyword -> Text.containsTerm(vacancyText,keyword)))
            return discarded(c,j,"Vaga sem as palavras-chave desejadas.");
        if (!p.interestAreas().isEmpty() && p.interestAreas().stream().noneMatch(a -> Text.containsTerm(searchable+" "+j.description(),a)))
            return discarded(c,j,"Fora das áreas de interesse.");
        if (!p.workModes().isEmpty() && p.workModes().stream().noneMatch(m -> m.equalsIgnoreCase(j.workMode())))
            return discarded(c,j,"Modalidade fora das preferências.");
        if (!p.locations().isEmpty() && p.locations().stream().noneMatch(l -> Text.containsTerm(j.location(),l)))
            return discarded(c,j,"Localização fora das preferências.");
        if (!p.seniorities().isEmpty() && p.seniorities().stream().noneMatch(s -> s.equalsIgnoreCase(j.seniority())))
            return discarded(c,j,"Senioridade fora das preferências ou não informada.");
        List<String> required = j.requirements().isEmpty() ? c.profile().skills() : j.requirements();
        List<String> matched = new ArrayList<>(), missing = new ArrayList<>();
        for (String requirement : required) {
            boolean found = j.requirements().isEmpty()
                ? Text.containsTerm(j.title()+" "+j.description(), requirement)
                : c.profile().skills().stream().anyMatch(s -> Text.normalize(s).equals(Text.normalize(requirement)));
            (found ? matched : missing).add(requirement);
        }
        int score = required.isEmpty() ? 0 : (int)Math.round(100.0*matched.size()/required.size());
        boolean selected = score >= p.minimumScore();
        String reason = j.requirements().isEmpty()
            ? "Cobertura das habilidades cadastradas no texto da vaga; requisitos estruturados indisponíveis."
            : "Cobertura dos requisitos informados pela fonte; requisitos ausentes reduzem a pontuação.";
        return new Analysis(c.id(),j,score,List.copyOf(matched),List.copyOf(missing),selected?"SELECTED":"DISCARDED",reason,Instant.now());
    }
    private Analysis discarded(Candidate c, Job j, String reason) {
        return new Analysis(c.id(),j,0,List.of(),List.of(),"DISCARDED",reason,Instant.now());
    }
}

