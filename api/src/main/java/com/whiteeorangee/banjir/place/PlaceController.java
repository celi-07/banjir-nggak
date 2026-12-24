package com.whiteeorangee.banjir.place;

import com.whiteeorangee.banjir.AppProperties;
import java.io.IOException;
import java.nio.file.Files;
import java.time.Duration;
import java.time.LocalDate;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.util.DigestUtils;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
class PlaceController {

    record Summary(
            LocalDate updated,
            LocalDate newsUntil,
            int reports,
            int news,
            int kelurahan,
            int regencies,
            List<Place.YearCount> years) {}

    private final PlaceService places;
    private final JdbcClient db;
    private final byte[] map;
    private final String mapTag;

    PlaceController(PlaceService places, JdbcClient db, AppProperties properties) throws IOException {
        this.places = places;
        this.db = db;
        this.map = Files.readAllBytes(properties.dataFile("map.bin"));
        this.mapTag = DigestUtils.md5DigestAsHex(map);
    }

    @GetMapping("/place")
    Place place(@RequestParam double lat, @RequestParam double lon) {
        return places.at(lat, lon)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "OUTSIDE_INDONESIA"));
    }

    @GetMapping("/areas/{id}")
    Place area(@PathVariable int id) {
        return places.area(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "NO_SUCH_AREA"));
    }

    @GetMapping("/summary")
    Summary summary() {
        return new Summary(
                db.sql("SELECT updated_on FROM dataset").query(LocalDate.class).single(),
                db.sql("SELECT news_until FROM dataset").query(LocalDate.class).single(),
                count("report"),
                count("news"),
                count("area WHERE kind = 'kelurahan'"),
                count("area WHERE kind = 'regency'"),
                db.sql(
                                "SELECT yr, SUM(events) AS events FROM area_year JOIN area ON area.id = area_id WHERE kind = 'kelurahan' GROUP BY yr ORDER BY yr")
                        .query((rs, n) -> new Place.YearCount(rs.getInt("yr"), rs.getInt("events")))
                        .list());
    }

    private int count(String what) {
        return db.sql("SELECT COUNT(*) FROM " + what).query(Integer.class).single();
    }

    @GetMapping("/map.bin")
    ResponseEntity<byte[]> map() {
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .eTag(mapTag)
                .cacheControl(CacheControl.maxAge(Duration.ofHours(1)).cachePublic())
                .body(map);
    }
}
