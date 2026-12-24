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

    /** areaId is set for a kelurahan or regency and null for a housing estate, landmark or address. */
    record Result(Integer areaId, String name, String detail, double lat, double lon) {}

    /**
     * addressSearchFailed lets the page say so instead of claiming nothing was found.
     * onlySimilar means that nothing has every word that was typed.
     */
    record Results(List<Result> results, boolean addressSearchFailed, boolean onlySimilar) {}

    private static final int LIMIT = 8;

    private final JdbcClient db;
    private final Borders borders;
    private final PlaceList places;
    private final Geocoder geocoder;

    SearchController(JdbcClient db, Borders borders, PlaceList places, Geocoder geocoder) {
        this.db = db;
        this.borders = borders;
        this.places = places;
        this.geocoder = geocoder;
    }

    /** Areas, housing estates and landmarks come from our own data. The outside address search runs only when full=true. */
    @GetMapping("/api/search")
    Results search(@RequestParam String q, @RequestParam(defaultValue = "false") boolean full) {
        String text = q.strip().replaceAll("\\s+", " ");
        if (text.length() < 2 || text.length() > 160) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "INVALID_LENGTH");
        }
        String name = text.toLowerCase(Locale.ROOT)
                .replaceFirst("^(kelurahan|kel\\.?)\\s+", "")
                .replaceFirst("^kab\\.?\\s+", "kabupaten ")
                .replaceAll("[%_\\\\]", "")
                .strip();
        List<Result> results = new ArrayList<>(
                name.isEmpty()
                        ? List.of()
                        : db.sql(
                                        """
                SELECT id, name, district, city, lat, lon FROM area WHERE LOWER(name) LIKE :any
                ORDER BY CASE WHEN LOWER(name) LIKE :start OR LOWER(name) LIKE :city OR LOWER(name) LIKE :regency THEN 0 ELSE 1 END,
                         LENGTH(name), name LIMIT 6
                """)
                                .param("any", "%" + name + "%")
                                .param("start", name + "%")
                                .param("city", "kota " + name + "%")
                                .param("regency", "kabupaten " + name + "%")
                                .query((rs, n) -> new Result(
                                        rs.getInt("id"),
                                        rs.getString("name"),
                                        rs.getString("district") == null
                                                ? rs.getString("city")
                                                : rs.getString("district") + ", " + rs.getString("city"),
                                        rs.getDouble("lat"),
                                        rs.getDouble("lon")))
                                .list());
        List<String> wanted = PlaceName.wanted(text);
        // Someone who types a street name wants the street, not a mall that is named after it.
        boolean street = text.matches("(?i)(jalan|jln|jl|gang|gg)[. ].*");
        (street ? List.<PlaceList.Known>of() : places.find(wanted, LIMIT - Math.min(results.size(), 4)))
                .forEach(p -> results.add(new Result(null, p.name(), p.area(), p.lat(), p.lon())));
        if (!full) {
            return new Results(results, false, false);
        }
        try {
            // A long street comes back once for every RW it crosses. One result for each area is enough.
            Set<String> seen = new HashSet<>();
            results.forEach(r -> seen.add(key(r.name(), r.lat(), r.lon())));
            List<Geocoder.Address> found = geocoder.find(text).stream()
                    .filter(a -> borders.areaAt(a.lat(), a.lon()).isPresent())
                    .filter(a -> seen.add(key(a.name(), a.lat(), a.lon())))
                    .toList();
            // The address services also return places that miss a word. Those help only when nothing fits.
            boolean onlySimilar = results.isEmpty() && found.stream().noneMatch(a -> a.fits(wanted));
            found.stream()
                    .filter(a -> onlySimilar || a.fits(wanted))
                    .limit(LIMIT)
                    .map(a -> new Result(null, a.name(), a.detail(), a.lat(), a.lon()))
                    .forEach(results::add);
            return new Results(results, false, onlySimilar && !results.isEmpty());
        } catch (Geocoder.Unavailable e) {
            return new Results(results, true, false);
        }
    }

    private String key(String name, double lat, double lon) {
        return name.toLowerCase(Locale.ROOT) + borders.areaAt(lat, lon);
    }
}
