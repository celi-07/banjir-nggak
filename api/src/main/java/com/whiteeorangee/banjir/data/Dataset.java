package com.whiteeorangee.banjir.data;

import java.time.LocalDate;
import java.util.List;
import tools.jackson.databind.JsonNode;

/** The shape of dataset.json.gz, written by pipeline/build.py. */
public record Dataset(
        LocalDate updated,
        LocalDate newsUntil,
        List<Integer> years,
        List<Area> areas,
        List<Report> reports,
        List<JsonNode> news) {

    /** kind is "kelurahan" (Jakarta, official events) or "regency" (everywhere else, days with a flood in the news). */
    public record Area(
            String kind,
            String name,
            String district,
            String city,
            double lat,
            double lon,
            List<Integer> years,
            double perYear,
            int level,
            String riskPlace,
            Risk risk,
            int[][][] rings) {}

    /** One value for each of the rain bands in RISK_BANDS_MM. A chance is null where such rain is too rare to judge. */
    public record Risk(List<Double> chance, List<Double> days, HighTide highTide) {}

    /** Dry days on which the sea is unusually high. Null away from the sea. */
    public record HighTide(double chance, double days) {}

    public record Report(
            String id,
            LocalDate date,
            double lat,
            double lon,
            int area,
            Integer depth,
            String source,
            String photo,
            String link) {}

    /** Matches BANDS in ml/risk.py. */
    public static final List<Integer> RISK_BANDS_MM = List.of(0, 5, 20, 50);
}
