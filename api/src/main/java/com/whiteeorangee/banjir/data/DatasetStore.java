package com.whiteeorangee.banjir.data;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;

@Repository
public class DatasetStore {

    private static final Logger log = LoggerFactory.getLogger(DatasetStore.class);
    private final JdbcTemplate jdbc;

    DatasetStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** All or nothing: visitors see either the old dataset or the new one. */
    @Transactional
    public void replaceIfNew(String checksum, Dataset dataset) {
        Integer known = jdbc.queryForObject("SELECT COUNT(*) FROM dataset WHERE checksum = ?", Integer.class, checksum);
        if (known != null && known > 0) {
            log.info("Dataset is already loaded");
            return;
        }
        for (String table : List.of("news", "report", "area_risk", "area_year", "area", "dataset")) {
            jdbc.update("DELETE FROM " + table);
        }
        List<Object[]> areas = new ArrayList<>(),
                years = new ArrayList<>(),
                risks = new ArrayList<>(),
                reports = new ArrayList<>(),
                news = new ArrayList<>();
        for (int id = 0; id < dataset.areas().size(); id++) {
            Dataset.Area a = dataset.areas().get(id);
            Dataset.HighTide tide = a.risk().highTide();
            areas.add(new Object[] {
                id,
                a.name(),
                a.district(),
                a.city(),
                a.lat(),
                a.lon(),
                a.kind(),
                a.level(),
                a.perYear(),
                a.riskPlace(),
                tide == null ? null : tide.chance(),
                tide == null ? null : tide.days()
            });
            for (int y = 0; y < dataset.years().size(); y++) {
                years.add(new Object[] {id, dataset.years().get(y), a.years().get(y)});
            }
            for (int b = 0; b < Dataset.RISK_BANDS_MM.size(); b++) {
                risks.add(new Object[] {
                    id,
                    Dataset.RISK_BANDS_MM.get(b),
                    a.risk().chance().get(b),
                    a.risk().days().get(b)
                });
            }
        }
        for (Dataset.Report r : dataset.reports()) {
            reports.add(new Object[] {
                r.id(), r.date(), r.lat(), r.lon(), r.area(), r.depth(), r.source(), r.photo(), r.link()
            });
        }
        for (JsonNode n : dataset.news()) {
            news.add(new Object[] {
                LocalDate.parse(n.get(0).asString()),
                n.get(1).asDouble(),
                n.get(2).asDouble(),
                n.get(3).asInt(),
                n.get(4).asInt(),
                n.get(5).asString()
            });
        }
        jdbc.batchUpdate(
                "INSERT INTO area (id, name, district, city, lat, lon, kind, flood_level, per_year, risk_place, tide_chance, tide_days) "
                        + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                areas);
        jdbc.batchUpdate("INSERT INTO area_risk VALUES (?, ?, ?, ?)", risks);
        jdbc.batchUpdate("INSERT INTO area_year VALUES (?, ?, ?)", years);
        jdbc.batchUpdate("INSERT INTO report VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", reports);
        for (int at = 0; at < news.size(); at += 5_000) {
            jdbc.batchUpdate(
                    "INSERT INTO news VALUES (?, ?, ?, ?, ?, ?)", news.subList(at, Math.min(at + 5_000, news.size())));
        }
        jdbc.update(
                "INSERT INTO dataset (checksum, updated_on, news_until) VALUES (?, ?, ?)",
                checksum,
                dataset.updated(),
                dataset.newsUntil());
        log.info("Loaded {} areas, {} reports and {} floods from the news", areas.size(), reports.size(), news.size());
    }
}
