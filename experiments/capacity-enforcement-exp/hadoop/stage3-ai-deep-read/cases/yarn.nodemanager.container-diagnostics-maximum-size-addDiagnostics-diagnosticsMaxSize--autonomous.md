# yarn.nodemanager.container-diagnostics-maximum-size — verification solution  <!-- file: cases/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ContainerImpl.java:1101`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/ContainerImpl.java#L1101) — `if (diagnostics.length() > diagnosticsMaxSize)` in `ContainerImpl.addDiagnostics` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-05 |
| Estimate | `positive` — after every append the per-container diagnostics `StringBuilder` held in the NodeManager heap (and rewritten to the NM state store) is trimmed to the last `diagnosticsMaxSize` characters, so its retained length is capped by the key; overshoot is bounded by one appended chunk, and the default (10000 chars, ~20 KB per container on JDK 8) makes it small-scale memory. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `yarn.nodemanager.container-diagnostics-maximum-size` (constant `YarnConfiguration.NM_CONTAINER_DIAGNOSTICS_MAXIMUM_SIZE` = `NM_PREFIX + "container-diagnostics-maximum-size"`).
- Kind: configuration key (int).
- Declared: [`YarnConfiguration.java:1487-1489`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L1487-L1489); `yarn-default.xml:2548-2553` ("Maximum size of contain's diagnostics to keep for relaunching container case", value `10000`).
- Unit: characters (UTF-16 code units, `StringBuilder.length()`), not bytes.
- Default: 10000; Java constant `DEFAULT_NM_CONTAINER_DIAGNOSTICS_MAXIMUM_SIZE = 10000` (`YarnConfiguration.java:1489`) and `yarn-default.xml` agree.
- Set in: `yarn-site.xml` on the NodeManager. Read once per container in the `ContainerImpl` constructor (`ContainerImpl.java:235-237`) from the NM daemon `conf`; a change needs an NM restart (no reconfiguration path), and applies to containers created after the restart.
- Read by: NodeManager (`ContainerImpl`, one instance per container on that node).

**A2. What it caps.** NodeManager heap: the per-container `StringBuilder diagnostics` field (`ContainerImpl.java:175`, created at `:240`) and, through it, the value written to the NM state store under key `ContainerManager/containers/<id>/diagnostics` (NM recovery LevelDB on local disk, `NMLeveldbStateStoreService.java:545-554`). Quantity compared: `diagnostics.length()` (character count) vs `diagnosticsMaxSize`.

