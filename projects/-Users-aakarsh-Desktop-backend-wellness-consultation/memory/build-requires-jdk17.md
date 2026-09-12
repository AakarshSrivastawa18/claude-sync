---
name: build-requires-jdk17
description: "backend-wellness-consultation must be built with JDK 17, not JDK 25, or Lombok breaks the compile"
metadata: 
  node_type: memory
  type: project
  originSessionId: 079478fa-97fe-43f5-bb33-7719bcce10aa
---

Building `backend-wellness-consultation` (and its `common` module) with **JDK 25** fails at `:common:compileJava` with `java.lang.ExceptionInInitializerError` thrown by the Lombok annotation processor — Lombok can't initialize against JDK 25's locked-down `com.sun.tools.javac` internals.

Root cause: `build.gradle` sets `sourceCompatibility = '17'` but defines **no Java toolchain**, so Gradle compiles with whatever JDK the daemon launched on. If `JAVA_HOME` is JDK 25 (Temurin 25 is the machine default), the compile dies.

**How to apply:** build/compile with JDK 17, e.g. `JAVA_HOME=$(/usr/libexec/java_home -v 17) ./gradlew compileJava`. Note this contradicts the "Java 25" line in CLAUDE.md — 25 is the runtime target story, but the actual compile must run on 17 until a `toolchain { languageVersion = JavaLanguageVersion.of(17) }` block is added to build.gradle.
