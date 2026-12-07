# yarn.ewma.maxUniqueMessages — verification solution  <!-- file: cases/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`Log4jWarningErrorMetricsAppender.java:411`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/Log4jWarningErrorMetricsAppender.java#L411), `if (purgeInformation.size() > mapTargetSize)` in `ErrorAndWarningsCleanup.cleanupMessages` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-05 |
| Estimate | `positive`: the check trims the in-heap stores of distinct WARN/ERROR messages (`warnings`/`errors` maps and their purge sets) back to `maxUniqueMessages` entries per level, so under a flood of distinct messages the retained heap stays at roughly `maxUniqueMessages` (and at most about `2 × maxUniqueMessages`) entries per level. It caps how many messages are kept, not the total heap: each message keeps its own per-second timestamp map that only age-based purging trims, and messages logged without a throwable are not truncated (see A3). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: the log4j property `yarn.ewma.maxUniqueMessages`, passed to the appender as `log4j.appender.EWMA.maxUniqueMessages`, which ends up in the field `maxUniqueMessages` and reaches the check as the parameter `mapTargetSize`.
- Kind: a log4j configuration property (a `log4j.properties` variable that a JVM `-D` property can override). It is not a Hadoop `Configuration` key, so it has no entry in any `*-default.xml`.
- First declared:
  - [`log4j.properties:314-320`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/conf/log4j.properties#L314-L320): `yarn.ewma.maxUniqueMessages=250` at L316, wired at L320 as `log4j.appender.EWMA.maxUniqueMessages=${yarn.ewma.maxUniqueMessages}`.
  - Java side: the field is declared at [`Log4jWarningErrorMetricsAppender.java:98`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/Log4jWarningErrorMetricsAppender.java#L98). The no-argument constructor sets it to `250` (`:110`, `:141`), and log4j calls the bean setter `setMaxUniqueMessages` (`:374-376`).
- Unit: the number of distinct message strings, counted separately for each level (WARN and ERROR).
- Default: 250. The Java constant and the `log4j.properties` value are equal. When the properties file sets the value, the setter runs after the constructor, so the file's value wins.
- How to set it: edit `yarn.ewma.maxUniqueMessages` in `$HADOOP_CONF_DIR/log4j.properties`, or pass `-Dyarn.ewma.maxUniqueMessages=N` in the daemon's `*_OPTS`. log4j 1.2 / reload4j 1.2.22 (`hadoop-project/pom.xml:81`) `substVars` checks system properties before file properties. A daemon restart is needed, because log4j reads the file once at startup.
- Precondition: the appender exists only if `EWMA` is attached to the root logger. The shipped root logger is `INFO,console`, or `INFO,RFA` for daemons (`hadoop-functions.sh:904-905`, `:2736`). `EWMA` is not attached by default, so it must be enabled, for example with `HADOOP_DAEMON_ROOT_LOGGER=INFO,RFA,EWMA` (`hadoop-env.sh:211`).
- Read by: whichever daemon has `EWMA` on its root logger. The consumers are the ResourceManager, NodeManager and AHS/Timeline web UIs (`resourcemanager/webapp/NavBlock.java:45`, `nodemanager/webapp/NavBlock.java:47`, `applicationhistoryservice/webapp/NavBlock.java:44`, `server/webapp/ErrorsAndWarningsBlock.java:100,181`).

**A2. What it caps.**
- Resource: the daemon's own Java heap.
- Quantity compared: `purgeInformation.size()`, the number of `PurgeElement`s, one per distinct message, in `warningsPurgeInformation` or `errorsPurgeInformation` (`:92-93`). These are kept in step with the keys of the `warnings`/`errors` maps (`:88-89`).
- What each entry holds:
  - the message `String`, cut to 2048 chars only when the event carries a throwable (`:37`, `:153-157`);
  - a `HashMap` node;
  - a per-message `TreeMap<Long,Integer>` with one entry per distinct second in which the message occurred (`:185-197`);
  - a `PurgeElement` in a `TreeSet`.

**A3. Mechanism.**
1. `append` (`:150-178`) handles only WARN and ERROR events and calls `updateMessageDetails` (`:180-211`), which runs under `lock`.
2. A repeat of a known message adds or increments its per-second count (`:189-192`) and replaces its `PurgeElement` with one carrying the newer timestamp (`:193`, `:204`).
3. A new message adds a map entry (`:195-197`). If `map.size() > maxUniqueMessages * 2` (`:198`), the appender cancels the cleanup `Timer` and schedules an immediate `ErrorAndWarningsCleanup` on a new `Timer` thread (`:199-201`). That cleanup runs asynchronously, after the producer releases `lock`.
4. Periodic cleanup: the constructor schedules the first run (`:137-139`) and each run reschedules the next (`:390`). Each run calls `cleanupMessages` for both levels (`:384-386`).
5. `cleanupMessages` (`:396-421`):
   - First it removes every `PurgeElement` older than `messageAgeLimitSeconds` (`:400-408`).
   - Then comes **the check, [`:411`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/Log4jWarningErrorMetricsAppender.java#L411)**, `if (purgeInformation.size() > mapTargetSize)`.
   - True: it removes the `size - mapTargetSize` oldest elements and their map keys (`:412-418`), so the store shrinks to exactly `mapTargetSize`.
   - False: nothing more is removed.
6. Readers trigger a third enforcement point: when the web UI reads the store and `purgeInformation.size() > maxUniqueMessages`, `getElementsAndCounts` runs the same cleanup synchronously (`:323-328`).
7. Result: the steady state per level is at most `maxUniqueMessages`, rising to just over `2 × maxUniqueMessages` between cleanups. With both levels counted, the total is about 4× the setting at worst.

**Bypasses and overshoot.**
- (a) Asynchronous trigger. The cleanup triggered at `:201` runs after the producer leaves `lock`. In the meantime every further new message cancels the pending timer and creates a fresh one (`:199-200`). A cancelled task that has not started is discarded, so a fast producer can push the store past `2 × max` until the cleanup thread gets the lock. The overshoot is bounded only by scheduling.
- (b) Per-message timestamp maps are never trimmed by count or age. `cleanupCounts` (`:423-433`) trims only the global `*TimestampCount` maps. A message that repeats keeps a fresh `PurgeElement`, so it is never aged out, and its inner `TreeMap` grows by one entry for each distinct second it appears in. This growth is unbounded and independent of `maxUniqueMessages`.
- (c) Message length. A message logged without a throwable is not truncated (`:153-157`), so the size of one entry is unbounded.
- (d) Unit mismatch in `cleanupInterval`. The shipped file sets `cleanupInterval=300` (`log4j.properties:314,318`). The setter stores that raw value (`:358-360`), but the field is in milliseconds (`:138`, `:390`). So after the first run, which comes 300 s after construction, the periodic cleanup repeats every 300 ms, not every 300 s. This makes enforcement tighter, not looser.

**A4. Other consumers.**
- The global per-second count maps (`errorsTimestampCount`, `warningsTimestampCount`). They are bounded only by `messageAgeLimitSeconds`, at about 86,400 entries per level per day.
- The per-message timestamp maps (bypass b in A3).
- Every other heap consumer in the RM/NM. All of these are outside this constraint.

**A5. Evidence beyond the source.**
- The existing test `TestLog4jWarningErrorMetricsAppender.testPurge` (`hadoop-yarn-common/src/test/java/org/apache/hadoop/yarn/util/TestLog4jWarningErrorMetricsAppender.java:88-115`) shows that with max=2, three distinct messages leave 2 in the store.
- YARN-3459 (test fix; listed in `CHANGELOG.2.8.0.md:876`).
- Nothing else relied on.

## B. Verification solution

**B1. Claim under test.**
- With a flood of distinct WARN messages, the number of retained message entries per level settles at `maxUniqueMessages` and never exceeds about `2 × maxUniqueMessages` (plus a small asynchronous slop).
- Therefore the retained heap of the store scales with `maxUniqueMessages`, not with the number of messages logged.
- Secondary claim, which falls outside this cap: a single message repeated over many distinct seconds grows its timestamp map without bound, whatever `maxUniqueMessages` is.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven 3.3+.
- Copy `~/hadoop-3.4.2` to local disk, for example `/mydata/<run>/src`, and work only in the copy.
- Build: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common -am install -DskipTests`.
- Add `TestEwmaCap.java` to `hadoop-yarn-common/src/test/java/org/apache/hadoop/yarn/util/`. Putting it in the same package gives access to the package-private fields `warnings`, `warningsPurgeInformation` and `lock`.
- Run: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common test -Dtest=TestEwmaCap`. Leave the default surefire heap.

> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc91`).** Source copy with
> `copy-source.sh /mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1/src` (not a copy of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`,
> which already holds every 3.4.2 module; the test runs with `mvn -B test -Dtest=TestEwmaCap#<arm>` inside
> `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common` of the copy. The default surefire heap is kept (as B2a says); the test
> prints `maxMemory`, the GC names and the Java version. The test file lives in the run's copy only.

**B2b. Knobs.**
- `maxUniqueMessages` ∈ {10, 250 (the default), 2000}. These span two orders of magnitude, so a proportional relation stands out.
- Set it through the 3-argument constructor `new Log4jWarningErrorMetricsAppender(3600, 86400, N)`:
  - `cleanupInterval` = 3600 s, so no periodic run happens during the test and only the `:198` trigger and the check act;
  - `messageAgeLimitSeconds` = 86400, so age purging does not interfere.
- Positive control (no cap): the same workload with `N = Integer.MAX_VALUE / 2`, which keeps `N*2` from overflowing.

**B2c. Workload.**
- Test 1, distinct flood:
  - Attach the appender to the root logger, the same way the existing test does (`:47-54`).
  - Log K = 50,000 distinct WARN messages `"ewma-msg-" + i + "-" + pad`, with `pad` = 200 chars and no throwable.
  - K ≥ 25 × 2 × 2000, so every knob value goes past its `2 × max` trigger many times.
- Test 2, timestamp-map bypass (b):
  - Call `appender.doAppend(new LoggingEvent(fqcn, logger, t*1000, Level.WARN, "same-msg", null))` for t = 1..100,000. Each call uses a distinct synthetic second.
  - Use `maxUniqueMessages` = 10 and `messageAgeLimitSeconds = Long.MAX_VALUE/2000`, so that age purging never removes the message.

**B2d. Observables and instruments.**
- Test 1: after each `LOG.warn`, read `appender.warnings.size()` under `synchronized(appender.lock)` and record the peak.
- After the flood:
  - sleep 2 s, so the asynchronous cleanup thread can finish;
  - record `warnings.size()` and `warningsPurgeInformation.size()`;
  - call `getWarningMessagesAndCounts(Collections.singletonList(0L)).get(0).size()`.
- Optional heap reading: `MemoryMXBean` used heap after `System.gc()` ×3, before and after the flood.
- Test 2: `appender.warnings.get("same-msg").size()` and `warnings.size()`.
- Not observable directly: the exact moment the cleanup thread wins the lock.

**B2e. Procedure.**
1. Build as in B2a.
2. For each N, including the control, run Test 1 in a fresh appender, removing the previous one from the root logger.
3. Run Test 2.
4. Print one line per run: `N, K, peak, final_map, final_purge, ui_size, heapDeltaMB`.
5. Delete the test file from the copy when done.

> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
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

> **A9 (stage 4, 2026-12-05 14:50 MST, runbook defect 2 of run 1; claim, bands and rows unchanged) — B2d instrument.** In the
> second unit attempt (14:47:19–14:49:56 MST; start time corrected from 14:47:00 after the run, text only) the K = 0 baseline arm read D = 406,512 B against the A3 limit of 5 % of D(2000)
> (row U0, Invalid). Cause: the test kept its earlier histogram readings (each a map of about 1,000 classes, about 200 KB of
> `String`, `char[]`, `HashMap$Node` and `long[]`) alive in local variables, so the settled reading carried one and the
> after-UI reading two (+1,990 `HashMap$Node` and +2,006 `String` in the baseline). Fix: a histogram reading returns only the
> five counts it uses and drops the full map. The unit tier restarts from its beginning with all six arms; the second
> attempt's logs are kept as `logs/unit-attempt2/`.

**B2f. Predictions.**
- Test 1, settled store: `final_map = final_purge = ui_size = N` for N ∈ {10, 250, 2000}. Each tier is exactly N, because the cleanup at `:411-418` cuts the store to N, and N < K.
- Test 1, peak: `peak ≥ 2N+1`, and `peak ≤ 2N + slop`, where slop is expected to be < 1,000 for one producer thread.
- Test 1, control: `final = peak = 50,000`.
- Test 1, heap: `heapDeltaMB` roughly proportional to N. For example, at about 0.6 KB per entry, N=2000 is about 1.2 MB, against about 30 MB for the control.
- Test 2: inner map size = 100,000 and `warnings.size()` = 1. This growth is independent of N.
- What would refute the claim: `final` > N; or `peak` that grows with K rather than N; or (Test 2) an inner map ≤ N.

> **A3 (stage 4, 2026-12-05, before any reading) — B2f corrected and made into bands.** B2f's "final_map = final_purge = N"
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

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| final = N for every N; peak within (2N, 2N+slop]; control = K | The claim holds: the store is capped by `maxUniqueMessages`. |
| final > N, or final varies with K | The check at `:411` is not enforcing; the claim is refuted. |
| peak ≫ 2N and grows with K (cleanup starved by repeated `Timer.cancel`) | The cap holds only once the flood stops. Report this as overshoot (bypass a) and flag that the claim is only partly true. |
| Control does not reach K | The workload or attachment is broken; the result is inconclusive. |
| Test 2 inner map = 100,000 | Bypass (b) is confirmed: heap that this cap does not govern. |

> **A4 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or its test errored; baseline \|D\| > 5 % of D(2000) | Invalid — fix and re-run the tier |
> | U1 | positive control failed: control `settled_map` ≠ 50,000 or D(control) < 10 × D(2000) | Not confirmed — undetermined |
> | U2 | a capped arm has `ui_size` or `post_ui` > N, or `settled_map` > 2N + 1000 | Refuted — does not cap (enforcement broken) |
> | U3 | D(2000) < 2 × D(250), or D(2000) > 0.25 × D(control) | Refuted — does not cap (heap does not follow the cap) |
> | U4 | every A3 band holds (peaks included) **and** Test 2 `inner` = `inner_after_purge` = 100,000 | **Confirmed — caps only on some paths (bypass b)** |
> | U5 | every A3 band holds except a `peak` above 2N + 1000 (cleanup starved during the flood), and Test 2 as in U4 | **Confirmed — caps only on some paths (bypass a and b)**; B1's "never exceeds about 2×" sentence is recorded as missed in section D |
> | U6 | every A3 band of Test 1 holds; Test 2 `inner` ≤ N or cut by the age purge | Confirmed — caps (B1's secondary claim refuted; to section D) |
> | U7 | anything else (a band missed without U2/U3) | Not confirmed — undetermined |
>
> `caps only on some paths (bypass)` counts as `caps` for the outcome class (README "Outcome class").

**B2h. Controls.**
- The uncapped control shows that the workload does grow the store.
- The 3600 s interval and the 1-day age limit exclude periodic and age-based purging.
- A fresh appender per N.
- WARN level, which the appender records (`:160`).
- `doAppend` in Test 2 removes any dependence on wall-clock time.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, running a pseudo-distributed **YARN only**. No HDFS is needed: the RM runs with `fs.defaultFS=file:///` and no jobs.
- Build a distribution from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`. Unpack it to `/mydata/<run>/hadoop`.
- `etc/hadoop/hadoop-env.sh`:
  - `export HADOOP_LOG_DIR=/mydata/<run>/logs`
  - `export HADOOP_PID_DIR=/mydata/<run>/pids`
  - `export HADOOP_DAEMON_ROOT_LOGGER=INFO,RFA,EWMA`
  - `export HADOOP_HEAPSIZE_MAX=1g`
- `etc/hadoop/yarn-env.sh`: `export YARN_RESOURCEMANAGER_OPTS="-Dyarn.ewma.maxUniqueMessages=${EWMA_MAX} -Drm.audit.logger=WARN,EWMA"`.
  - Background: RMAuditLogger normally goes to `NullAppender` with additivity off (`log4j.properties:208-212`).
  - Within one `configure()` pass, the named appender `EWMA` is one shared instance (the log4j `PropertyConfigurator` registry).
- `yarn-site.xml`:
  - `yarn.resourcemanager.hostname=localhost`
  - `hadoop.tmp.dir=/mydata/<run>/tmp` (in `core-site.xml`)
  - `yarn.nodemanager.local-dirs` and `yarn.nodemanager.log-dirs` under `/mydata/<run>/`
- Daemons: RM only. Optionally an NM, which this workload does not need.

> **A5 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 /mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1/hadoop`); the
> configuration is `/mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1/conf` (`cp -r etc/hadoop`), with logs, PIDs and `hadoop.tmp.dir` under `/mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1`. SSH to localhost does not
> work on the nodes: the RM starts and stops with `yarn --daemon start|stop resourcemanager` (B3e steps 2.1 and 2.8, B4). No
> NodeManager. `hadoop-env.sh` also sets `JAVA_HOME` (JDK 8). `YARN_RESOURCEMANAGER_OPTS` is
> `-Dyarn.ewma.maxUniqueMessages=${EWMA_MAX} -Drm.audit.logger=WARN,EWMA,RMAUDIT`: the added `RMAUDIT` file appender writes
> every audit failure line to `rm-audit.log`, so the number of messages delivered is counted, not assumed. Checked after each
> start: the RM command line holds `-Dhadoop.root.logger=INFO,RFA,EWMA` and the arm's `-Dyarn.ewma.maxUniqueMessages`.

**B3b. Knobs.**
- `EWMA_MAX` ∈ {250 (the default), 5000}, set through `-Dyarn.ewma.maxUniqueMessages` in `YARN_RESOURCEMANAGER_OPTS`.
- A restart is needed for each value.
- Positive control: `EWMA_MAX=1000000`, which in effect removes the cap.

**B3c. Workload.**
- Driver: a small client, run as `java -cp $(yarn classpath):. KillAbsent 100000`. It calls `YarnClient.killApplication(ApplicationId.newInstance(1, i))` for i = 1..100,000 and ignores the `ApplicationNotFoundException`. This is the normal RPC client path (`YarnClientImpl.java:543-560`).
- RM side: for each call, `ClientRMService.forceKillApplication` (`ClientRMService.java:794-800`) logs `RMAuditLogger.logFailure` at WARN (`RMAuditLogger.java:469-475`) with the appId in it. So every call produces a distinct WARN message of about 200 chars.
- Volume: 100,000 messages is at least 10 × 2 × 5000, so every cap value is crossed many times.
- Duration: a few minutes. Run the whole workload within the first 300 s after RM start, so that only the `:198`/`:411` path acts, then repeat after 300 s, when the 300 ms periodic cleanup is active (A3 d).

**B3d. Observables and instruments.**
- On the RM pid, `jmap -histo:live <pid> | grep -E 'Log4jWarningErrorMetricsAppender\$PurgeElement'`. This gives the instance count, which equals the retained distinct messages across both levels, plus their bytes.
- Take samples every 5 s during the flood (note that `:live` forces a full GC) and once 10 s after it ends.
- Heap: `jstat -gc <pid> 5s`, reading old-gen used after full GCs.
- Cross-check: the RM web UI `http://localhost:8088/cluster/errors-and-warnings`. The rendered row count equals the store size, and rendering also triggers `:323`.
- Not observable directly: the size of each message string.

**B3e. Procedure.**
1. Copy the tree, build, unpack, and configure as in B3a.
2. For each `EWMA_MAX` (250, 5000, control):
   1. `yarn --daemon start resourcemanager`.
   2. Wait for port 8032.
   3. Take a baseline `jmap -histo:live`.
   4. Run the driver while sampling.
   5. Take the post-flood samples.
   6. Wait 310 s and run the driver again with i offset by 100,000. Sample again.
   7. Open the errors-and-warnings page once and record its row count.
   8. `yarn --daemon stop resourcemanager`.
   9. Run `jps` and confirm that no ResourceManager is left.

> **A6 (stage 4, 2026-12-05, before any reading) — B3c–B3e made decidable; the phase premise corrected.**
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

**B3f. Predictions.**
- `PurgeElement` count after the flood settles: about `EWMA_MAX`, plus the few ERROR/WARN messages unrelated to the flood. That is ≈ 250 for 250 and ≈ 5000 for 5000.
- During-flood samples: ≤ about `2 × EWMA_MAX` + slop.
- Control: ≈ 100,000 after the first flood and ≈ 200,000 after the second.
- Retained bytes (`PurgeElement` plus strings, from the histogram): at least 10× larger for 5000 than for 250, and the control larger still.
- What would refute the claim: a count after settling that tracks the number of messages sent rather than `EWMA_MAX`.

> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands.** E = the RM's unrelated WARN/ERROR messages (≤ 20 expected).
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

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Count ≈ EWMA_MAX per setting; control ≈ messages sent | The cap governs retained heap; the claim is confirmed. |
| Count ≈ messages sent for 250 and 5000 alike | The cap is not effective; the claim is refuted. |
| Count ≈ 0 in every run, including the control | `EWMA` was not attached, or the audit WARNs did not reach it. Not confirmed: fix the B3a wiring. |
| Count capped only after the flood, far above 2× during it | Asynchronous overshoot (bypass a): the cap holds eventually but not instantaneously. |

**B3h. Controls.**
- The uncapped control proves that the workload reaches the store.
- The baseline histogram before the flood.
- The same driver and count in every run.
- Two time phases, before and after 300 s, separate the immediate trigger from the periodic cleanup.

**B4. Risks and cleanup.**
- Only local `/mydata/<run>` is used. Logs are small, and the RFA in `log4j.properties` caps `hadoop.log.maxfilesize` × backups.
- Ports 8030-8033 and 8088 must be free. Check with `ss -ltn` first.
- After the runs:
  - `yarn --daemon stop resourcemanager` (and the nodemanager, if one was started);
  - `jps` shows no RM or NM;
  - kill any leftover driver JVM;
  - `rm -rf /mydata/<run>/{tmp,logs,pids}`.
- In the unit tier, delete the added test file from the copied tree. Never touch the shared source.

## C. Sources read

- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/Log4jWarningErrorMetricsAppender.java`
- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/test/java/org/apache/hadoop/yarn/util/TestLog4jWarningErrorMetricsAppender.java`
- `hadoop-common-project/hadoop-common/src/main/conf/log4j.properties`
- `hadoop-common-project/hadoop-common/src/main/conf/hadoop-env.sh`
- `hadoop-common-project/hadoop-common/src/main/bin/hadoop-functions.sh`
- `hadoop-project/pom.xml`
- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/webapp/ErrorsAndWarningsBlock.java`
- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/ClientRMService.java`
- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/RMAuditLogger.java`
- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-client/src/main/java/org/apache/hadoop/yarn/client/api/impl/YarnClientImpl.java`
- `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-client/src/main/java/org/apache/hadoop/yarn/client/cli/ApplicationCLI.java` (grep only)
- `hadoop-yarn-project/hadoop-yarn/bin/yarn-config.sh` (grep only)
- `hadoop-yarn-project/hadoop-yarn/conf/yarn-env.cmd` (grep only)
- RM, NM and AHS `webapp/NavBlock.java` (grep only)
- `hadoop-common-project/hadoop-common/src/site/markdown/release/2.8.0/CHANGELOG.2.8.0.md` (grep only)

## D. Stage-4 feedback

**2026-12-05 — stage 4, run 1 on `pc91` (Jingsong), results `~/writeup-hadoop/out/o59/results.md`.** Unit **Not confirmed —
undetermined** (U7); cluster **Confirmed — caps** (K5); outcome class **undetermined** (owner call open: **true positive** if the
overshoot-sized hash table is read as part of bypass a). Not committed by the worker (case file and results outside the repository;
repository HEAD at the run `6c4adb532`).

- **Amendments before run 1:** A1–A8 (node paths and `--daemon` start, one JVM per unit arm, histogram live bytes as the heap
  instrument, a dedicated logger, the B2f correction below, bands, complete conclusions tables, an `RMAUDIT` file to count delivered
  messages, the B3c phase premise corrected). **Runbook defect 2 (A9):** the unit K = 0 arm read D = 406 KB because the test held
  its earlier histogram maps; fixed, unit tier restarted; bands unchanged. (Defect 1 was in the harness only: `mvn -o` could not
  load the JUnit 5 surefire provider.)
- **B2f "final = N" was wrong (A3):** with a 3600 s interval only the `:198` trigger cuts the store during a flood, and it fires
  only above 2N, so the store left by a flood lies in [N, 2N] (3,169 at N = 2000) until a reader's `:323` cleanup cuts it to N.
- **B1's peak sentence missed (unit):** a single fast producer pushed the store to 12,290–12,296 entries at N = 10 and 250 and to
  6,219 at N = 2000 before the asynchronous cleanup got the lock (each new message above 2N cancels the pending `Timer` and starts a
  new one). The `warnings` `HashMap` keeps a bucket table sized for that peak (131 KB at N = 250), which is why D(2000)/D(250) came out
  4.64 against the frozen [5, 13]; without the table term the ratio is 7.70 and b ≈ 0.68–0.71 KB per entry (the filed ~0.6 KB holds).
- **Bypass (b) confirmed (unit):** one message at 100,000 distinct seconds keeps a 100,000-entry map, unchanged by an age purge with
  a cutoff past half of them.
- **Cluster:** at 250 / 5000 the RM kept exactly 250 / 5000 messages of 200,000 delivered (oldest evicted), the control 200,002
  (131 MB); the heap difference 5000 − 250 was 3.08 MB against 3.15 MB predicted from the control's 664 B per entry.
- **A3 (d) / B3c:** the 300 ms period does not wait for the first 300-s run: the first `:198` trigger's cleanup reschedules at
  `cleanupInterval` (`:390`), so from then on the RM cleans every 300 ms (A6). The two-phase design of B3c does not separate the
  trigger path from the periodic one.
- **B2a/B3a:** do not `-am install` into the shared `~/.m2`; start the RM with `yarn --daemon` (no SSH to localhost); the JUnit 5
  surefire provider needs Maven Central on a fresh `~/.m2` (no `mvn -o`).
