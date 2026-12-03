package br.com.jobhunter.contracts;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.web.server.ResponseStatusException;
@RestControllerAdvice
public class ApiErrors {
    @ExceptionHandler(NotFoundException.class)
    ProblemDetail missing(NotFoundException e) { return problem(404, e.getMessage()); }
    @ExceptionHandler({ConflictException.class, DataIntegrityViolationException.class})
    ProblemDetail conflict(Exception e) { return problem(409, e instanceof ConflictException ? e.getMessage() : "Registro duplicado ou em uso."); }
    @ExceptionHandler(DependencyException.class)
    ProblemDetail dependency(DependencyException e) { return problem(503, e.getMessage()); }
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ProblemDetail validation(MethodArgumentNotValidException e) {
        var p = problem(400, "Verifique os campos informados.");
        p.setProperty("errors", e.getBindingResult().getFieldErrors().stream()
            .map(f -> f.getField() + ": " + f.getDefaultMessage()).toList());
        return p;
    }
    @ExceptionHandler({IllegalArgumentException.class, MethodArgumentTypeMismatchException.class, HttpMessageNotReadableException.class})
    ProblemDetail invalid(Exception e) { return problem(400, "Dados inválidos: confira o formato e os valores enviados."); }
    @ExceptionHandler(ResponseStatusException.class)
    ProblemDetail status(ResponseStatusException e) { return problem(e.getStatusCode().value(), e.getReason()); }
    private ProblemDetail problem(int status, String detail) {
        return ProblemDetail.forStatusAndDetail(HttpStatusCode.valueOf(status), detail == null ? "Falha na operação." : detail);
    }
}

