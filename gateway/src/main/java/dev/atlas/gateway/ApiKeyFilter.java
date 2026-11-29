package dev.atlas.gateway;

import static java.nio.charset.StandardCharsets.UTF_8;

import dev.atlas.gateway.GatewayApplication.GatewayProperties;
import jakarta.servlet.FilterChain;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/** API-key authentication (constant-time compare) plus a per-key fixed-window rate limit. */
@Component
public class ApiKeyFilter extends OncePerRequestFilter {
    private final List<byte[]> keys;
    private final int limit;
    private final Map<String, AtomicInteger> counters = new ConcurrentHashMap<>();
    private long window = -1;

    public ApiKeyFilter(GatewayProperties props) {
        this.keys = props.apiKeys().stream().map(k -> k.trim().getBytes(UTF_8)).toList();
        this.limit = props.rateLimitPerMinute();
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest req) {
        return !req.getRequestURI().startsWith("/api/");
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws IOException, jakarta.servlet.ServletException {
        String key = req.getHeader("X-API-Key");
        if (key == null || keys.stream().noneMatch(k -> MessageDigest.isEqual(k, key.getBytes(UTF_8)))) {
            reject(res, 401, "Missing or invalid API key");
        } else if (!allow(key)) {
            res.setHeader("Retry-After", "60");
            reject(res, 429, "Rate limit exceeded");
        } else {
            chain.doFilter(req, res);
        }
    }

    private synchronized boolean allow(String key) {
        long current = System.currentTimeMillis() / 60_000;
        if (current != window) {
            counters.clear();
            window = current;
        }
        return counters.computeIfAbsent(key, k -> new AtomicInteger()).incrementAndGet() <= limit;
    }

    private void reject(HttpServletResponse res, int status, String detail) throws IOException {
        res.setStatus(status);
        res.setContentType("application/problem+json");
        res.getWriter().write("{\"status\":" + status + ",\"detail\":\"" + detail + "\"}");
    }
}
