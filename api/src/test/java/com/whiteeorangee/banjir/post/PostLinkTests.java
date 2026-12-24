package com.whiteeorangee.banjir.post;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class PostLinkTests {

    @Test
    void removesTrackingButKeepsTheVideoId() {
        assertThat(PostLink.parse("https://www.tiktok.com/@a/video/12?is_from_webapp=1"))
                .contains(new PostLink("https://tiktok.com/@a/video/12", "tiktok"));
        assertThat(PostLink.parse("https://www.youtube.com/watch?v=abc_1&t=9"))
                .contains(new PostLink("https://youtube.com/watch?v=abc_1", "youtube"));
        assertThat(PostLink.parse("https://news.detik.com/berita/d-1/banjir"))
                .contains(new PostLink("https://news.detik.com/berita/d-1/banjir", "news"));
    }

    @ParameterizedTest
    @ValueSource(
            strings = {
                "http://x.com/a/status/1",
                "javascript:alert(1)",
                "https://notx.com/a",
                "https://x.com.evil.io/a",
                "https://x.com@evil.io/a",
                "https://x.com:8443/a",
                "https://x.com/",
                "not a link",
                ""
            })
    void refusesOtherLinks(String link) {
        assertThat(PostLink.parse(link)).isEmpty();
    }
}
