package br.com.jobhunter.automation;
import br.com.jobhunter.automation.domain.*;
import br.com.jobhunter.automation.infrastructure.PdfResumeRenderer;
import org.junit.jupiter.api.Test;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.text.PDFTextStripper;
import java.util.*;
import static org.assertj.core.api.Assertions.*;
class PdfTest {
    @Test void wrapsLongContentAndCreatesAdditionalPages() throws Exception {
        var c=MatchingTest.candidate(List.of("Java"),List.of(),0);
        var a=new RuleBasedMatching().analyze(c,MatchingTest.job("Backend",List.of("Java")));
        var r=new VerifiedResumeComposer().compose(c,a);
        var longResume=new ResumeDocument(r.id(),r.candidateId(),r.jobId(),r.name(),r.email(),r.phone(),r.city(),
            r.targetTitle(),r.education(),r.skills(),r.qualities(),
            Collections.nCopies(90,"Experiência em São Paulo: implementação de serviços com Java. ".repeat(4)),
            r.projects(),r.certifications(),r.createdAt());
        try(var pdf=Loader.loadPDF(new PdfResumeRenderer().render(longResume))) {
            assertThat(pdf.getNumberOfPages()).isGreaterThan(1);
            assertThat(new PDFTextStripper().getText(pdf)).contains("São Paulo","João");
        }
    }
}

