package br.com.jobhunter.jobs.infrastructure;
import br.com.jobhunter.contracts.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
public final class JobIdentity {
    private JobIdentity() {}
    public static String canonicalUrl(String url) {
        URI u = URI.create(url).normalize();
        if (u.getHost() == null || u.getUserInfo() != null || !(u.getScheme().equalsIgnoreCase("https") || u.getScheme().equalsIgnoreCase("http")))
            throw new IllegalArgumentException("URL inválida");
        String query = u.getRawQuery();
        if (query != null) query = Arrays.stream(query.split("&"))
            .filter(p -> !p.toLowerCase(Locale.ROOT).matches("(utm_[^=]*|ref|source|fbclid|gclid)=.*")).sorted()
            .reduce((a,b) -> a + "&" + b).orElse("");
        String path = Optional.ofNullable(u.getRawPath()).orElse("").replaceAll("/+$", "");
        int port = u.getPort();
        String authority = u.getHost().toLowerCase(Locale.ROOT)
            + ((port < 0 || port == 443 && u.getScheme().equalsIgnoreCase("https") || port == 80 && u.getScheme().equalsIgnoreCase("http")) ? "" : ":" + port);
        return u.getScheme().toLowerCase(Locale.ROOT) + "://" + authority + path + (query == null || query.isEmpty() ? "" : "?" + query);
    }
    public static String fingerprint(Job j) {
        try {
            String value = Text.normalize(j.title()+"|"+j.company()+"|"+j.location()+"|"+j.description()).replaceAll("\\s+", " ");
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}

