package com.whiteeorangee.banjir.search;

import com.whiteeorangee.banjir.data.Borders;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class SearchController {

    /** areaId is set for a kelurahan or regency and null for an exact address. */
    record Result(Integer areaId, String name, String detail, double lat, double lon) {
    }

    /** addressSearchFailed lets the page say so instead of claiming nothing was found. */
    record Results(List<Result> results, boolean addressSearchFailed) {
    }

    private final JdbcClient db;
    private final Borders borders;
    private final Geocoder geocoder;

    SearchController(JdbcClient db, Borders borders, Geocoder geocoder) {
        this.db = db;
        this.borders = borders;
        this.geocoder = geocoder;
    }

    /** Area names come from our own data. The outside address search runs only when full=true. */
    @GetMapping("/api/search")
    Results search(@RequestParam String q, @RequestParam(defaultValue = "false") boolean full) {
        String text = q.strip().replaceAll("\\s+", " ");
        if (text.length() < 2 || text.length() > 160) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "INVALID_LENGTH");
        }
        String name = text.toLowerCase(Locale.ROOT).replaceFirst("^(kelurahan|kel\\.?)\\s+", "")
                .replaceFirst("^kab\\.?\\s+", "kabupaten ").replaceAll("[%_\\\\]", "").strip();
        List<Result> results = new ArrayList<>(name.isEmpty() ? List.of() : db.sql("""
                SELECT id, name, district, city, lat, lon FROM area WHERE LOWER(name) LIKE :any
                ORDER BY CASE WHEN LOWER(name) LIKE :start OR LOWER(name) LIKE :city OR LOWER(name) LIKE :regency THEN 0 ELSE 1 END,
                         LENGTH(name), name LIMIT 6
                """).param("any", "%" + name + "%").param("start", name + "%")
                .param("city", "kota " + name + "%").param("regency", "kabupaten " + name + "%")
                .query((rs, n) -> new Result(rs.getInt("id"), rs.getString("name"),
                        rs.getString("district") == null ? rs.getString("city") : rs.getString("district") + ", " + rs.getString("city"), rs.getDouble("lat"), rs.getDouble("lon"))).list());
        if (!full) {
            return new Results(results, false);
        }
        try {
            // A long street comes back once for every RW it crosses. One result for each area is enough.
            Set<String> seen = new HashSet<>();
            geocoder.find(text).stream().filter(a -> borders.areaAt(a.lat(), a.lon()).isPresent())
                    .filter(a -> seen.add(a.name() + borders.areaAt(a.lat(), a.lon())))
                    .map(a -> new Result(null, a.name(), a.detail(), a.lat(), a.lon())).forEach(results::add);
            return new Results(results, false);
        } catch (Geocoder.Unavailable e) {
            return new Results(results, true);
        }
    }
}
