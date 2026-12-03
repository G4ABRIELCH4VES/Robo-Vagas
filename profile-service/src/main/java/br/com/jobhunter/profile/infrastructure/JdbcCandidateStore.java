package br.com.jobhunter.profile.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.profile.domain.CandidateStore;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import java.util.*;
@Repository
public class JdbcCandidateStore implements CandidateStore {
    private final JdbcClient db;
    private final JsonDocuments json;
    public JdbcCandidateStore(JdbcClient db, ObjectMapper mapper) { this.db = db; this.json = new JsonDocuments(mapper); }
    public Candidate save(Candidate c) {
        db.sql("INSERT INTO candidates(id,email,document) VALUES (:id,:email,:doc) ON CONFLICT(id) DO UPDATE SET email=excluded.email,document=excluded.document")
            .param("id", c.id()).param("email", c.email()).param("doc", json.write(c)).update();
        return c;
    }
    public Optional<Candidate> find(UUID id) {
        return db.sql("SELECT document FROM candidates WHERE id=:id").param("id", id)
            .query((rs, n) -> json.read(rs.getString(1), Candidate.class)).optional();
    }
    public List<Candidate> list() {
        return db.sql("SELECT document FROM candidates ORDER BY created_at DESC LIMIT 100")
            .query((rs, n) -> json.read(rs.getString(1), Candidate.class)).list();
    }
}

