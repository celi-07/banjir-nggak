package com.whiteeorangee.banjir.search;

import com.whiteeorangee.banjir.AppProperties;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/**
 * Finds addresses in OpenStreetMap with Nominatim, then with Photon if Nominatim has nothing that fits.
 * Nominatim knows addresses well, Photon is better at names. Both are free for light use:
 * one request a second, cached results, and no search-as-you-type.
 */
@Component
class Geocoder {

    record Address(String name, String detail, double lat, double lon) {

        boolean fits(List<String> wanted) {
            return PlaceName.of(name, detail).score(wanted) != PlaceName.NO_MATCH;
        }
    }

    static class Unavailable extends Exception {}

    record PhotonHits(List<Feature> features) {}

    record Feature(Geometry geometry, Named properties) {}

    record Geometry(List<Double> coordinates) {}

    record Named(
            String name,
            String street,
            String locality,
            String district,
            String city,
            String county,
            String state,
            String countrycode) {}

    record Hit(String name, String display_name, String lat, String lon) {}

    private static final Logger log = LoggerFactory.getLogger(Geocoder.class);
    private static final int CACHE_SIZE = 2_000;

    private final RestClient client, photon;
    private final Map<String, List<Address>> cache = Collections.synchronizedMap(new LinkedHashMap<>(64, .75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<String, List<Address>> eldest) {
            return size() > CACHE_SIZE;
        }
    });
    private long nextSlot;

    Geocoder(AppProperties properties) {
        var http = new SimpleClientHttpRequestFactory();
        http.setConnectTimeout(Duration.ofSeconds(4));
        http.setReadTimeout(Duration.ofSeconds(8));
        var builder = RestClient.builder().requestFactory(http).defaultHeader("User-Agent", "banjir-nggak/0.1");
        client = builder.clone().baseUrl(properties.geocoderUrl()).build();
        photon = builder.clone().baseUrl(properties.photonUrl()).build();
    }

    List<Address> find(String text) throws Unavailable {
        String key = text.toLowerCase(Locale.ROOT);
        List<Address> known = cache.get(key);
        if (known != null) {
            return known;
        }
        waitForSlot();
        List<String> wanted = PlaceName.wanted(text);
        List<Address> found = new ArrayList<>();
        int failed = 0;
        try {
            found.addAll(nominatim(text));
        } catch (RestClientException e) {
            failed++;
            log(e);
        }
        if (found.stream().noneMatch(a -> a.fits(wanted))) {
            try {
                found.addAll(photon(text));
            } catch (RestClientException e) {
                failed++;
                log(e);
            }
        }
        if (failed == 2 || (failed == 1 && found.isEmpty())) {
            throw new Unavailable();
        }
        if (failed == 0) {
            cache.put(key, List.copyOf(found));
        }
        return found;
    }

    private List<Address> nominatim(String text) {
        Hit[] hits = client.get()
                .uri(b -> b.path("/search")
                        .queryParam("q", "{q}")
                        .queryParam("format", "jsonv2")
                        .queryParam("limit", 6)
                        .queryParam("countrycodes", "id")
                        .queryParam("accept-language", "id")
                        .build(text))
                .retrieve()
                .body(Hit[].class);
        return hits == null
                ? List.of()
                : Arrays.stream(hits).map(Geocoder::address).toList();
    }

    private List<Address> photon(String text) {
        PhotonHits hits = photon.get()
                .uri(b -> b.path("/api/")
                        .queryParam("q", "{q}")
                        .queryParam("limit", 12)
                        .queryParam("bbox", "95,-11.1,141.1,6.1")
                        .build(text))
                .retrieve()
                .body(PhotonHits.class);
        return hits == null || hits.features() == null
                ? List.of()
                : hits.features().stream()
                        .filter(f -> f.properties().name() != null
                                && "ID".equalsIgnoreCase(f.properties().countrycode()))
                        .map(Geocoder::address)
                        .toList();
    }

    private static Address address(Feature feature) {
        Named p = feature.properties();
        String detail = Stream.of(
                        p.street(),
                        p.locality(),
                        p.district(),
                        p.city(),
                        p.county(),
                        "Jawa".equals(p.state()) ? null : p.state())
                .filter(part -> part != null && !part.equals(p.name()))
                .distinct()
                .collect(Collectors.joining(", "));
        return new Address(
                p.name(),
                detail,
                feature.geometry().coordinates().get(1),
                feature.geometry().coordinates().get(0));
    }

    /** The message can contain the address someone typed, so only the type is logged. */
    private static void log(RestClientException e) {
        log.warn("Address search failed: {}", e.getClass().getSimpleName());
    }

    private static Address address(Hit hit) {
        String all = hit.display_name();
        String name = hit.name() == null || hit.name().isBlank() ? all.split(", ")[0] : hit.name();
        String rest = all.startsWith(name + ", ") ? all.substring(name.length() + 2) : all;
        String detail =
                rest.replaceAll(", (Daerah Khusus[^,]*|Jawa|Sumatra|Kalimantan|Sulawesi|\\d{5}|Indonesia)(?=,|$)", "");
        return new Address(name, detail, Double.parseDouble(hit.lat()), Double.parseDouble(hit.lon()));
    }

    private void waitForSlot() throws Unavailable {
        long wait;
        synchronized (this) {
            long now = System.currentTimeMillis();
            wait = Math.max(0, nextSlot - now);
            if (wait > 5_000) {
                throw new Unavailable();
            }
            nextSlot = Math.max(now, nextSlot) + 1_000;
        }
        try {
            Thread.sleep(wait);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Unavailable();
        }
    }
}
