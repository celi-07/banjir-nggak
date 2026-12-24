package com.whiteeorangee.banjir.place;

import java.time.LocalDate;
import java.util.List;

/** The answer for one address, one kelurahan or one regency. */
public record Place(Area area, Risk risk, Nearby nearby) {

    /** perYear is the number of floods to expect in a year. Recent years count more. rank compares places of the same kind. */
    public record Area(
            int id,
            String kind,
            String name,
            String district,
            String city,
            double lat,
            double lon,
            Level level,
            int total,
            double perYear,
            int rank,
            int areas,
            List<YearCount> years) {}

    public record YearCount(int year, int events) {}

    /** The risk covers a whole city or regency, so its name is shown with it. */
    public record Risk(String place, List<Band> bands, HighTide highTide) {}

    /** Dry days on which the sea is unusually high. Null away from the sea. */
    public record HighTide(double chance, double daysPerYear) {}

    public record Band(int fromMm, Double chance, double daysPerYear) {}

    /** radiusM is null when the answer covers a whole area. */
    public record Nearby(
            Integer radiusM,
            int floodDays,
            Integer deepestCm,
            int evidenceTotal,
            List<Evidence> evidence,
            int newsDays,
            List<News> news) {}

    public record Evidence(
            String id,
            String kind,
            LocalDate date,
            String source,
            Integer depthCm,
            Integer distanceM,
            double lat,
            double lon,
            String photo,
            String link) {}

    /** A flood from a news article, at the place the article named. */
    public record News(LocalDate date, String name) {}
}
