package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.*;
import br.com.jobhunter.jobs.domain.JobProvider;
import org.jsoup.nodes.*;
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.*;

/** Template Method: bounded collection, pagination and session lifecycle are shared. */
public abstract class SeleniumJobProvider implements JobProvider {
    protected record Card(String id, String title, String company, String location, String url) {}
    private final SeleniumBrowser browser;
    private final int maxJobs, maxPages, timeoutSeconds;
    protected SeleniumJobProvider(SeleniumBrowser browser, int maxJobs, int maxPages, int timeoutSeconds) {
        if (maxJobs < 1 || maxJobs > 25 || maxPages < 1 || maxPages > 5 || timeoutSeconds < 15 || timeoutSeconds > 120)
            throw new IllegalArgumentException("Limites inválidos para a coleta Selenium.");
        this.browser=browser; this.maxJobs=maxJobs; this.maxPages=maxPages; this.timeoutSeconds=timeoutSeconds;
    }
    protected abstract String searchUrl(JobSearch search, int page);
    protected abstract String cardSelector();
    protected abstract List<Card> cards(Document page);
    protected abstract String descriptionSelector();
    protected abstract Job detail(Card card, Document page);

    public List<Job> collect(JobSearch search) {
        if (search == null || search.keywords() == null || search.keywords().isBlank())
            throw new IllegalArgumentException("Informe cargos ou palavras-chave para a coleta.");
        Map<String,Job> jobs=new LinkedHashMap<>();
        Set<String> seen=new HashSet<>();
        Instant deadline=Instant.now().plusSeconds(timeoutSeconds);
        try (var session=browser.open()) {
            for(int page=0; page<maxPages && jobs.size()<maxJobs && Instant.now().isBefore(deadline); page++) {
                Document listing=session.visit(searchUrl(search,page),cardSelector());
                var cards=cards(listing);
                if(cards.isEmpty()) {
                    if(SeleniumBrowser.noResults(listing)) break;
                    throw new DependencyException(name()+": a listagem mudou ou não contém vagas legíveis.",null);
                }
                int fresh=0;
                for(Card card:cards) {
                    if(jobs.size()>=maxJobs || Instant.now().isAfter(deadline)) break;
                    if(!seen.add(card.id())) continue;
                    fresh++;
                    Document posting=session.visit(card.url(),descriptionSelector());
                    Job job=detail(card,posting);
                    if(job.description().isBlank()) throw new DependencyException(name()+": a descrição completa da vaga não está disponível.",null);
                    jobs.put(card.id(),job);
                }
                if(fresh==0) break;
            }
        }
        if(jobs.isEmpty() && Instant.now().isAfter(deadline))
            throw new DependencyException(name()+": tempo de coleta excedido. Tente uma busca mais específica.",null);
        return List.copyOf(jobs.values());
    }
    protected static String encode(String value) { return URLEncoder.encode(value,StandardCharsets.UTF_8); }
    protected static String text(Element root,String selector) {
        Element node=root.selectFirst(selector);
        return node==null?"":node.text().strip();
    }
    protected static String limited(String value,int max) { return value.length()>max?value.substring(0,max):value; }
    protected static boolean platformUrl(String url,String domain) {
        try {
            URI uri=URI.create(url);
            return "https".equals(uri.getScheme()) && uri.getUserInfo()==null && uri.getPort()==-1
                && (uri.getHost().equals(domain) || uri.getHost().endsWith("."+domain));
        } catch(RuntimeException e) { return false; }
    }
    protected static String seniority(String value) {
        String v=Text.normalize(value);
        if(v.matches(".*(internship|intern|estagio|estagiario).*")) return "ESTAGIO";
        if(v.matches(".*(director|executive|diretor|lideranca|lead).*")) return "LEAD";
        if(v.matches(".*(senior|sr\\.).*")) return "SENIOR";
        if(v.matches(".*(associate|mid.level|pleno).*")) return "PLENO";
        if(v.matches(".*(entry.level|junior|jr\\.).*")) return "JUNIOR";
        return "UNSPECIFIED";
    }
    protected static String mode(String value) {
        String v=Text.normalize(value);
        if(v.matches(".*(hybrid|hibrid[oa]).*")) return "HYBRID";
        if(v.matches(".*(remote|remot[oa]|home office|telecommut).*")) return "REMOTE";
        if(v.matches(".*(on.site|onsite|presencial).*")) return "ONSITE";
        return "UNSPECIFIED";
    }
}
