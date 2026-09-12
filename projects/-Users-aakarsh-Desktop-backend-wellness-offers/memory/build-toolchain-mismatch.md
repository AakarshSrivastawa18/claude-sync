---
name: build-toolchain-mismatch
description: backend-wellness-offers local Gradle build is broken — neither the wrapper nor system gradle compiles
metadata: 
  node_type: memory
  type: project
  originSessionId: f6846ce5-b4a6-4f52-a90d-25529dda5049
---

In backend-wellness-offers, you cannot run a full local Gradle compile as of 2026-06-28:
- The committed wrapper pins Gradle 8.7 (`gradle/wrapper/gradle-wrapper.properties`), which **cannot run on the machine's Java 25** → `:common:compileJava` fails with `java.lang.ExceptionInInitializerError`.
- The system `gradle` is 9.4.1, but the project's `build.gradle` (line ~43) uses `sourceCompatibility`, a project property **removed in Gradle 9.x** → `Could not set unknown property 'sourceCompatibility'`.

**Why:** toolchain drift — CLAUDE.md says Gradle 9.4 + Java 25, but the wrapper was never bumped from 8.7 and build.gradle still uses the old DSL.

**How to apply:** Don't burn turns trying to `./gradlew` or `gradle` compile here. Rely on the IDE (Eclipse JDT) diagnostics emitted by the PostToolUse hook to validate Java edits — they use the full resolved classpath. Only attempt a real build if the user says the toolchain has been fixed.
