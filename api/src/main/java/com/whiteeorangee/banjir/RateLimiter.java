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

    private record Window(long minute, AtomicInteger count) {
    }

    private static final int MAX_CLIENTS = 10_000;
    private final int perMinute;
    private final String method;
    private final Map<String, Window> windows = new ConcurrentHashMap<>();

    RateLimiter(int perMinute, String method) {
        this.perMinute = perMinute;
        this.method = method;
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
        Window window = windows.compute(request.getRemoteAddr(),
                (key, old) -> old == null || old.minute() != minute ? new Window(minute, new AtomicInteger()) : old);
        if (window.count().incrementAndGet() > perMinute) {
            response.setHeader("Retry-After", "60");
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "TOO_MANY_REQUESTS");
        }
        return true;
    }
}
