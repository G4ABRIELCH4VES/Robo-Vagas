package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.*;
import org.jsoup.nodes.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import java.util.*;
import java.util.regex.Pattern;

@Component
public class LinkedInJobProvider extends SeleniumJobProvider {
    private static final Pattern ID=Pattern.compile("(?:-|/)(\\d+)(?:[/?#]|$)");
    public LinkedInJobProvider(SeleniumBrowser browser,@Value("${scraping.max-jobs}") int maxJobs,
            @Value("${scraping.max-pages}") int maxPages,@Value("${scraping.collection-timeout-seconds}") int timeout) {
        super(browser,maxJobs,maxPages,timeout);
    }
    public String name() { return "linkedin"; }
    protected String searchUrl(JobSearch search,int page) {
        String url="https://www.linkedin.com/jobs/search/?keywords="+encode(search.keywords())+"&location="+encode(search.location())+"&start="+(page*25);
        var modes=search.workModes().stream().map(m->Map.of("ONSITE","1","REMOTE","2","HYBRID","3").get(m)).filter(Objects::nonNull).toList();
        if(!modes.isEmpty()) url+="&f_WT="+String.join(",",modes);
        return url;
    }
    protected String cardSelector() { return ".base-search-card, .job-search-card, .jobs-search-results__list"; }
    protected String descriptionSelector() { return ".show-more-less-html__markup, .description__text"; }
    protected List<Card> cards(Document page) {
        List<Card> cards=new ArrayList<>();
        for(Element item:page.select(".base-search-card, .job-search-card")) {
            Element link=item.selectFirst("a.base-card__full-link, a[href*='/jobs/view/']");
            if(link==null) continue;
            String url=link.absUrl("href");
            if(!platformUrl(url,"linkedin.com")) continue;
            var id=ID.matcher(url); if(!id.find()) continue;
            String title=text(item,".base-search-card__title, h3"), company=text(item,".base-search-card__subtitle, h4");
            if(title.isBlank()||company.isBlank()) continue;
            cards.add(new Card(id.group(1),limited(title,250),limited(company,200),text(item,".job-search-card__location"),"https://www.linkedin.com/jobs/view/"+id.group(1)+"/"));
        }
        return cards;
    }
    protected Job detail(Card card,Document page) {
        String location=text(page,".topcard__flavor--bullet");
        if(location.isBlank()) location=card.location();
        String level="";
        for(Element criterion:page.select(".description__job-criteria-item")) {
            String label=Text.normalize(text(criterion,".description__job-criteria-subheader"));
            if(label.contains("seniority")||label.contains("experiencia")) level=text(criterion,".description__job-criteria-text");
        }
        return Job.from(name(),new JobInput(card.id(),card.title(),card.company(),limited(text(page,descriptionSelector()),30000),List.of(),
            limited(location.isBlank()?"Não informada":location,200),mode(location+" "+text(page,".topcard__workplace-type")),
            seniority(level.isBlank()?card.title():level),card.url(),"Outros"));
    }
}
