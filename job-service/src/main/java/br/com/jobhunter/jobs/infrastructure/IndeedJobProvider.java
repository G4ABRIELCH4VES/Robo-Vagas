package br.com.jobhunter.jobs.infrastructure;

import br.com.jobhunter.contracts.*;
import org.jsoup.nodes.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import java.util.*;
import java.util.regex.Pattern;

@Component
public class IndeedJobProvider extends SeleniumJobProvider {
    private static final Pattern ID=Pattern.compile("(?:[?&]jk=)([a-zA-Z0-9]+)");
    public IndeedJobProvider(SeleniumBrowser browser,@Value("${scraping.max-jobs}") int maxJobs,
            @Value("${scraping.max-pages}") int maxPages,@Value("${scraping.collection-timeout-seconds}") int timeout) {
        super(browser,maxJobs,maxPages,timeout);
    }
    public String name() { return "indeed"; }
    protected String searchUrl(JobSearch search,int page) {
        return "https://br.indeed.com/jobs?q="+encode(search.keywords())+"&l="+encode(search.location())+"&start="+(page*10);
    }
    protected String cardSelector() { return ".job_seen_beacon, .cardOutline, .jobsearch-ResultsList"; }
    protected String descriptionSelector() { return "#jobDescriptionText, [data-testid=jobsearch-JobComponent-description]"; }
    protected List<Card> cards(Document page) {
        List<Card> cards=new ArrayList<>();
        for(Element item:page.select(".job_seen_beacon, .cardOutline")) {
            Element link=item.selectFirst("a.jcs-JobTitle, .jobTitle a, a[data-jk]");
            if(link==null) continue;
            String url=link.absUrl("href"), id=link.attr("data-jk");
            if(!platformUrl(url,"indeed.com")) continue;
            if(id.isBlank()) { var match=ID.matcher(url); if(match.find()) id=match.group(1); }
            if(!id.matches("[a-zA-Z0-9]{1,200}")) continue;
            String title=text(item,".jobTitle span[title], .jobTitle, a.jcs-JobTitle");
            String company=text(item,"[data-testid=company-name], .companyName");
            if(title.isBlank()||company.isBlank()) continue;
            cards.add(new Card(id,limited(title,250),limited(company,200),text(item,"[data-testid=text-location], [data-testid=job-location], .companyLocation"),"https://br.indeed.com/viewjob?jk="+id));
        }
        return cards;
    }
    protected Job detail(Card card,Document page) {
        String location=text(page,"[data-testid=job-location], [data-testid=inlineHeader-companyLocation]");
        if(location.isBlank()) location=card.location();
        return Job.from(name(),new JobInput(card.id(),card.title(),card.company(),limited(text(page,descriptionSelector()),30000),List.of(),
            limited(location.isBlank()?"Não informada":location,200),mode(location+" "+text(page,"[data-testid=jobDetails-workplaceType]")),
            seniority(card.title()),card.url(),"Outros"));
    }
}
