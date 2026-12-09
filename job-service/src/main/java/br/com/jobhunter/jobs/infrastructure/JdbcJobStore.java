package br.com.jobhunter.jobs.infrastructure;
import br.com.jobhunter.contracts.*;
import br.com.jobhunter.jobs.domain.JobStore;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import java.util.*;
@Repository
public class JdbcJobStore implements JobStore {
    private final JdbcClient db;
    private final JsonDocuments json;
    public JdbcJobStore(JdbcClient db, ObjectMapper mapper) { this.db = db; this.json = new JsonDocuments(mapper); }
    public Saved save(Job j) {
        String url = JobIdentity.canonicalUrl(j.url()), fingerprint = JobIdentity.fingerprint(j);
        int inserted = db.sql("INSERT INTO jobs(id,source,external_id,canonical_url,fingerprint,document) VALUES(:id,:source,:external,:url,:fp,:doc) ON CONFLICT DO NOTHING")
            .param("id", j.id()).param("source", j.source()).param("external", j.externalId()).param("url", url)
            .param("fp", fingerprint).param("doc", json.write(j)).update();
        if (inserted == 1) return new Saved(j, true);
        Job existing = db.sql("SELECT document FROM jobs WHERE canonical_url=:url OR fingerprint=:fp OR (source=:source AND external_id=:external) ORDER BY created_at LIMIT 1")
            .param("url", url).param("fp", fingerprint).param("source", j.source()).param("external", j.externalId())
            .query((rs,n) -> json.read(rs.getString(1), Job.class)).single();
        return new Saved(existing, false);
    }
    public Optional<Job> find(UUID id) {
        return db.sql("SELECT document FROM jobs WHERE id=:id").param("id", id).query((rs,n) -> json.read(rs.getString(1), Job.class)).optional();
    }
    public List<Job> list(String source) {
        return db.sql("SELECT document FROM jobs WHERE source<>'demo' AND (:source IS NULL OR source=:source) ORDER BY created_at DESC,id LIMIT 1000")
            .param("source",source,java.sql.Types.VARCHAR)
            .query((rs,n) -> json.read(rs.getString(1), Job.class)).list();
    }
}

