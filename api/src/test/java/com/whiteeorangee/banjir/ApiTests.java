package com.whiteeorangee.banjir;

import static org.hamcrest.Matchers.everyItem;
import static org.hamcrest.Matchers.greaterThan;
import static org.hamcrest.Matchers.hasSize;
import static org.hamcrest.Matchers.lessThanOrEqualTo;
import static org.hamcrest.Matchers.nullValue;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** Runs the whole API on the real dataset, once per database. The address service is a local stand-in. */
@SpringBootTest
@AutoConfigureMockMvc
abstract class ApiTests {

    private static final String PLACE = "/api/place?lat=-6.21593&lon=106.85997";
    private static final String KAMPUNG_MELAYU = "\"lat\":-6.21593,\"lon\":106.85997";
    private static HttpServer addresses;
    private static int visitors;

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @DynamicPropertySource
    static void settings(DynamicPropertyRegistry registry) throws Exception {
        addresses = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        addresses.createContext("/search", exchange -> {
            boolean down = exchange.getRequestURI().getQuery().contains("q=down");
            byte[] body =
                    """
                    [{"name":"Jalan Jatinegara Barat","display_name":"Jalan Jatinegara Barat, Kampung Melayu, Jatinegara, Jakarta Timur, Daerah Khusus Ibukota Jakarta, Jawa, 13320, Indonesia","lat":"-6.2200","lon":"106.8640"},
                     {"name":"Jalan Jatinegara Barat","display_name":"Jalan Jatinegara Barat, RW 02, Kampung Melayu, Jatinegara, Jakarta Timur, Indonesia","lat":"-6.2201","lon":"106.8641"},
                     {"name":"Singapore","display_name":"Singapore","lat":"1.35","lon":"103.82"}]
                    """
                            .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(down ? 503 : 200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        addresses.createContext("/api/", exchange -> {
            byte[] body =
                    """
                    {"features":[
                      {"geometry":{"coordinates":[106.70,-6.1465]},"properties":{"name":"Jalan Zamrud 9","district":"Kalideres","city":"Jakarta","state":"Jawa","countrycode":"ID"}},
                      {"geometry":{"coordinates":[106.71,-6.1465]},"properties":{"name":"Jalan Zamrud 91","district":"Kalideres","countrycode":"ID"}},
                      {"geometry":{"coordinates":[101.60,3.06]},"properties":{"name":"Zamrud 9","countrycode":"MY"}}]}
                    """
                            .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(
                    exchange.getRequestURI().getQuery().contains("q=down") ? 503 : 200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        addresses.start();
        registry.add(
                "app.geocoder-url",
                () -> "http://127.0.0.1:" + addresses.getAddress().getPort());
        registry.add(
                "app.photon-url",
                () -> "http://127.0.0.1:" + addresses.getAddress().getPort());
        registry.add("app.admin-token", () -> "test-token");
    }

    @AfterAll
    static void stop() {
        addresses.stop(0);
    }

    @BeforeEach
    void clean() {
        jdbc.update("DELETE FROM post");
        visitors++;
    }

    /** Each test is a different visitor, so the rate limits do not mix. */
    private MockHttpServletRequestBuilder visitor(MockHttpServletRequestBuilder request) {
        String address = "10.0.0." + visitors;
        return request.with(r -> {
            r.setRemoteAddr(address);
            return r;
        });
    }

    private MockHttpServletRequestBuilder send(String url, String place, String date) {
        return visitor(post("/api/posts"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"url\":\"%s\",%s,\"date\":\"%s\"}".formatted(url, place, date));
    }

    private MockHttpServletRequestBuilder approve(String id) {
        return visitor(patch("/api/admin/posts/" + id))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"APPROVED\"}");
    }

    @Test
    void addressGivesTheKelurahanAndOnlyNearbyEvidence() throws Exception {
        mvc.perform(get(PLACE))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.area.name").value("Kampung Melayu"))
                .andExpect(jsonPath("$.area.city").value("Jakarta Timur"))
                .andExpect(jsonPath("$.area.level").value("HIGH"))
                .andExpect(jsonPath("$.area.kind").value("kelurahan"))
                .andExpect(jsonPath("$.area.areas").value(261))
                .andExpect(jsonPath("$.area.years", hasSize(8)))
                .andExpect(jsonPath("$.risk.place").value("Kota Jakarta Timur"))
                .andExpect(jsonPath("$.risk.bands", hasSize(4)))
                .andExpect(jsonPath("$.nearby.newsDays", greaterThan(0)))
                .andExpect(jsonPath("$.nearby.news", hasSize(10)))
                .andExpect(jsonPath("$.nearby.radiusM").value(500))
                .andExpect(jsonPath("$.nearby.floodDays", greaterThan(0)))
                .andExpect(jsonPath("$.nearby.evidence[*].distanceM", everyItem(lessThanOrEqualTo(500))));
    }

    @Test
    void placesOutsideJakartaGiveTheRegencyAndItsRisk() throws Exception {
        String bogor = mvc.perform(get("/api/place?lat=-6.6&lon=106.8"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.area.name").value("Kota Bogor"))
                .andExpect(jsonPath("$.area.city").value("Jawa Barat"))
                .andExpect(jsonPath("$.area.kind").value("regency"))
                .andExpect(jsonPath("$.area.areas").value(509))
                .andExpect(jsonPath("$.risk.place").value("Kota Bogor"))
                .andReturn()
                .getResponse()
                .getContentAsString();
        double dry = JsonPath.read(bogor, "$.risk.bands[0].chance"),
                wet = JsonPath.read(bogor, "$.risk.bands[3].chance");
        assertTrue(dry > 0 && dry < wet && wet < 1, "a flood is more likely in heavy rain");
    }

    @Test
    void onlyPlacesNearTheSeaMentionTheTide() throws Exception {
        mvc.perform(get("/api/place?lat=-6.955&lon=110.424"))
                .andExpect(jsonPath("$.risk.place").value("Kota Semarang"))
                .andExpect(jsonPath("$.risk.highTide.chance", greaterThan(0.0)));
        mvc.perform(get("/api/place?lat=-6.917&lon=107.61"))
                .andExpect(jsonPath("$.risk.place").value("Kota Bandung"))
                .andExpect(jsonPath("$.risk.highTide").value(nullValue()));
    }

    @Test
    void aBeachJustOutsideTheSimplifiedBorderStillCounts() throws Exception {
        mvc.perform(get("/api/place?lat=-8.7185&lon=115.1686"))
                .andExpect(jsonPath("$.area.name").value("Kabupaten Badung"));
    }

    @Test
    void smallIslandsAreNotOutsideIndonesia() throws Exception {
        mvc.perform(get("/api/place?lat=-5.797&lon=106.50"))
                .andExpect(jsonPath("$.area.name").value("Kabupaten Kepulauan Seribu"));
    }

    @Test
    void placesOutsideIndonesiaAreRefused() throws Exception {
        mvc.perform(get("/api/place?lat=3.139&lon=101.687")).andExpect(status().isNotFound());
        mvc.perform(get("/api/place?lat=NaN&lon=106.8")).andExpect(status().isNotFound());
        mvc.perform(get("/api/place?lat=abc&lon=106.8")).andExpect(status().isBadRequest());
        mvc.perform(get("/api/areas/9999")).andExpect(status().isNotFound());
    }

    @Test
    void searchFindsAreasThenAddressesInIndonesia() throws Exception {
        mvc.perform(visitor(get("/api/search").param("q", "kel. pluit")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.results[0].name").value("Pluit"));
        mvc.perform(visitor(get("/api/search").param("q", "%%"))).andExpect(jsonPath("$.results", hasSize(0)));
        mvc.perform(visitor(get("/api/search").param("q", "bogor")))
                .andExpect(jsonPath("$.results[0].name").value("Kota Bogor"))
                .andExpect(jsonPath("$.results[0].detail").value("Jawa Barat"))
                .andExpect(jsonPath("$.results[1].name").value("Kabupaten Bogor"));
        mvc.perform(visitor(get("/api/search").param("q", "jatinegara barat").param("full", "true")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.results[?(@.name == 'Jalan Jatinegara Barat')]", hasSize(1)))
                .andExpect(jsonPath("$.results[?(@.name == 'Singapore')]", hasSize(0)))
                .andExpect(jsonPath("$.results[?(@.name == 'Jalan Jatinegara Barat')].detail")
                        .value("Kampung Melayu, Jatinegara, Jakarta Timur"));
    }

    @Test
    void searchFindsHousingEstatesWhileTyping() throws Exception {
        for (String typed : List.of(
                "citra garden 3",
                "Citra Garden III",
                "citragarden 3",
                "perumahan citra garden 3 kalideres",
                "citra garden 3 blok A2 no. 5")) {
            mvc.perform(visitor(get("/api/search").param("q", typed)))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.results[0].name").value("Citra Garden 3"))
                    .andExpect(jsonPath("$.results[0].detail").value("Pegadungan, Kali Deres, Jakarta Barat"));
        }
    }

    @Test
    void searchTriesTheSecondAddressServiceAndMarksPlacesThatOnlyLookSimilar() throws Exception {
        mvc.perform(visitor(get("/api/search").param("q", "zamrud 9 kalideres").param("full", "true")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.results", hasSize(1)))
                .andExpect(jsonPath("$.results[0].name").value("Jalan Zamrud 9"))
                .andExpect(jsonPath("$.onlySimilar").value(false));
        mvc.perform(visitor(get("/api/search").param("q", "xyzzy 77").param("full", "true")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.results", hasSize(greaterThan(0))))
                .andExpect(jsonPath("$.onlySimilar").value(true));
    }

    @Test
    void searchSaysWhenTheAddressServiceIsDown() throws Exception {
        mvc.perform(visitor(get("/api/search").param("q", "down").param("full", "true")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.addressSearchFailed").value(true));
    }

    @Test
    void postsAppearOnlyAfterApprovalAndDoNotChangeTheFloodCount() throws Exception {
        String before = mvc.perform(get(PLACE)).andReturn().getResponse().getContentAsString();
        int days = JsonPath.read(before, "$.nearby.floodDays"),
                evidence = JsonPath.read(before, "$.nearby.evidenceTotal");

        mvc.perform(send("https://www.instagram.com/reel/abc/?igsh=1", KAMPUNG_MELAYU, "2025-03-04"))
                .andExpect(status().isAccepted());
        mvc.perform(send("https://instagram.com/reel/abc", KAMPUNG_MELAYU, "2025-03-04"))
                .andExpect(status().isConflict());
        mvc.perform(get(PLACE)).andExpect(jsonPath("$.nearby.evidenceTotal").value(evidence));

        mvc.perform(visitor(get("/api/admin/posts?status=PENDING"))).andExpect(status().isUnauthorized());
        String list = mvc.perform(
                        visitor(get("/api/admin/posts?status=PENDING")).header("Authorization", "Bearer test-token"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].area").value("Kampung Melayu"))
                .andReturn()
                .getResponse()
                .getContentAsString();
        String id = JsonPath.read(list, "$[0].id");
        mvc.perform(approve(id)).andExpect(status().isUnauthorized());
        mvc.perform(approve(id).header("Authorization", "Bearer test-token")).andExpect(status().isNoContent());

        mvc.perform(get(PLACE))
                .andExpect(jsonPath("$.nearby.evidenceTotal").value(evidence + 1))
                .andExpect(
                        jsonPath("$.nearby.evidence[?(@.kind=='POST')].link").value("https://instagram.com/reel/abc"))
                .andExpect(jsonPath("$.nearby.floodDays").value(days));
        mvc.perform(visitor(post("/api/posts/" + id + "/flag"))).andExpect(status().isNoContent());
    }

    @Test
    void badPostsAreRefused() throws Exception {
        mvc.perform(send("https://example.com/post", KAMPUNG_MELAYU, "2025-03-04"))
                .andExpect(status().isUnprocessableContent());
        mvc.perform(send("https://x.com/a/status/1", "\"lat\":3.139,\"lon\":101.687", "2025-03-04"))
                .andExpect(status().isUnprocessableContent());
        mvc.perform(send("https://x.com/a/status/1", KAMPUNG_MELAYU, "2999-01-01"))
                .andExpect(status().isUnprocessableContent());
        mvc.perform(visitor(post("/api/posts"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void sendingIsRateLimited() throws Exception {
        for (int i = 0; i < 6; i++) {
            mvc.perform(send("https://x.com/a/status/" + i, KAMPUNG_MELAYU, "2025-03-04"))
                    .andExpect(status().isAccepted());
        }
        mvc.perform(send("https://x.com/a/status/7", KAMPUNG_MELAYU, "2025-03-04"))
                .andExpect(status().isTooManyRequests());
    }

    @Test
    void mapAndSummaryLoad() throws Exception {
        mvc.perform(get("/api/map.bin")).andExpect(status().isOk());
        mvc.perform(get("/api/summary"))
                .andExpect(jsonPath("$.years", hasSize(8)))
                .andExpect(jsonPath("$.reports", greaterThan(8000)))
                .andExpect(jsonPath("$.news", greaterThan(100_000)))
                .andExpect(jsonPath("$.regencies").value(509));
    }
}
