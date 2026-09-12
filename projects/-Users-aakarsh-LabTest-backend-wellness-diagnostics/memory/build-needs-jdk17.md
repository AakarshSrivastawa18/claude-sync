---
name: build-needs-jdk17
description: "backend-wellness-diagnostics must be compiled with JDK 17, not JDK 25"
metadata: 
  node_type: memory
  type: project
  originSessionId: 027d9ea8-0893-4786-934d-5769835de586
---

`./gradlew compileJava` (and tests) FAIL on JDK 25 with `java.lang.ExceptionInInitializerError` from Lombok's annotation processor. `build.gradle` sets `sourceCompatibility = '17'` but pins NO Java toolchain, so Gradle drives the compile with whatever JDK is on PATH (currently Temurin 25), which this Lombok version can't initialize against.

**Workaround (no file changes needed):** compile/test with the locally-installed Corretto 17:
`./gradlew compileJava -Dorg.gradle.java.home=/Users/aakarsh/Library/Java/JavaVirtualMachines/corretto-17.0.15/Contents/Home`

A real code error shows as `cannot find symbol`; an `ExceptionInInitializerError` at the annotation-processing phase is this toolchain mismatch, not your code. A proper fix would be pinning a Java 17 toolchain in build.gradle.