**A3. Mechanism.**
1. `ContainerImpl` constructor reads the key into `diagnosticsMaxSize` (`ContainerImpl.java:235-237`).
2. Every diagnostic is added via `addDiagnostics(String...)` (`ContainerImpl.java:1097-1110`): each argument is appended prefixed with a `[yyyy-MM-dd HH:mm:ss.SSS]` timestamp (`:1098-1100`).
3. The check [`ContainerImpl.java:1101`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/ContainerImpl.java#L1101): if `length > diagnosticsMaxSize`, the oldest characters are deleted so exactly the last `diagnosticsMaxSize` remain (`:1102`). Otherwise nothing.
4. The (trimmed) builder is then persisted: `stateStore.storeContainerDiagnostics(containerId, diagnostics)` (`:1105`) → LevelDB `db.put(key, diagnostics.toString())` (`NMLeveldbStateStoreService.java:553`); with recovery disabled it is `NMNullStateStoreService` (no-op, `:93`).
5. Consumers read the whole builder: `cloneAndGetContainerStatus()` (`:870`, NM REST/RPC, heartbeat to RM) and `getNMContainerStatus()` (`:890`, NM re-registration).

Growth sources (all via `addDiagnostics`): exit-with-failure (`:1666`), retry-failure per relaunch attempt (`:1698-1700`), kill (`:1871`, `:1911`, `:2002`), diagnostics-update events from executors/launcher/cleanup (`:2122`; senders `ContainerLaunch.java:902`, `ContainerCleanup.java:159`, `DefaultContainerExecutor.java:384-387`, `LinuxContainerExecutor.java:657-667`, `ContainerExecutor.java:900`), pause/resume (`:2140`, `:2176`). The exit diagnostic carries the tail of the container's stderr, up to `yarn.nodemanager.container.stderr.tail.bytes` (default 4096, `YarnConfiguration.java:2887-2890`; `ContainerLaunch.java:724-745`). The unbounded-growth case the key targets is a container with a retry policy (`RetryFailureTransition`, `:1688-1712`) relaunched many times, possibly `RETRY_FOREVER` (`ContainerRetryContext.java:64`, `ContainerImpl.java:1735`): each attempt appends ~stderr-tail bytes.

Bypasses / overshoot:
- The check runs after the append, so the builder transiently holds `max + len(chunk)` characters; one huge chunk is fully materialized first.
- `StringBuilder.delete` does not shrink the backing array; the retained `char[]` capacity is the high-water mark (≈ up to `2·(max + largest chunk) + 2` chars from doubling growth), not `max`. Memory is still bounded, but by more than `max`.
- Recovered containers: `this.diagnostics.append(rcs.getDiagnostics())` (`ContainerImpl.java:311`) is not trimmed until the next `addDiagnostics`; if the key was lowered across a restart, the recovered value can exceed the new cap until then.
- The cap is per container; total memory scales with the number of `ContainerImpl` objects the NM keeps (running plus recently completed ones, cf. `NodeStatusUpdaterImpl.java:237-240`).

**A4. Other consumers.** Copies of the string leave the cap's control: each `cloneAndGetContainerStatus()` / `getNMContainerStatus()` creates a new `String` (transient NM heap, `:870`, `:890`); the RM receives the diagnostics in container statuses (RM heap, separate limits); LevelDB keeps old versions until compaction (`yarn.nodemanager.recovery.compaction-interval-secs`, `yarn-default.xml:2641`). The per-attempt `diagnosticInfo` builder in `ContainerLaunch.handleContainerExitCode` (`ContainerLaunch.java:686-700`) is bounded by the stderr-tail key, not by this one.

**A5. Evidence beyond the source.** JDK 8 `AbstractStringBuilder.delete`/`trimToSize` javadoc (delete keeps capacity; only `trimToSize` reduces it): https://docs.oracle.com/javase/8/docs/api/java/lang/StringBuilder.html. No test in the tree sets the key (grep over `hadoop-yarn-project` test sources found none). No JIRA consulted.

## B. Verification solution

**B1. Claim under test.** For a container whose diagnostics keep growing (repeated failures/relaunches), the length of the NM-held diagnostics string stays ≤ `yarn.nodemanager.container-diagnostics-maximum-size` characters after every append, so NM heap retained for diagnostics is bounded by ≈ `containers × 2 bytes × O(max)`; raising the key raises the retained amount proportionally until the append volume runs out.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk (`rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`). Module `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager`. Build: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager -am install -DskipTests`. Add a test method `testDiagnosticsMaxSize` to the local copy of `.../containermanager/container/TestContainer.java` (reuse its `WrappedContainer`, `conf` field at `TestContainer.java:118`, and the retry pattern of `testContainerRetry`, `:1050-1073`). Default surefire JVM options.

> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node (`pc82`).** Source copy with
> `copy-source.sh /mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which
> already holds every 3.4.2 module; the test runs with `mvn -B test -Dtest=TestContainer#<method>` inside the nodemanager module of
> the copy (Maven online). The test methods (harness `TestContainerDiagMethods.java.part`) are inserted into the copy's
> `TestContainer.java` before `private class WrappedContainer` by `unit-run.sh`. The surefire argLine is passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx2g -XX:+UseSerialGC"` and checked from inside the test (`DIAG-JVM` line: max heap ≥ 1.8·10⁹ B,
> GC beans `Copy` + `MarkSweepCompact`).

**B2b. Knobs.** `conf.setInt(YarnConfiguration.NM_CONTAINER_DIAGNOSTICS_MAXIMUM_SIZE, M)` before `new WrappedContainer(...)`, for M ∈ {1000, 10000 (default), 1000000}. 1000 and 10000 are reached quickly; 1000000 is the "effectively uncapped" comparison.

**B2c. Workload.** `WrappedContainer(24, ..., "yak", ContainerRetryContext.newInstance(RETRY_ON_ALL_ERRORS, null, -1 /*RETRY_FOREVER*/, 0))`; `initContainer(); localizeResources(); launchContainer();` then loop N = 2000 times: `c.handle(new ContainerExitEvent(cId, CONTAINER_EXITED_WITH_FAILURE, 1, P))` with P = a 500-char string (`StringUtils.repeat("x", 500)`), drain dispatcher, `launchContainer()` again if `RELAUNCHING` (same as `containerFailed`, `TestContainer.java:1587-1600`, but with the large message). Per attempt ≈ 25+33 ("Diagnostic message from attempt") + 25+501 ≈ 585 chars appended; 2000 attempts ≈ 1.17 M chars, so every M including 1000000 is passed.

**B2d. Observables and instruments.** After each attempt: `L = wc.c.cloneAndGetContainerStatus().getDiagnostics().length()`. Record max L over the run and final L. Optional: reflectively read `((ContainerImpl) wc.c)` field `diagnostics` and its `capacity()` for the backing-array size. Not observable directly: actual heap bytes (inferred as ≈ 2·capacity on JDK 8).

