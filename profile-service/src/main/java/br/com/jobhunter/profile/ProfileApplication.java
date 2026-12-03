package br.com.jobhunter.profile;
import br.com.jobhunter.contracts.ApiErrors;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;

@SpringBootApplication
@Import(ApiErrors.class)

public class ProfileApplication {
    public static void main(String[] args) { SpringApplication.run(ProfileApplication.class, args); }
}

