package com.whiteeorangee.banjir;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

/** A host without a lasting database must not accept posts. */
@SpringBootTest(
        properties = {
            "spring.datasource.url=jdbc:h2:mem:closed;MODE=PostgreSQL;DATABASE_TO_LOWER=TRUE",
            "app.posts-open=false"
        })
@AutoConfigureMockMvc
class PostsClosedTests {

    @Autowired
    MockMvc mvc;

    @Test
    void saysThatPostsAreClosed() throws Exception {
        mvc.perform(
                        post("/api/posts")
                                .contentType(MediaType.APPLICATION_JSON)
                                .content(
                                        """
{"url": "https://www.instagram.com/reel/abc/", "date": "2025-03-04", "lat": -6.21593, "lon": 106.85997}
"""))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.detail").value("POSTS_CLOSED"));
    }
}
