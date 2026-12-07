#!/usr/bin/env python3
"""Insert the stage-4 audit amendments A1-A8 (2026-12-05) into the o59 working case file, before the freeze."""
import sys
R = "/mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1"
f = sys.argv[1]
s = open(f, encoding="utf-8").read()

A = {}
A["**B2b. Knobs.**"] = f"""> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc91`).** Source copy with
> `copy-source.sh {R}/src` (not a copy of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`,
> which already holds every 3.4.2 module; the test runs with `mvn -B test -Dtest=TestEwmaCap#<arm>` inside
> `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common` of the copy. The default surefire heap is kept (as B2a says); the test
> prints `maxMemory`, the GC names and the Java version. The test file lives in the run's copy only.

"""
A["**B2f. Predictions.**"] = """> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
> - **One JVM per arm** (one `mvn -B test -Dtest=TestEwmaCap#<arm>` per arm), because before/after heap readings in a shared JVM
>   carry earlier arms' objects. Arms, in this order: `testBaseline` (N = 250, K = 0), `testCap10`, `testCap250`, `testCap2000`,
>   `testControl` (N = `Integer.MAX_VALUE / 2`), `testRepeatBypass` (Test 2). Every Test-1 arm uses
>   `new Log4jWarningErrorMetricsAppender(3600, 86400, N)`.
> - **Logger:** the appender is attached to a dedicated log4j logger `ewma.flood` (level WARN, additivity off, no other
>   appender), not to the root logger, and the flood calls `LOG.warn(msg)` on it. The path into the appender is the same
>   (`Category.callAppenders` → `AppenderSkeleton.doAppend` → `append`); the root logger's stdout appender would otherwise
>   write 50,000 × 220 chars per arm into the test output.
> - **Inside each JVM:** warm-up (an appender with N = 5 gets 200 distinct WARNs and one UI read, so the classes, a `Timer`
>   and the cleanup path are loaded; its timer is cancelled and it is dropped), then the arm's appender is created and
>   attached, then the readings: **before**; the flood (peak = `warnings.size()` under `lock` after every call, as B2d);
>   sleep 2 s; **settled** (`warnings.size()`, `warningsPurgeInformation.size()` under `lock`, and a histogram); the UI read
>   `getWarningMessagesAndCounts([0L]).get(0).size()` = `ui_size`, then `warnings.size()` again (`post_ui`) and a histogram
>   **after-UI**. A histogram = `System.gc()` + `System.runFinalization()` ×3, then `jcmd <own pid> GC.class_histogram`
>   (forces a full GC): instance counts of `Log4jWarningErrorMetricsAppender$PurgeElement`, `java.util.TreeMap`,
>   `java.util.TreeMap$Entry`, `java.util.HashMap$Node` and the `Total` bytes. One histogram is taken at JVM start and one
>   discarded ("settle") right before **before**.
> - **Heap delta** D = histogram `Total` after-UI − before (live bytes after a full GC, same JVM); the `MemoryMXBean` delta
>   (used heap after `System.gc()` ×3) is printed as the secondary B2d reading. b = D / `ui_size`.
> - **Test 2** (`testRepeatBypass`) as B2c, plus one step: after the 100,000 calls, an age purge
>   `new ErrorAndWarningsCleanup().cleanupMessages(warnings, warningsPurgeInformation, 50000L, 10)` (every second before
>   50,000 is older than the cutoff), then the inner map size again (`inner_after_purge`), `warnings.size()` and
>   `warningsTimestampCount.size()`; histograms before and after.
> - Output: one line per arm `EWMA,<arm>,N,K,peak,settled_map,settled_purge,ui_size,post_ui,pe0,pe1,tm0,tm1,tme0,tme1,hn0,hn1,total0,total1,D,used0,used1,Du,b,floodMs,maxMemory,gc`
>   (`0` = before, `1` = after-UI; the settled histogram is printed as `EWMA-SETTLED,...`), and for Test 2
>   `EWMA2,inner,inner_after_purge,warnings,tsCount,total0,total1,D`. Each arm's appender timer is cancelled at the end.
> - Wall-clock cap 10 min per arm (`timeout`).

"""
A["**B2g. Readings.**"] = """> **A3 (stage 4, 2026-12-05, before any reading) — B2f corrected and made into bands.** B2f's "final_map = final_purge = N"
> does not follow from the code: with `cleanupInterval` = 3600 s only the `:198` trigger cuts the store during the flood,
> and it fires only while the store holds more than 2N entries. After the last trigger's cleanup the flood keeps adding
> entries, so the store left by the flood holds between N and 2N entries (where in that range depends on K and on the
> slop), until a reader runs the `:323` cleanup, which cuts it to exactly N. Bands (decided from the source, before any
> reading):
> - Capped arms (N = 10, 250, 2000): `peak` ∈ [2N + 1, 2N + 1000]; `settled_map` = `settled_purge` ∈ [N, 2N];
>   `ui_size` = `post_ui` = N exactly; live `PurgeElement` after-UI ∈ [N, N + 5].
> - Control (N = `Integer.MAX_VALUE / 2`): `peak` = `settled_map` = `ui_size` = 50,000; live `PurgeElement` after-UI ∈
>   [50,000, 50,005].
> - Heap: D(2000)/D(250) ∈ [5, 13] (8 expected; the wide band allows ±70 KB of noise on D(250) ≈ 0.2 MB); D(control)/D(2000)
>   ∈ [18, 32] (25 expected). The filed size, about 0.6 KB per entry, is not a criterion: a b outside 0.3–1.2 KB is recorded in
>   section D. N = 10 is checked by its counts only (its D, about 7 KB, is below the instrument noise).
> - Baseline (K = 0): |D| ≤ 5 % of D(2000).
> - Test 2: `inner` = `inner_after_purge` = 100,000; `warnings.size()` = 1.

"""
A["**B2h. Controls.**"] = """> **A4 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or its test errored; baseline \\|D\\| > 5 % of D(2000) | Invalid — fix and re-run the tier |
> | U1 | positive control failed: control `settled_map` ≠ 50,000 or D(control) < 10 × D(2000) | Not confirmed — undetermined |
> | U2 | a capped arm has `ui_size` or `post_ui` > N, or `settled_map` > 2N + 1000 | Refuted — does not cap (enforcement broken) |
> | U3 | D(2000) < 2 × D(250), or D(2000) > 0.25 × D(control) | Refuted — does not cap (heap does not follow the cap) |
> | U4 | every A3 band holds (peaks included) **and** Test 2 `inner` = `inner_after_purge` = 100,000 | **Confirmed — caps only on some paths (bypass b)** |
> | U5 | every A3 band holds except a `peak` above 2N + 1000 (cleanup starved during the flood), and Test 2 as in U4 | **Confirmed — caps only on some paths (bypass a and b)**; B1's "never exceeds about 2×" sentence is recorded as missed in section D |
> | U6 | every A3 band of Test 1 holds; Test 2 `inner` ≤ N or cut by the age purge | Confirmed — caps (B1's secondary claim refuted; to section D) |
> | U7 | anything else (a band missed without U2/U3) | Not confirmed — undetermined |
>
> `caps only on some paths (bypass)` counts as `caps` for the outcome class (README "Outcome class").

"""
A["**B3b. Knobs.**"] = f"""> **A5 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 {R}/hadoop`); the
> configuration is `{R}/conf` (`cp -r etc/hadoop`), with logs, PIDs and `hadoop.tmp.dir` under `{R}`. SSH to localhost does not
> work on the nodes: the RM starts and stops with `yarn --daemon start|stop resourcemanager` (B3e steps 2.1 and 2.8, B4). No
> NodeManager. `hadoop-env.sh` also sets `JAVA_HOME` (JDK 8). `YARN_RESOURCEMANAGER_OPTS` is
> `-Dyarn.ewma.maxUniqueMessages=${{EWMA_MAX}} -Drm.audit.logger=WARN,EWMA,RMAUDIT`: the added `RMAUDIT` file appender writes
> every audit failure line to `rm-audit.log`, so the number of messages delivered is counted, not assumed. Checked after each
> start: the RM command line holds `-Dhadoop.root.logger=INFO,RFA,EWMA` and the arm's `-Dyarn.ewma.maxUniqueMessages`.

"""
A["**B3f. Predictions.**"] = """> **A6 (stage 4, 2026-12-05, before any reading) — B3c–B3e made decidable; the phase premise corrected.**
> - **Correction to B3c/B3h ("only the `:198`/`:411` path acts in the first 300 s").** The `:198` trigger schedules a cleanup
>   whose `run()` reschedules the next one at `cleanupInterval` (`:390`), which log4j has set to 300 ms (A3 d). So from the
>   first trigger on (at 2 × `EWMA_MAX` + 1 distinct messages, early in flood 1) the periodic cleanup runs every 300 ms in the
>   capped arms, and within a second of a flood the WARN store is cut to exactly `EWMA_MAX`. In the control no trigger fires;
>   its periodic chain starts with the constructor's task 300 s after the RM starts and cuts nothing (1,000,000 is never
>   exceeded). The two floods are kept as written: the second, at least 310 s after the first ends, runs after the
>   constructor's task in every arm and doubles the control's store.
> - **Driver** `KillAbsent.java` as B3c (one thread, `YarnClient` with the run's `HADOOP_CONF_DIR`), args `<from> <to>`; it counts
>   `ApplicationNotFoundException`s and any other exception by class, prints progress every 10,000 calls and a final
>   `KA-DONE` line. Each flood has a 20-min timeout.
> - **Readings per arm** (all from `cluster-run.sh`, logged): after the RM's port 8032 opens (wait ≤ 120 s), 60 s, then two
>   baseline histograms 10 s apart (the second is **baseline**); during each flood a sampler every 5 s (`jcmd <pid>
>   GC.class_histogram`, the `PurgeElement` count); **settled1** = a histogram 10 s after flood 1 ends; then wait until 310 s after
>   flood 1 ended; flood 2 (ids 100,001–200,000) with the sampler; **settled2** = a histogram 10 s after it; then
>   `curl http://localhost:8088/cluster/errors-and-warnings?cutoff=86400` (page saved; its `Warning`/`Error` rows counted as a
>   cross-check); **after-UI** = a histogram. A histogram records the `PurgeElement` count, the `Total` bytes and the bytes of
>   `[C`, `java.lang.String`, `java.util.TreeMap$Entry`, `java.util.HashMap$Node`. `jstat -gc <pid> 5s` runs for the whole arm (secondary).
>   The `rm-audit.log` lines with `Trying to kill an absent application` are counted after each flood.
> - **Heap delta** D(reading) = histogram `Total`(reading) − `Total`(baseline), same RM; b = D(control, settled1) / 100,000.

"""
A["**B3g. Readings.**"] = """> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands.** E = the RM's unrelated WARN/ERROR messages (≤ 20 expected).
> - Delivery: `rm-audit.log` gains exactly 100,000 failure lines per flood in every arm; the driver reports 100,000
>   `ApplicationNotFoundException`s and no other exception.
> - Capped arms (250, 5000): `PurgeElement` at settled1, settled2 and after-UI ∈ [EWMA_MAX, EWMA_MAX + 20]; every during-flood
>   sample ≤ 2 × EWMA_MAX + 1021 (the unit tier's slop of 1000, plus E).
> - Control (1,000,000): settled1 ∈ [100,000, 100,020]; settled2 and after-UI ∈ [200,000, 200,020].
> - Heap: D(control, settled2)/D(control, settled1) ∈ [1.6, 2.4]; D(control, settled1) ≥ 10 × max(D(5000, settled2), 1 MiB);
>   D(250, settled2) and D(5000, settled2) each ≤ 0.1 × D(control, settled1). D(5000) − D(250) (expected about 4,750 × b) is
>   recorded, not a criterion (it is near the RM's heap noise).
>
> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | the RM did not open port 8032 within 120 s; a flood delivered ≠ 100,000 audit lines; a baseline or settled histogram missing | Invalid — fix and re-run the tier |
> | K1 | control settled1 < 50,000 (`EWMA` not attached, or the audit WARNs do not reach it) | Invalid — fix the B3a wiring and re-run the tier |
> | K2 | positive control failed otherwise: control settled1 or settled2 outside its A7 band, or a control heap band missed | Not confirmed — undetermined |
> | K3 | a capped arm's settled count > 2 × EWMA_MAX + 20, or ≥ half the messages sent | Refuted — does not cap |
> | K4 | D(capped, settled2) > 0.25 × D(control, settled1) | Refuted — does not cap (heap does not follow the cap) |
> | K5 | every A7 band holds | **Confirmed — caps** |
> | K6 | every A7 band holds except a during-flood sample above 2 × EWMA_MAX + 1021 | **Confirmed — caps only on some paths (bypass a)** |
> | K7 | anything else (for example a settled count in (EWMA_MAX + 20, 2 × EWMA_MAX + 20]) | Not confirmed — undetermined |

"""
for anchor, text in A.items():
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)
open(f, "w", encoding="utf-8").write(s)
print("inserted", len(A), "amendments")
