package com.whiteeorangee.banjir;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.HandlerInterceptor;

/** Requests per minute for each address. Held in memory, which suits a single instance. */
class RateLimiter implements HandlerInterceptor {

    private record Window(long minute, AtomicInteger count) {}

    private static final int MAX_CLIENTS = 10_000;
    private final int perMinute;
    private final String method;
    private final String visitorHeader;
    private final Map<String, Window> windows = new ConcurrentHashMap<>();

    /** visitorHeader: where the proxy in front puts the visitor's address. Empty when there is no proxy. */
    RateLimiter(int perMinute, String method, String visitorHeader) {
        this.perMinute = perMinute;
        this.method = method;
        this.visitorHeader = visitorHeader;
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
        if (method != null && !method.equals(request.getMethod())) {
            return true;
        }
        long minute = System.currentTimeMillis() / 60_000;
        if (windows.size() > MAX_CLIENTS) {
            windows.values().removeIf(w -> w.minute() != minute);
        }
        Window window = windows.compute(
                visitor(request),
                (key, old) -> old == null || old.minute() != minute ? new Window(minute, new AtomicInteger()) : old);
        if (window.count().incrementAndGet() > perMinute) {
            response.setHeader("Retry-After", "60");
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "TOO_MANY_REQUESTS");
        }
        return true;
    }

    private String visitor(HttpServletRequest request) {
        String address = visitorHeader.isBlank() ? null : request.getHeader(visitorHeader);
        return address == null || address.isBlank() || address.length() > 45 ? request.getRemoteAddr() : address;
    }
}
