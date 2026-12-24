package com.whiteeorangee.banjir;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class WebConfig implements WebMvcConfigurer {

    private final AppProperties properties;

    WebConfig(AppProperties properties) {
        this.properties = properties;
    }

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
                .allowedOrigins(properties.allowedOrigins().toArray(String[]::new))
                .allowedMethods("GET", "POST", "PATCH");
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        String header = properties.visitorHeader();
        registry.addInterceptor(new RateLimiter(60, "GET", header)).addPathPatterns("/api/search");
        registry.addInterceptor(new RateLimiter(6, "POST", header)).addPathPatterns("/api/posts/**");
        registry.addInterceptor(new RateLimiter(60, null, header)).addPathPatterns("/api/admin/**");
    }
}
