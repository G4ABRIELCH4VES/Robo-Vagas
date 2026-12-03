package br.com.jobhunter.contracts;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Pattern;
public final class Text {
    private Text() {}
    public static String normalize(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT).strip();
    }
    public static boolean containsTerm(String text, String term) {
        String normalized = normalize(term);
        return !normalized.isBlank() && Pattern.compile("(?<![\\p{L}\\p{N}])" + Pattern.quote(normalized)
            + "(?![\\p{L}\\p{N}])").matcher(normalize(text)).find();
    }
}

