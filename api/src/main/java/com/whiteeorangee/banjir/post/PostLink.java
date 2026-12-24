package com.whiteeorangee.banjir.post;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;

/** A link to a public post. Only known sites are accepted, and the server never opens the link. */
record PostLink(String url, String platform) {

    private static final Map<String, String> SITES = Map.ofEntries(
            Map.entry("instagram.com", "instagram"),
            Map.entry("tiktok.com", "tiktok"),
            Map.entry("x.com", "x"),
            Map.entry("twitter.com", "x"),
            Map.entry("facebook.com", "facebook"),
            Map.entry("threads.net", "threads"),
            Map.entry("threads.com", "threads"),
            Map.entry("youtube.com", "youtube"),
            Map.entry("youtu.be", "youtube"),
            Map.entry("detik.com", "news"),
            Map.entry("kompas.com", "news"),
            Map.entry("tempo.co", "news"),
            Map.entry("antaranews.com", "news"),
            Map.entry("cnnindonesia.com", "news"),
            Map.entry("tribunnews.com", "news"),
            Map.entry("liputan6.com", "news"),
            Map.entry("beritajakarta.id", "news"));

    /** Tracking parts are removed, so the same post cannot be sent twice under different links. */
    static Optional<PostLink> parse(String text) {
        URI uri;
        try {
            uri = new URI(text.strip());
        } catch (URISyntaxException e) {
            return Optional.empty();
        }
        String path = uri.getPath();
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getPort() != -1
                || path == null
                || path.length() < 2) {
            return Optional.empty();
        }
        String host = uri.getHost().toLowerCase(Locale.ROOT).replaceFirst("^(www|m|mobile)\\.", "");
        String platform = SITES.entrySet().stream()
                .filter(s -> host.equals(s.getKey()) || host.endsWith("." + s.getKey()))
                .map(Map.Entry::getValue)
                .findFirst()
                .orElse(null);
        if (platform == null) {
            return Optional.empty();
        }
        String clean = "https://" + host + uri.getRawPath().replaceFirst("/+$", "");
        String keep = platform.equals("youtube") ? "v" : platform.equals("facebook") ? "v|story_fbid|fbid|id" : null;
        if (keep != null && uri.getRawQuery() != null) {
            StringBuilder query = new StringBuilder();
            for (String part : uri.getRawQuery().split("&")) {
                if (part.matches("(" + keep + ")=[\\w.%-]+")) {
                    query.append(query.isEmpty() ? '?' : '&').append(part);
                }
            }
            clean += query;
        }
        return clean.length() > 500 ? Optional.empty() : Optional.of(new PostLink(clean, platform));
    }
}
