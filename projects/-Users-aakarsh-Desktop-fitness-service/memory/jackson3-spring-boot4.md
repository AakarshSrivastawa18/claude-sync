---
name: jackson3-spring-boot4
description: "fitness-service runs Spring Boot 4 / Jackson 3 — custom deserializers must use tools.jackson.*, not com.fasterxml.jackson.databind.*"
metadata: 
  node_type: memory
  type: project
  originSessionId: fe977a51-201c-49f7-bb8d-78a5d0ab6e0d
---

`fitness-service` is on **Spring Boot 4.0.2 / Spring 7**, which uses **Jackson 3** (`tools.jackson.core:jackson-databind:3.0.4`) as the JSON binding for `RestClient` message converters (and Spring MVC). Jackson 2 (`com.fasterxml.jackson.core:jackson-databind:2.20.x`) is also on the classpath transitively, so code compiles fine against either — but the runtime mapper is Jackson 3.

**Why:** A custom deserializer or `@JsonDeserialize` written with Jackson 2 **databind** types is *silently ignored* by the Jackson 3 mapper — no error, it just falls back to the default deserializer. This caused a confirm-flow 500 (`MismatchedInputException: Cannot deserialize String from Array`) on the Fitpass `activate-membership` response whose `message` field is string-or-array.

**How to apply:** For custom JSON binding in this repo use Jackson 3:
- `tools.jackson.databind.ValueDeserializer<T>` (Jackson 3's rename of `JsonDeserializer`)
- `tools.jackson.databind.annotation.JsonDeserialize` (NOT `com.fasterxml.jackson.databind.annotation.*`)
- `deserialize(...)` throws unchecked `tools.jackson.core.JacksonException`; read the tree via `ctxt.readTree(p)`
- `JsonNode.asText()` is deprecated → use `asString()`
- BUT `@JsonIgnoreProperties`, `@JsonProperty`, etc. (jackson-annotations) stay on `com.fasterxml.jackson.annotation.*` — that artifact is shared by both v2 and v3.

Example: `StringOrArrayDeserializer.java` + `FitpassEnrollmentResponse.java`.
