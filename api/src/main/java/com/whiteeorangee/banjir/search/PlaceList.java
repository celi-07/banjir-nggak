package com.whiteeorangee.banjir.search;

import com.whiteeorangee.banjir.AppProperties;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.zip.GZIPInputStream;
import org.springframework.stereotype.Component;

/** Housing estates and landmarks from pipeline/places.py. Small enough to keep in memory, so it can answer while someone types. */
@Component
class PlaceList {

    record Known(String name, String area, double lat, double lon, int records, PlaceName words) {}

    private record Scored(Known place, double score) {}

    private final List<Known> places = new ArrayList<>();

    PlaceList(AppProperties properties) throws IOException {
        try (var in = new BufferedReader(new InputStreamReader(
                new GZIPInputStream(Files.newInputStream(properties.dataFile("places.tsv.gz"))),
                StandardCharsets.UTF_8))) {
            for (String line = in.readLine(); line != null; line = in.readLine()) {
                String[] f = line.split("\t");
                String area = f[1].intern();
                places.add(new Known(
                        f[0],
                        area,
                        Double.parseDouble(f[2]),
                        Double.parseDouble(f[3]),
                        Integer.parseInt(f[4]),
                        PlaceName.of(f[0], area)));
            }
        }
    }

    List<Known> find(List<String> wanted, int limit) {
        if (wanted.isEmpty()) {
            return List.of();
        }
        List<Scored> found = new ArrayList<>();
        for (Known place : places) {
            int score = place.words().score(wanted);
            if (score != PlaceName.NO_MATCH) {
                // Many shops and schools that mention an estate mean that it is well known.
                found.add(new Scored(place, score + Math.log(place.records())));
            }
        }
        return found.stream()
                .sorted(Comparator.comparingDouble(Scored::score).reversed())
                .limit(limit)
                .map(Scored::place)
                .toList();
    }
}
