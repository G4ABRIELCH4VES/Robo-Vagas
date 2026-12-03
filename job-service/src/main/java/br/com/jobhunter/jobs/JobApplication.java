package br.com.jobhunter.jobs;
import br.com.jobhunter.contracts.ApiErrors;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;

@SpringBootApplication
@Import(ApiErrors.class)

public class JobApplication {
    public static void main(String[] args) { SpringApplication.run(JobApplication.class, args); }
}

