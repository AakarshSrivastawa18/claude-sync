---
name: oms-build-jdk17
description: backend-wellness-oms builds only on JDK 17 — default JDK 25 breaks Lombok (ExceptionInInitializerError in :common:compileJava); also two pre-existing failing test classes on on-prem-qa
metadata: 
  node_type: memory
  type: reference
  originSessionId: 9561e692-1b09-4239-a3b8-1966d99149d7
  modified: 2026-09-11T15:32:46.986Z
---

`backend-wellness-oms` (`sourceCompatibility = '17'`) fails to compile on the machine-default JDK 25 (Temurin) with `ExceptionInInitializerError` in `:common:compileJava` (old Lombok). Run gradle as:

```bash
JAVA_HOME=$(/usr/libexec/java_home -v 17) ./gradlew test
```

Also: on branch `on-prem-qa` (HEAD 159821d, Sep 2026), `GlobalSkuServiceTest` and `RatingServiceTest` fail pre-existing — verified identical failures with and without local changes (stash-run-unstash). Don't burn time attributing them to new work.

**compileTestJava blocker (verified Sep 11 2026):** committed test `src/test/java/com/onsurity/omsV2/controller/PaymentStatusNotificationControllerTest.java` (commit e080c44, present on on-prem-qa AND fix/http-connection-pooling) references `PaymentStatusNotificationController`, a class that has NEVER existed in git history on any branch → `:compileTestJava` fails everywhere, blocking ALL test runs. Workaround: `mv` the test file aside, run tests, `mv` it back. Also: `--tests` filters must be scoped to the root task (`./gradlew :test --tests ...`) or `:common:test` fails the build with "No tests found for given includes".
