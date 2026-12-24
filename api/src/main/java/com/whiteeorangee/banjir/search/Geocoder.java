package com.whiteeorangee.banjir.search;

import com.whiteeorangee.banjir.AppProperties;
import java.time.Duration;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/**
 * Finds addresses with OpenStreetMap's Nominatim. Its policy allows light use:
 * one request a second, cached results, and no search-as-you-type.
 */
@Component
class Geocoder {

    record Address(String name, String detail, double lat, double lon) {
    }

    static class Unavailable extends Exception {
    }

    record Hit(String name, String display_name, String lat, String lon) {
    }

    private static final Logger log = LoggerFactory.getLogger(Geocoder.class);
    private static final int CACHE_SIZE = 2_000;

    private final RestClient client;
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
        client = RestClient.builder().baseUrl(properties.geocoderUrl()).requestFactory(http)
                .defaultHeader("User-Agent", "banjir-nggak/0.1").build();
    }

    List<Address> find(String text) throws Unavailable {
        String key = text.toLowerCase(Locale.ROOT);
        List<Address> known = cache.get(key);
        if (known != null) {
            return known;
        }
        waitForSlot();
        try {
            Hit[] hits = client.get().uri(b -> b.path("/search").queryParam("q", "{q}")
                    .queryParam("format", "jsonv2").queryParam("limit", 6).queryParam("countrycodes", "id")
                    .queryParam("accept-language", "id").build(text)).retrieve().body(Hit[].class);
            List<Address> found = hits == null ? List.of() : Arrays.stream(hits).map(Geocoder::address).toList();
            cache.put(key, found);
            return found;
        } catch (RestClientException e) {
            // The message can contain the address someone typed, so only the type is logged.
            log.warn("Address search failed: {}", e.getClass().getSimpleName());
            throw new Unavailable();
        }
    }

    private static Address address(Hit hit) {
        String all = hit.display_name();
        String name = hit.name() == null || hit.name().isBlank() ? all.split(", ")[0] : hit.name();
        String rest = all.startsWith(name + ", ") ? all.substring(name.length() + 2) : all;
        String detail = rest.replaceAll(", (Daerah Khusus[^,]*|Jawa|Sumatra|Kalimantan|Sulawesi|\\d{5}|Indonesia)(?=,|$)", "");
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
