package br.com.jobhunter.automation;
import br.com.jobhunter.contracts.ApiErrors;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;
import org.springframework.scheduling.annotation.EnableScheduling;
@SpringBootApplication
@Import(ApiErrors.class)
@EnableScheduling
public class AutomationApplication {
    public static void main(String[] args) { SpringApplication.run(AutomationApplication.class, args); }
}

