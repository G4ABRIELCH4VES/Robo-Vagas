package br.com.jobhunter.jobs.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.jobs.domain.JobProvider;
import org.springframework.stereotype.Component;
import java.util.List;
@Component
public class DemoJobProvider implements JobProvider {
    public String name() { return "demo"; }
    public List<Job> collect() {
        return List.of(
            job("java-01","Desenvolvedor Java Backend","Aurora • demonstração","Java, Spring e PostgreSQL para APIs de produtos digitais.",List.of("Java","Spring","PostgreSQL"),"Backend","PLENO"),
            job("java-02","Engenheiro de Software Java","Órbita • demonstração","Microsserviços com Java, Spring, Docker e AWS.",List.of("Java","Spring","Docker","AWS"),"Backend","SENIOR"),
            job("qa-01","Analista QA Java","Vértice • demonstração","Automação de testes de qualidade com Java e Selenium.",List.of("Java","Selenium"),"QA","PLENO"),
            job("web-01","Desenvolvedor Frontend","Horizonte • demonstração","Interfaces acessíveis com JavaScript, HTML e CSS.",List.of("JavaScript","HTML","CSS"),"Frontend","JUNIOR")
        );
    }
    private Job job(String id, String title, String company, String description, List<String> requirements, String area, String seniority) {
        return Job.from(name(), new JobInput(id,title,company,description,requirements,"Brasil","REMOTE",seniority,"https://example.com/demo/"+id,area));
    }
}

