package com.whiteeorangee.banjir;

import org.springframework.test.context.TestPropertySource;

/** The database used on a laptop with no setup. */
@TestPropertySource(properties = "spring.datasource.url=jdbc:h2:mem:test;MODE=PostgreSQL;DATABASE_TO_LOWER=TRUE")
class ApiOnH2Tests extends ApiTests {
}
