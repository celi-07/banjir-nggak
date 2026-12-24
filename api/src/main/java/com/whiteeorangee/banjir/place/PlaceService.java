package com.whiteeorangee.banjir.place;

import com.whiteeorangee.banjir.data.Borders;
import com.whiteeorangee.banjir.place.Place.Evidence;
import com.whiteeorangee.banjir.place.Place.YearCount;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.OptionalInt;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;

@Service
public class PlaceService {

    static final int RADIUS_M = 500;
    private static final int MAX_EVIDENCE = 24;
    private static final int MAX_NEWS = 10;
    /** Articles that only name a large area say nothing about one street. */
    private static final int LARGEST_NAMED_PLACE_M = 2_500;

    private static final double METRES_PER_DEGREE = 111_320;

    private static final String REPORTS =
            """
            SELECT id, 'REPORT' AS kind, flooded_on, source, depth_cm, lat, lon, photo_url, link_url FROM report
            """;
    private static final String POSTS =
            """
            SELECT CAST(id AS VARCHAR(40)) AS id, 'POST' AS kind, flooded_on, platform AS source, NULL AS depth_cm, lat, lon,
                   NULL AS photo_url, url AS link_url
            FROM post WHERE status = 'APPROVED'
            """;
    private static final String IN_BOX = "lat BETWEEN :south AND :north AND lon BETWEEN :west AND :east";

    private final JdbcClient db;
    private final Borders borders;

    PlaceService(JdbcClient db, Borders borders) {
        this.db = db;
        this.borders = borders;
    }

    public Optional<Place> at(double lat, double lon) {
        OptionalInt id = borders.areaAt(lat, lon);
        if (id.isEmpty()) {
            return Optional.empty();
        }
        double dLat = RADIUS_M / METRES_PER_DEGREE, dLon = dLat / Math.cos(Math.toRadians(lat));
        List<Evidence> found = new ArrayList<>();
        for (String sql : List.of(REPORTS + "WHERE " + IN_BOX, POSTS + "AND " + IN_BOX)) {
            found.addAll(db.sql(sql)
                    .param("south", lat - dLat)
                    .param("north", lat + dLat)
                    .param("west", lon - dLon)
                    .param("east", lon + dLon)
                    .query((rs, n) -> evidence(rs, metres(lat, lon, rs.getDouble("lat"), rs.getDouble("lon"))))
                    .list());
        }
        found.removeIf(e -> e.distanceM() > RADIUS_M);
        return Optional.of(
                new Place(describe(id.getAsInt()), risk(id.getAsInt()), nearby(RADIUS_M, found, newsAround(lat, lon))));
    }

    public Optional<Place> area(int id) {
        if (db.sql("SELECT COUNT(*) FROM area WHERE id = :id")
                        .param("id", id)
                        .query(Integer.class)
                        .single()
                == 0) {
            return Optional.empty();
        }
        List<Evidence> found = new ArrayList<>(db.sql(REPORTS + "WHERE area_id = :id")
                .param("id", id)
                .query((rs, n) -> evidence(rs, null))
                .list());
        db.sql(POSTS).query((rs, n) -> evidence(rs, null)).list().stream()
                .filter(p -> borders.areaAt(p.lat(), p.lon()).orElse(-1) == id)
                .forEach(found::add);
        return Optional.of(new Place(describe(id), risk(id), nearby(null, found, newsIn(id))));
    }

    /** Floods at named places that reach the search circle. */
    private List<Place.News> newsAround(double lat, double lon) {
        double dLat = (RADIUS_M + LARGEST_NAMED_PLACE_M) / METRES_PER_DEGREE,
                dLon = dLat / Math.cos(Math.toRadians(lat));
        List<Place.News> found = new ArrayList<>();
        db.sql("SELECT * FROM news WHERE radius_m <= :largest AND " + IN_BOX)
                .param("largest", LARGEST_NAMED_PLACE_M)
                .param("south", lat - dLat)
                .param("north", lat + dLat)
                .param("west", lon - dLon)
                .param("east", lon + dLon)
                .query(rs -> {
                    if (metres(lat, lon, rs.getDouble("lat"), rs.getDouble("lon"))
                            <= rs.getInt("radius_m") + RADIUS_M) {
                        found.add(new Place.News(rs.getObject("flooded_on", LocalDate.class), rs.getString("name")));
                    }
                });
        return found;
    }

