package com.whiteeorangee.banjir.data;

import com.whiteeorangee.banjir.AppProperties;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.zip.GZIPInputStream;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import tools.jackson.databind.json.JsonMapper;

@Configuration
class DatasetConfig {

    /** Reads the file, stores it if it is new, and keeps only the borders in memory. */
    @Bean
    Borders borders(AppProperties properties, JsonMapper json, DatasetStore store) throws IOException {
        Path file = properties.dataFile("dataset.json.gz");
        if (!Files.exists(file)) {
            throw new IllegalStateException(
                    "No dataset at " + file.toAbsolutePath() + ". Run pipeline/build.py or set DATA_DIR.");
        }
        byte[] bytes = Files.readAllBytes(file);
        Dataset dataset;
        try (var in = new GZIPInputStream(new ByteArrayInputStream(bytes))) {
            dataset = json.readValue(in, Dataset.class);
        }
        store.replaceIfNew(sha256(bytes), dataset);
        return new Borders(dataset);
    }

    private static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
