package com.whiteeorangee.banjir;

import java.nio.file.Path;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

/** dataDir is text on purpose: Spring refuses to turn a path that starts with ".." into a Path in a running server. */
@ConfigurationProperties("app")
public record AppProperties(
        String dataDir,
        List<String> allowedOrigins,
        String adminToken,
        String geocoderUrl,
        String photonUrl,
        String visitorHeader,
        boolean postsOpen) {

    public Path dataFile(String name) {
        return Path.of(dataDir, name);
    }
}
