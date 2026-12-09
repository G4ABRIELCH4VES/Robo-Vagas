package br.com.jobhunter.contracts;
import java.util.List;
public record JobCollection(String source, int collected, int inserted, int duplicates, List<Job> jobs) {}
