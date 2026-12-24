package com.whiteeorangee.banjir.post;

import com.whiteeorangee.banjir.AppProperties;
import com.whiteeorangee.banjir.data.Borders;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
class PostController {

    enum Status {
        PENDING,
        APPROVED,
        REJECTED
    }

    record NewPost(
            @NotBlank @Size(max = 1000) String url,
            @NotNull Double lat,
            @NotNull Double lon,
            @NotNull LocalDate date) {}

    record Decision(@NotNull Status status) {}

    record Post(
            UUID id,
            String url,
            String platform,
            double lat,
            double lon,
            LocalDate date,
            int flags,
            String area,
            Integer floodsThatYear) {}

    private static final LocalDate FIRST_DAY = LocalDate.of(2007, 1, 1);
    private static final ZoneId JAKARTA = ZoneId.of("Asia/Jakarta");

    private final JdbcClient db;
    private final Borders borders;
    private final String adminToken;
    private final boolean open;

    PostController(JdbcClient db, Borders borders, AppProperties properties) {
        this.db = db;
        this.borders = borders;
        this.adminToken = properties.adminToken() == null ? "" : properties.adminToken();
        this.open = properties.postsOpen();
    }

    /** Nothing appears on the site until someone approves it. */
    @PostMapping("/posts")
    @ResponseStatus(HttpStatus.ACCEPTED)
    void send(@Valid @RequestBody NewPost post) {
        if (!open) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "POSTS_CLOSED");
        }
        PostLink link = PostLink.parse(post.url()).orElseThrow(() -> refused("UNSUPPORTED_LINK"));
        if (post.date().isBefore(FIRST_DAY) || post.date().isAfter(LocalDate.now(JAKARTA))) {
            throw refused("INVALID_DATE");
        }
        if (borders.areaAt(post.lat(), post.lon()).isEmpty()) {
            throw refused("OUTSIDE_INDONESIA");
        }
        try {
            db.sql(
                            """
                    INSERT INTO post (id, url, platform, lat, lon, flooded_on, status, flags, created_at)
                    VALUES (:id, :url, :platform, :lat, :lon, :date, 'PENDING', 0, :now)
                    """)
                    .param("id", UUID.randomUUID())
                    .param("url", link.url())
                    .param("platform", link.platform())
                    .param("lat", post.lat())
                    .param("lon", post.lon())
                    .param("date", post.date())
                    .param("now", OffsetDateTime.now(ZoneOffset.UTC))
                    .update();
        } catch (DuplicateKeyException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "ALREADY_SENT");
        }
    }

    /** "This is wrong" or "please remove this". It stays visible until someone reviews it. */
    @PostMapping("/posts/{id}/flag")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void flag(@PathVariable UUID id) {
        db.sql("UPDATE post SET flags = flags + 1 WHERE id = :id")
                .param("id", id)
                .update();
    }

    @GetMapping("/admin/posts")
    List<Post> list(
            @RequestHeader(name = "Authorization", defaultValue = "") String auth, @RequestParam Status status) {
        requireAdmin(auth);
        return db.sql("SELECT * FROM post WHERE status = :status ORDER BY flags DESC, created_at LIMIT 100")
                .param("status", status.name())
                .query((rs, n) -> describe(
                        rs.getObject("id", UUID.class),
                        rs.getString("url"),
                        rs.getString("platform"),
                        rs.getDouble("lat"),
                        rs.getDouble("lon"),
                        rs.getObject("flooded_on", LocalDate.class),
                        rs.getInt("flags")))
                .list();
    }

    @PatchMapping("/admin/posts/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void decide(
            @RequestHeader(name = "Authorization", defaultValue = "") String auth,
            @PathVariable UUID id,
            @Valid @RequestBody Decision decision) {
        requireAdmin(auth);
        int changed = db.sql("UPDATE post SET status = :status, flags = 0 WHERE id = :id")
                .param("status", decision.status().name())
                .param("id", id)
                .update();
        if (changed == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
    }

    /** Adds what our record says, so the reviewer can spot a wrong place or year. */
    private Post describe(UUID id, String url, String platform, double lat, double lon, LocalDate date, int flags) {
        int area = borders.areaAt(lat, lon).orElse(-1);
        String name = db.sql("SELECT name FROM area WHERE id = :id")
                .param("id", area)
                .query(String.class)
                .optional()
                .orElse("?");
        Integer events = db.sql("SELECT events FROM area_year WHERE area_id = :id AND yr = :yr")
                .param("id", area)
                .param("yr", date.getYear())
                .query(Integer.class)
                .optional()
                .orElse(null);
        return new Post(id, url, platform, lat, lon, date, flags, name, events);
    }

    private void requireAdmin(String auth) {
        boolean ok = !adminToken.isBlank()
                && MessageDigest.isEqual(
                        ("Bearer " + adminToken).getBytes(StandardCharsets.UTF_8),
                        auth.getBytes(StandardCharsets.UTF_8));
        if (!ok) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
    }

    private static ResponseStatusException refused(String reason) {
        return new ResponseStatusException(HttpStatus.UNPROCESSABLE_CONTENT, reason);
    }
}