**B2e. Procedure.**
1. Add the test (parameterize M by a loop or three methods).
2. `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager test -Dtest=TestContainer#testDiagnosticsMaxSize`.
3. Print `M, attempt, L, capacity` to stdout (surefire report `target/surefire-reports/*-output.txt`).

> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
> - **Arms, one surefire JVM each, in this order:** `testDiagMax1000` (M = 1000), `testDiagMax10000` (M = 10000 set explicitly),
>   `testDiagMaxDefault` (key unset: the default must give 10000), `testDiagMax1000000` (M = 1,000,000), `testDiagNeverRetry`
>   (B2h control: `NEVER_RETRY`, M = 1,000,000, the loop stops when the container leaves `RUNNING`).
> - **Workload:** as B2c with the harness's own loop: `WrappedContainer(24, 314159265358979L, 4344, "yak",
>   ContainerRetryContext.newInstance(<policy>, null, RETRY_FOREVER, 0))`; `initContainer(); localizeResources(); launchContainer();`
>   then for n = 1…2000: `c.handle(new ContainerExitEvent(cId, CONTAINER_EXITED_WITH_FAILURE, 1, P_n))`, drain, and
>   `launchContainer()` if the state is `RELAUNCHING`. **P_n = `String.format("%06d", n)` + 494 × `x`** (500 chars, distinct per
>   attempt, for the suffix and eviction checks). Per attempt `RetryFailureTransition` makes exactly two `addDiagnostics` calls
>   (`ContainerImpl.java:1696-1700`), each followed by its own check (`:1101-1103`): `"[" + ts + "]Diagnostic message from attempt : \n"`
>   = 25 + 35 = **60** chars, then `"[" + ts + "]" + P_n + "\n"` = 25 + 501 = **526** chars (`ts` = `yyyy-MM-dd HH:mm:ss.SSS`,
>   `:158-159`), **586** per attempt. Nothing else appends on this path (the mock launcher runs no executor).
> - **Readings after every attempt** (`DIAG,<arm>,n,L,cap,state`): L = `cloneAndGetContainerStatus().getDiagnostics().length()` (the
>   string is not kept); cap = `capacity()` of the `diagnostics` field read by reflection (B2d's optional reading, now required).
> - **End of arm** (`DIAGSUM` line): final L and cap, max L, number of attempts with L > M, first attempt with L = M, last attempt at
>   which cap changed, final state, suffix check (string ends with `"]" + P_last + "\n"`), eviction check (`"]" + P_1` absent),
>   number of `Diagnostic message from attempt` lines kept, and the **heap reading D_C** = live `[C` bytes of
>   `jcmd <own pid> GC.class_histogram` with the container alive, minus the same right after `setLength(0); trimToSize()` on that
>   builder (before each histogram `System.gc()` + `System.runFinalization()` ×3; one discarded histogram at arm start). D_C is the
>   real heap of the builder's backing array; `Total` bytes before − after (DT) is printed as a secondary reading.
> - **Retained copies, counted before the run:** the harness keeps no status string; the test's state store is
>   `NMNullStateStoreService` (`TestContainer.java:1368`, nothing stored); the transition listener keeps only event *types*
>   (`:1441`, `:1447`); the exit events are handed to `c.handle` directly and not kept. So the builder's array is the only retained
>   copy of the diagnostics in this tier, and D_C measures it.
> - Wall-clock cap per arm 10 min (`timeout 600`).

> **A9 (stage 4, 2026-12-05 15:43 MST, runbook defect 1 of run 1; claim, bands and rows unchanged) — B2d instrument.** In the
> first unit attempt every retry arm read D_C about 0.24–0.44 MB *below* its band (M = 1000: −439,776 B, a trim cannot add heap),
> while the `NEVER_RETRY` arm, which prints one line, read exactly its predicted 2112 B. Cause: the 2000 `DIAG` lines printed during
> the loop were still being pumped by surefire's stdout channel while the two histograms ran (+1,200 live `[C` between them). Fix:
> the per-attempt readings are kept in arrays and printed **after** the heap readings; before them `System.out.flush()` and a 3 s
> pause; **two** histograms before the trim (their difference, `Dnull`, is printed as the instrument's null reading) and one
> after; D_C = second before − after, as before. The unit tier restarts from its beginning (all five arms).

**B2f. Predictions.**
- M=1000: L ≤ 1000 after every attempt; final L = 1000 exactly once total appended > 1000 (from attempt 2 on).
- M=10000: L grows ≈ 585/attempt until ~attempt 18, then L = 10000 for every later attempt.
- M=1000000: L grows linearly ≈ 585·n until ~attempt 1710, then L = 1000000.
- Capacity stays ≤ ~2·(M+600)+2 for each M and stops growing once L plateaus.
- Wrong if any post-append L > M, or L keeps growing past M.

> **A3 (stage 4, 2026-12-05, before any reading) — B2f as exact values and bands.** Derived from the source (A2) and JDK 8
> `AbstractStringBuilder` growth (new capacity = 2·old + 2, or the needed length if that is larger; `delete` keeps the array; initial
> capacity 16), simulated by harness `capsim.py` (`capsim.py M 2000 60 526`).
> - **Operand, exact:** L_n = min(M, 586·n) after every attempt n in the three retry arms; L first equals M at n = **2 / 18 / 1707**
>   for M = 1000 / 10000 / 1,000,000; final L = M in each (2000 × 586 = 1,172,000 chars appended). No attempt with L > M. The
>   default arm equals the M = 10000 arm attempt by attempt (`diagnosticsMaxSize` = 10000).
> - **Disallow evidence:** final state `RUNNING` after 2000 attempts; the string ends with `"]" + P_2000 + "\n"`; `"]" + P_1` is gone.
> - **Capacity band (verdict):** M + 526 ≤ final cap ≤ 2·(M + 526) + 2, and cap does not change after attempt (first-at-M + 1).
>   **Exact (known-answer, recorded but not a verdict criterion):** final cap = **2350 / 18,814 / 1,204,222**, last growth at
>   attempt **3 / 17 / 1028**. B1's "proportionally" is read as this band: the retained array follows M within a factor of two (the
>   doubling makes it a step function); the exact ratio cap(1,000,000)/cap(10000) is 64.0 for a knob ratio of 100.
> - **Heap (verdict):** D_C = roundup8(16 + 2·cap) − 16 within ±16,384 B, using the arm's observed final cap; with the exact caps
>   that is **4704 / 37,632 / 2,408,448 B**.
> - **NEVER_RETRY control:** one attempt, final state `EXITED_WITH_FAILURE`, **L = 1052** (no "Diagnostic message" line; the exit
>   message is added twice, by `RetryFailureTransition` `:1700` and again by `ExitedWithFailureTransition` `:1666`), cap 1054.
> - The 500-char P is the unit tier's chunk; overshoot (B2f "capacity stays ≤ ~2·(M+600)+2") is the band above.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| L plateaus at exactly M for each M, linear before | Claim confirmed (mechanism works as traced) |
| L > M after some attempt | Claim refuted (check bypassed) |
| L never reaches M (for M=1000000) | Workload too small; increase N — not confirmed for that M |
| Capacity keeps growing after L plateaus | Memory not bounded by the trim; claim partly refuted |
| L identical for all M | Key not read (conf not applied); invalid run |

> **A4 (stage 4, 2026-12-05, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or its test errored; argLine not applied (A1 check); `diagnosticsMaxSize` ≠ the arm's M (10000 for the default arm); the three explicit arms have identical L sequences (key not read) | Invalid — fix and re-run the tier |
> | U1 | positive control failed: the M = 1,000,000 arm never reaches L = 1,000,000 (workload too small), or a retry arm leaves `RUNNING` before 2000 attempts | Not confirmed — undetermined |
> | U2 | any attempt in any arm with L > M | Refuted — does not cap (check bypassed) |
> | U3 | final cap > 2·(M + 526) + 2, or cap still changes after attempt (first-at-M + 1), or D_C(1,000,000) < 10 × D_C(10000) | Refuted — does not cap (memory not bounded by the trim) |
> | U4 | every A3 operand, disallow, capacity-band and D_C band holds, the default arm = the 10000 arm, and the NEVER_RETRY control gives L = 1052 in `EXITED_WITH_FAILURE` | **Confirmed — caps** |
> | U5 | anything else (a band missed without U2/U3) | Not confirmed — undetermined |
>
> A miss of the exact known-answer capacities with every band holding stays U4 and is recorded in section D.

**B2h. Controls.** M=1000000 is the near-uncapped control showing the same workload grows L far past 10000. Assert the last P is a suffix of the diagnostics (trimming removes the oldest, not the newest). Run with `RETRY_FOREVER` vs `NEVER_RETRY` (one append then terminal state) to show growth comes from the retry path.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed HDFS (NN + DN) and YARN (RM + 1 NM), from `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` on the local copy; unpack under `/mydata/<run>/hadoop`. JDK 8. `HADOOP_LOG_DIR=/mydata/<run>/logs`; `hadoop.tmp.dir=/mydata/<run>/tmp`; `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`; `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`. NM heap: `export YARN_NODEMANAGER_OPTS="-Xmx1g -XX:+UseParallelGC"` in `etc/hadoop/yarn-env.sh`. `yarn-site.xml`: `yarn.nodemanager.resource.memory-mb=8192`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.container-retry-minimum-interval-ms=1000` (default), `yarn.nodemanager.container.stderr.tail.bytes=65536` (bigger chunk per failure, faster growth), and for the disk observable `yarn.nodemanager.recovery.enabled=true`, `yarn.nodemanager.recovery.dir=/mydata/<run>/nm-recovery`, `yarn.nodemanager.address=0.0.0.0:45454` (recovery needs a fixed port).

> **A5 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node (`pc82`).** No build: the distribution is a copy of the
> node's built `hadoop-base` (`cp -a …/hadoop-dist/target/hadoop-3.4.2 /mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1/hadoop`), configuration in `/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1/conf`
> (`cp -r etc/hadoop`), logs/PIDs/data under the run folder (`environment.md` §4). **No HDFS:** `fs.defaultFS=file:///` and only the
> ResourceManager and NodeManager run (distributed shell stages on the local file system, case-notes lesson 7, with
> `HADOOP_CLIENT_OPTS=-Duser.home=/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1/dshome`); HDFS is not on the measured path. Daemons start with `yarn --daemon start …` (SSH to
> localhost fails on the nodes). **NM heap `-Xms2g -Xmx2g -XX:+UseParallelGC`** (not 1 g): at 10,000,000 every NM heartbeat (1 s)
> copies each running container's diagnostics (8 × 20 MB `String`s plus ~80 MB of protobuf bytes) and every `addDiagnostics` writes a
> 20 MB `toString()` to the state store, on top of up to ~322 MB retained (A7); an OOM on transients in 1 g would void the arm.
> **`yarn.nodemanager.resource.memory-mb=16384` and `cpu-vcores=16`** (not 8192): the scheduler rounds each 256 MB request up to
> the 1024 MB minimum allocation, so 8 shell containers + the AM need 9216 MB and only 7 would run in 8192. Also
> `yarn.log-aggregation-enable=false`, `yarn.nodemanager.delete.debug-delay-sec=0`, `ulimit -n 4096`. The rest of B3a as filed
> (vmem check off, retry minimum interval 1000, `container.stderr.tail.bytes=65536`, recovery on under `/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1/nm-recovery`, NM address
> `0.0.0.0:45454`, local and log dirs under the run folder). Script: harness `cluster-run.sh`.

**B3b. Knobs.** `yarn.nodemanager.container-diagnostics-maximum-size` in `yarn-site.xml` ∈ {10000 (default), 10000000}. NM restart between values (`yarn --daemon stop nodemanager; yarn --daemon start nodemanager`).

**B3c. Workload.** Distributed shell with K = 8 containers, each failing forever with large stderr:
```
yarn jar share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar \
  org.apache.hadoop.yarn.applications.distributedshell.Client \
  -jar share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar \
  -shell_command 'head -c 70000 /dev/zero | tr "\0" x >&2; exit 1' \
  -num_containers 8 -container_memory 256 \
  -container_retry_policy 1 -container_max_retries -1 -container_retry_interval 1000
```
Each failure appends ≈ 65.6 K chars (65536-byte tail + headers). Run 10 min (~300 attempts/container at ≥1 s interval plus launch time; take actual count from NM log "Relaunching Container"). Uncapped: 300 × 65.6 K ≈ 19.7 M chars → capped at 10 M chars ≈ 20 MB char[] per container on JDK 8, 8 containers ≈ 160 MB (+ capacity slack ≤ 2×). Capped at 10000: ≈ 20 KB (+ slack ≤ ~150 KB, since one chunk is 65.6 K) per container, < 2 MB total. Stop with `yarn application -kill <appId>`.

**B3d. Observables and instruments.**
- Operand: `curl -s http://localhost:8042/ws/v1/node/containers/<containerId>` → `diagnostics` length (`jq -r .container.diagnostics | wc -m`), every 30 s per container.
- Actual resource (NM heap): `jcmd <NM pid> GC.class_histogram | grep '\[C$'` (live, forces full GC) every 60 s → total bytes of `char[]`; also `jstat -gc <pid> 5000` for old-gen used after full GC. Baseline taken before submission.
- Disk: `du -sb /mydata/<run>/nm-recovery` every 60 s (LevelDB; affected by compaction, secondary).
- Not directly observable: per-object attribution of `char[]` to `ContainerImpl.diagnostics` without a heap dump; optional `jmap -dump:live,format=b,file=/mydata/<run>/nm.hprof <pid>` at end and inspect `ContainerImpl.diagnostics.value.length` in a heap analyzer.

**B3e. Procedure.**
1. Build, unpack, configure as B3a with key = 10000; `hdfs namenode -format`; `start-dfs.sh`; `start-yarn.sh`; `jps` shows NN, DN, RM, NM.
2. Baseline histogram/jstat/du.
3. Submit B3c; record appId and the 8 container ids (`yarn container -list <attemptId>` or NM REST `/ws/v1/node/containers`).
4. Sample per B3d for 10 min; note attempt count from NM log.
5. `yarn application -kill <appId>`; wait for containers to finish; final histogram.
6. Set key = 10000000; restart NM (wipe `nm-recovery` to start clean); repeat 2–5.
7. Stop everything (B4).

> **A6 (stage 4, 2026-12-05, before any reading) — B3b–B3e made decidable.**
> - **Values:** key = **10000 (default, set explicitly) / 1,000,000 / 10,000,000**, in this order. 1,000,000 is added so the knob has
>   three values (audit group A). Between values: stop the NM, delete `nm-recovery`, `nm-local`, `nm-logs`, write `yarn-site.xml`,
>   start the NM (the RM stays up). The effective value is read from `http://localhost:8042/conf` before submission; a mismatch stops
>   the tier (K0). The NM PID comes from its PID file and `jcmd <pid> VM.command_line` must name `NodeManager` (not the RM, B3h).
> - **Workload:** the failing command is a script file `fail70k.sh` (`head -c 70000 /dev/zero | tr '\0' x >&2; exit 1`) passed with
>   **`-shell_script`**, not `-shell_command`: the AM appends `1><LOG_DIR>/stdout 2><LOG_DIR>/stderr` after the command text
>   (`ApplicationMaster.java:1522-1533`), which would redirect only `exit 1`. Client: `-num_containers 8 -container_memory 256
>   -master_memory 512 -container_retry_policy 1 -container_max_retries -1 -container_retry_interval 1000 -timeout 7200000` (the
>   client's default 600 s timeout would kill the app, `Client.java:591`), started in the background.
> - **Per-attempt append** (source, before any reading): three `addDiagnostics` calls — the executor's
>   `ContainerDiagnosticsUpdateEvent` ("Exception from container-launch…", a few hundred chars, `DefaultContainerExecutor.java:369-384`,
>   `ContainerImpl.java:2122`), the 60-char "Diagnostic message from attempt" line and the exit message c = timestamp + "Container
>   exited with a non-zero exit code 1. " + (prelaunch.err header) + "Last 65536 bytes of stderr :\n" + 65,536 × `x` + "\n" + "\n"
>   (`ContainerLaunch.java:686-797`), **c ∈ [65,600, 66,000]** chars. The largest single call is c, so the transient length is at
>   most M + c.
> - **Duration and sampling (per value):** T = 15 min from submission. Every 30 s: NM REST `/ws/v1/node/containers` → per container
>   id, state, L = diagnostics length (`parse_containers.py`); `du -sb nm-recovery`; the NM log's `Relaunching Container` count.
>   **Heap:** baseline = 3 × `jcmd <NM pid> GC.class_histogram` after the NM has run 60 s (before submission); at t = 5, 10, 15 min
>   **5 × histogram back to back; the reading is the minimum live `[C` bytes of the five** (a transient status / state-store copy
>   live during one histogram is not live in all five; the retained arrays are). D(M, t) = reading − baseline minimum.
>   At t = 15 min, after the histograms: `jmap -dump:live,format=b` of the NM, analysed after the tier with `jhat` OQL (harness
>   `jhat-query.sh`): per `ContainerImpl`, `diagnostics.count`, `diagnostics.value.length` and `diagnosticsMaxSize` (this is B3d's
>   optional heap dump, now the direct reading of the capped object). Then `yarn application -kill`, 60 s, one sample and 3
>   histograms ("after kill", secondary).
> - **B3e steps 1/6 on the node:** no `namenode -format`/`start-dfs.sh`/`start-yarn.sh` (A5). Run data and dumps under the run folder;
>   dumps deleted after the analysis.
> - **B3h `NEVER_RETRY` comparison:** not run at this tier; the unit control (A2) covers it exactly, and a completed container leaves
>   the NM REST list once its application finishes, so its single reading is not reliably sampled.

> **A10 (stage 4, 2026-12-05 15:47 MST, runbook defect 2 of run 1; claim, bands and rows unchanged) — B3c command.** With
> `-shell_script` (A6) only the first shell container started: the AM renames the staged script to `ExecScript.sh` once per
> container (`ApplicationMaster.java:1440-1460`, `:1568-1576`), and on the local file system (A5) the second rename throws
> `FileNotFoundException` ("Not able to add suffix (.bat/.sh) to the shell script filename"), so containers 3–9 were released
> (HDFS `rename` of a missing source returns `false` instead, which is why it works there). Fix: the same script, on the node's
> local disk, is run with **`-shell_command "bash <run>/harness/fail70k.sh"`**; the AM's appended `1>…/stdout 2>…/stderr` then
> apply to the whole script, as intended. The cluster tier restarts from its beginning (RM restarted, all three values).

**B3f. Predictions.**
- Key 10000: REST diagnostics length ≤ 10000 for every sample after the first failure; `char[]` live bytes rise ≤ ~2 MB above baseline (plus noise), flat over time; `nm-recovery` stays small (≲ few MB).
- Key 10000000: diagnostics length grows ≈ 65.6 K per attempt per container, reaching 10,000,000 after ~153 attempts and then flat at 10,000,000; `char[]` live bytes rise ≈ 8 × 20 MB = ~160 MB (≤ ~320 MB with slack) above baseline, then plateau.
- Ratio of heap increase (big/small) ≫ 50.
- Wrong if diagnostics length ever exceeds the key, or heap grows unboundedly in the 10000 run.

> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands** (MB = 10⁶ B; per container the retained array is 2·cap + 16 B).
> - **Operand:** every sample of every shell container has L ≤ M. Once a container has failed more than M / 66,000 times (1 / ~16 /
>   ~152 failures), L = M exactly in that and every later sample. All 8 shell containers are `RUNNING` within 3 min of submission
>   and reach L = M by t = 15 min in every arm (at 10,000,000 that needs ≥ ~152 failures in 15 min, one per ≤ 5.9 s).
> - **Captured object (jhat, t = 15 min):** for each of the 8 shell containers `count` = M and `diagnosticsMaxSize` = M;
>   `value.length` ∈ [M + 65,600, 2·(M + 66,000) + 2] = **[75,600, 152,002]** / **[1,065,600, 2,132,002]** /
>   **[10,065,600, 20,132,002]** for M = 10000 / 1,000,000 / 10,000,000. (Expected from `capsim.py` with a ~300-char executor
>   message and c ≈ 65,700: about 132,000 / 2,114,000 / 16,910,000; recorded, not a criterion.)
> - **NM heap (verdict):** 8 × (2·cap) gives 1.21–2.43 MB / 17.05–34.11 MB / 161.05–322.11 MB. Hence
>   D(10000, 15 min) ≤ **10 MB** (diagnostics plus per-container and per-application bookkeeping);
>   D(1,000,000, 15) − D(10000, 15) ∈ **[10.6, 36.9] MB**; D(10,000,000, 15) − D(10000, 15) ∈ **[150.6, 328.9] MB** (±4 / ±8 MB
>   allowance); flat at the cap: |D(M, 15) − D(M, 10)| ≤ **2 MB** for M = 10000 and 1,000,000 (both at L = M long before 10 min).
> - Disk (`nm-recovery`) and the after-kill readings are recorded, not criteria (LevelDB compaction, B3d).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Length ≤ key always; heap flat at 10000, ~160 MB plateau at 10 M | Claim confirmed |
| Length > key at any sample | Refuted (bypass) |
| Heap keeps climbing at key 10000 while length ≤ 10000 | Cap holds on operand but not on resource (copies/RM/other); claim refuted for memory |
| Big-key run does not grow heap (diagnostics length short) | Workload failed (stderr not tailed / no retries); not confirmed — check stderr file in container log dir and NM log |
| Both runs identical | Key not applied (check NM conf via `http://localhost:8042/conf`) |

> **A8 (stage 4, 2026-12-05, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | an NM or the RM not up; `OutOfMemoryError` in the NM; effective key at `/conf` ≠ the arm's value; fewer than 8 shell containers `RUNNING` within 3 min; a baseline or a heap reading missing | Invalid — fix and re-run the tier |
> | K1 | positive control failed: at 10,000,000 no shell container passes L = 1,000,000 by t = 15 min (stderr not tailed / no retries), or D(10,000,000, 15) − D(10000, 15) ≤ 10 MB | Not confirmed — undetermined |
> | K2 | any sample with L > M | Refuted — does not cap (bypass) |
> | K3 | at 10000: D(10000, 15) − D(10000, 5) > 5 MB, or D(10000, 15) > 10 MB, while L ≤ 10000; or a jhat `value.length` above 2·(M + 66,000) + 2 | Refuted — does not cap (operand capped, NM heap not) |
> | K4 | every A7 band holds | **Confirmed — caps** |
> | K5 | every A7 band of the 10000 and 1,000,000 arms holds; at 10,000,000 L ≤ M always and above 1,000,000, but not all 8 containers reach L = M by t = 15 min (so its heap band is not applied) | Confirmed — caps (the 10,000,000 plateau not reached; to section D) |
> | K6 | anything else | Not confirmed — undetermined |

**B3h. Controls.** The 10 M-key run is the positive control (same workload, cap far away, heap moves). Same container count and duration in both runs. Check `http://localhost:8042/conf` for the effective key value. Compare with a run using `-container_retry_policy 0` (NEVER_RETRY): single append, no growth, isolating the relaunch path. Confirm the RM process heap is not what is measured (separate PID).

**B4. Risks and cleanup.** Unit tier: only `target/` in the local copy. Cluster: all data/log/recovery dirs under `/mydata/<run>` (local disk; stderr files ~70 KB per attempt overwritten per launch, small); NM heap set to 1 g so 160–320 MB is safe; ports 8042, 8088, 9870, 45454 must be free. The retry-forever app never ends on its own: always `yarn application -kill`. Then `stop-yarn.sh`, `stop-dfs.sh`, `jps` shows none; delete `/mydata/<run>/nm.hprof` and data dirs when done.

## C. Sources read

hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/ContainerImpl.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/recovery/NMLeveldbStateStoreService.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerLaunch.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerRelaunch.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/NodeStatusUpdaterImpl.java (grep)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/SlidingWindowRetryPolicy.java (grep)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/api/records/ContainerRetryContext.java (grep)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-applications/hadoop-yarn-applications-distributedshell/src/main/java/org/apache/hadoop/yarn/applications/distributedshell/Client.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-applications/hadoop-yarn-applications-distributedshell/src/main/java/org/apache/hadoop/yarn/applications/distributedshell/ApplicationMaster.java (grep)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/TestContainer.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/webapp/dao/ContainerInfo.java (grep)
https://docs.oracle.com/javase/8/docs/api/java/lang/StringBuilder.html (from knowledge, not fetched)

## D. Stage-4 feedback

**2026-12-06 — stage 4, run 1 on `pc82` (Jingsong), results `~/writeup-hadoop/out/o62/results.md`.** Unit **Confirmed — caps** (U4);
cluster **Not confirmed — undetermined** (K6); outcome class **weak true positive**. Owner call: counting the retained heartbeat copy
(below) the cluster tier would be Confirmed — caps (K4) and the class true positive. Not committed by the worker (case file and results
outside the repository; repository HEAD at the run `96f6d84e3`).

- **Amendments before run 1:** A1–A8 (node paths, no `-am install`, no HDFS and `--daemon` starts, NM 2 g and 16384 MB / 16 vcores,
  distinct per-attempt messages, reflected capacity and D_C heap reading, `-shell_script`, client `-timeout`, a third key value
  1,000,000, minimum-of-five histograms, heap dump + jhat, exact values and bands, complete conclusions tables). **Runbook defect 1
  (A9):** the unit heap reading was disturbed by surefire's stdout pump (D_C −0.44 MB); readings printed after the histograms, unit tier
  restarted. **Runbook defect 2 (A10):** `-shell_script` on a local `fs.defaultFS` starts only one container (the AM renames the
  script once per container); replaced by `-shell_command "bash fail70k.sh"`, cluster tier restarted.
- **Unit readings:** L = min(M, 586 n) for all 2000 attempts at M = 1000 / 10000 / default / 1,000,000; final capacities 2350 /
  18,814 / 18,814 / 1,204,222 exactly as predicted from JDK 8 growth; D_C = 2184 / 35,112 / 37,528 / 2,401,616 B; `NEVER_RETRY`
  L = 1052 (the exit message is added twice).
- **Cluster readings:** 8 retry-forever containers, ~6,500 failures per 15 min; L = M exactly in every sample once reached, never
  above; jhat capacities 131,774 / 2,108,414 / 16,867,326 (exactly `capsim.py` with the observed 125 + 60 + 65,701-char appends); NM
  live `char[]` above baseline 3.21 / 50.64 / 430.88 MB at key 10000 / 1,000,000 / 10,000,000.
- **B3f/A7 missed a retained copy:** the NM keeps the last `NodeHeartbeatRequest`, which holds one copy of every running container's
  diagnostics (≤ M chars). Retained heap per running container is 2·cap + 2·M bytes (cap ≤ 2·(M + largest message)), not ≈ 2·M:
  53.7 MB at 10,000,000. B1's "≈ containers × 2 bytes × O(max)" holds only with that constant (up to ~6 bytes per char of M).
- **B3c:** use `-shell_command` with a script path on the node (or HDFS) — `-shell_script` with `num_containers` > 1 fails on a local
  file system. A NM with 8192 MB cannot host 8 × 256 MB containers + AM (minimum allocation 1024 MB).
- **B2a/B3a:** do not `-am install` into the shared `~/.m2`; use `--daemon` starts (no SSH to localhost on the nodes).
