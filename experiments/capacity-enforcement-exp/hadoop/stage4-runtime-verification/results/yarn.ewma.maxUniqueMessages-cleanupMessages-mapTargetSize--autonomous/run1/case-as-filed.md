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

**B2f. Predictions.**
- Test 1, settled store: `final_map = final_purge = ui_size = N` for N ∈ {10, 250, 2000}. Each tier is exactly N, because the cleanup at `:411-418` cuts the store to N, and N < K.
- Test 1, peak: `peak ≥ 2N+1`, and `peak ≤ 2N + slop`, where slop is expected to be < 1,000 for one producer thread.
- Test 1, control: `final = peak = 50,000`.
- Test 1, heap: `heapDeltaMB` roughly proportional to N. For example, at about 0.6 KB per entry, N=2000 is about 1.2 MB, against about 30 MB for the control.
- Test 2: inner map size = 100,000 and `warnings.size()` = 1. This growth is independent of N.
- What would refute the claim: `final` > N; or `peak` that grows with K rather than N; or (Test 2) an inner map ≤ N.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| final = N for every N; peak within (2N, 2N+slop]; control = K | The claim holds: the store is capped by `maxUniqueMessages`. |
| final > N, or final varies with K | The check at `:411` is not enforcing; the claim is refuted. |
| peak ≫ 2N and grows with K (cleanup starved by repeated `Timer.cancel`) | The cap holds only once the flood stops. Report this as overshoot (bypass a) and flag that the claim is only partly true. |
| Control does not reach K | The workload or attachment is broken; the result is inconclusive. |
| Test 2 inner map = 100,000 | Bypass (b) is confirmed: heap that this cap does not govern. |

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

**B3f. Predictions.**
- `PurgeElement` count after the flood settles: about `EWMA_MAX`, plus the few ERROR/WARN messages unrelated to the flood. That is ≈ 250 for 250 and ≈ 5000 for 5000.
- During-flood samples: ≤ about `2 × EWMA_MAX` + slop.
- Control: ≈ 100,000 after the first flood and ≈ 200,000 after the second.
- Retained bytes (`PurgeElement` plus strings, from the histogram): at least 10× larger for 5000 than for 250, and the control larger still.
- What would refute the claim: a count after settling that tracks the number of messages sent rather than `EWMA_MAX`.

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

none yet