    private List<Place.News> newsIn(int id) {
        return db.sql("SELECT flooded_on, name FROM news WHERE area_id = :id")
                .param("id", id)
                .query((rs, n) -> new Place.News(rs.getObject("flooded_on", LocalDate.class), rs.getString("name")))
                .list();
    }

    private Place.Risk risk(int id) {
        List<Place.Band> bands = db.sql("SELECT * FROM area_risk WHERE area_id = :id ORDER BY from_mm")
                .param("id", id)
                .query((rs, n) -> new Place.Band(
                        rs.getInt("from_mm"), rs.getObject("chance", Double.class), rs.getDouble("days_per_year")))
                .list();
        return db.sql("SELECT risk_place, tide_chance, tide_days FROM area WHERE id = :id")
                .param("id", id)
                .query((rs, n) -> {
                    Double tide = rs.getObject("tide_chance", Double.class);
                    return new Place.Risk(
                            rs.getString("risk_place"),
                            bands,
                            tide == null ? null : new Place.HighTide(tide, rs.getDouble("tide_days")));
                })
                .single();
    }

    private Place.Area describe(int id) {
        List<YearCount> years = db.sql("SELECT yr, events FROM area_year WHERE area_id = :id ORDER BY yr")
                .param("id", id)
                .query((rs, n) -> new YearCount(rs.getInt("yr"), rs.getInt("events")))
                .list();
        int total = years.stream().mapToInt(YearCount::events).sum();
        int worse = db.sql(
                        "SELECT COUNT(*) FROM area a JOIN area b ON b.kind = a.kind WHERE a.id = :id AND b.per_year > a.per_year")
                .param("id", id)
                .query(Integer.class)
                .single();
        int areas = db.sql("SELECT COUNT(*) FROM area a JOIN area b ON b.kind = a.kind WHERE a.id = :id")
                .param("id", id)
                .query(Integer.class)
                .single();
        return db.sql("SELECT * FROM area WHERE id = :id")
                .param("id", id)
                .query((rs, n) -> new Place.Area(
                        id,
                        rs.getString("kind"),
                        rs.getString("name"),
                        rs.getString("district"),
                        rs.getString("city"),
                        rs.getDouble("lat"),
                        rs.getDouble("lon"),
                        Level.values()[rs.getInt("flood_level")],
                        total,
                        rs.getDouble("per_year"),
                        worse + 1,
                        areas,
                        years))
                .single();
    }

    /** Posts are shown as evidence only. Days and depth come from reports, so a viral post cannot raise them. */
    private static Place.Nearby nearby(Integer radius, List<Evidence> found, List<Place.News> news) {
        List<Evidence> reports =
                found.stream().filter(e -> e.kind().equals("REPORT")).toList();
        int days = (int) reports.stream().map(Evidence::date).distinct().count();
        Integer deepest = reports.stream()
                .map(Evidence::depthCm)
                .filter(Objects::nonNull)
                .max(Integer::compare)
                .orElse(null);
        // Things people can open come first, then the newest.
        List<Evidence> shown = found.stream()
                .sorted(Comparator.comparing((Evidence e) -> e.link() != null ? 0 : e.photo() != null ? 1 : 2)
                        .thenComparing(Evidence::date, Comparator.reverseOrder())
                        .thenComparing(Evidence::id))
                .limit(MAX_EVIDENCE)
                .toList();
        return new Place.Nearby(
                radius,
                days,
                deepest,
                found.size(),
                shown,
                (int) news.stream().map(Place.News::date).distinct().count(),
                news.stream()
                        .sorted(Comparator.comparing(Place.News::date, Comparator.reverseOrder())
                                .thenComparing(Place.News::name))
                        .distinct()
                        .limit(MAX_NEWS)
                        .toList());
    }

    private static Evidence evidence(ResultSet rs, Integer distance) throws SQLException {
        int depth = rs.getInt("depth_cm");
        Integer depthOrNull = rs.wasNull() ? null : depth;
        return new Evidence(
                rs.getString("id"),
                rs.getString("kind"),
                rs.getObject("flooded_on", LocalDate.class),
                rs.getString("source"),
                depthOrNull,
                distance,
                rs.getDouble("lat"),
                rs.getDouble("lon"),
                rs.getString("photo_url"),
                rs.getString("link_url"));
    }

    static int metres(double lat1, double lon1, double lat2, double lon2) {
        double y = (lat2 - lat1) * METRES_PER_DEGREE;
        double x = (lon2 - lon1) * METRES_PER_DEGREE * Math.cos(Math.toRadians((lat1 + lat2) / 2));
        return (int) Math.round(Math.hypot(x, y));
    }
}
