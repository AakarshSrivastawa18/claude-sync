---
name: os-commons-8kb-body-truncation
description: os-commons RequestResponseLoggingFilter destructively truncates request bodies larger than max-body-length (8 KB in cart) before they reach controllers
metadata: 
  node_type: memory
  type: project
  originSessionId: 22a0364f-4dc8-4e59-b783-bd62bdb2fef3
  modified: 2026-08-12T06:03:21.197Z
---

VERIFIED (Aug 12, 2026, from decompiled `libs/os-commons-0.1.0-SNAPSHOT.jar` in the cart repo):
`com.onsurity.commons.http.RequestResponseLoggingFilter.doFilter` drains only
`os-commons.logging.request.max-body-length` bytes from the request stream
(`drainRequestStream(wrapper.getInputStream(), maxBodyLength)`), wraps the request in
`ContentCachingRequestWrapper(request, maxBodyLength)` (cache capped at the same limit), then passes a
`CachedBodyHttpServletRequest(wrapper, cachedBytes)` down the filter chain whose `getInputStream()`/`getReader()`
serve ONLY the cached bytes (ByteArrayInputStream). Bytes beyond the limit are silently discarded — controllers
receive a truncated body while Content-Length still reports the original size (CachedBodyHttpServletRequest does
not override getContentLength), so Jackson fails mid-parse on any POST body over the limit.

- Cart sets the limit in `src/main/resources/application.properties:13` → `os-commons.logging.request.max-body-length=8192`.
- Library default is 4096 (`CommonProperties$LoggingProperties$RequestLogging` constructor).
- Multipart requests are exempt (filter skips body caching for multipart).
- Config-only mitigations in a consuming service: raise `max-body-length`, set `os-commons.logging.request.body-enabled=false`, or add endpoints to `os-commons.logging.exclude-endpoints`.
- Real fix must go in the os-commons library: drain the full stream to EOF and cache the full body, truncating only the logged copy.
- The filter is auto-registered via `CommonAutoConfiguration` (AutoConfiguration.imports), so every Spring Boot service using os-commons with `request.enabled=true` + body logging (default on) is affected.
