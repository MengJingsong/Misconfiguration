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

**B2b. Knobs.** `conf.setInt(YarnConfiguration.NM_CONTAINER_DIAGNOSTICS_MAXIMUM_SIZE, M)` before `new WrappedContainer(...)`, for M ∈ {1000, 10000 (default), 1000000}. 1000 and 10000 are reached quickly; 1000000 is the "effectively uncapped" comparison.

**B2c. Workload.** `WrappedContainer(24, ..., "yak", ContainerRetryContext.newInstance(RETRY_ON_ALL_ERRORS, null, -1 /*RETRY_FOREVER*/, 0))`; `initContainer(); localizeResources(); launchContainer();` then loop N = 2000 times: `c.handle(new ContainerExitEvent(cId, CONTAINER_EXITED_WITH_FAILURE, 1, P))` with P = a 500-char string (`StringUtils.repeat("x", 500)`), drain dispatcher, `launchContainer()` again if `RELAUNCHING` (same as `containerFailed`, `TestContainer.java:1587-1600`, but with the large message). Per attempt ≈ 25+33 ("Diagnostic message from attempt") + 25+501 ≈ 585 chars appended; 2000 attempts ≈ 1.17 M chars, so every M including 1000000 is passed.

**B2d. Observables and instruments.** After each attempt: `L = wc.c.cloneAndGetContainerStatus().getDiagnostics().length()`. Record max L over the run and final L. Optional: reflectively read `((ContainerImpl) wc.c)` field `diagnostics` and its `capacity()` for the backing-array size. Not observable directly: actual heap bytes (inferred as ≈ 2·capacity on JDK 8).

**B2e. Procedure.**
1. Add the test (parameterize M by a loop or three methods).
2. `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager test -Dtest=TestContainer#testDiagnosticsMaxSize`.
3. Print `M, attempt, L, capacity` to stdout (surefire report `target/surefire-reports/*-output.txt`).

**B2f. Predictions.**
- M=1000: L ≤ 1000 after every attempt; final L = 1000 exactly once total appended > 1000 (from attempt 2 on).
- M=10000: L grows ≈ 585/attempt until ~attempt 18, then L = 10000 for every later attempt.
- M=1000000: L grows linearly ≈ 585·n until ~attempt 1710, then L = 1000000.
- Capacity stays ≤ ~2·(M+600)+2 for each M and stops growing once L plateaus.
- Wrong if any post-append L > M, or L keeps growing past M.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| L plateaus at exactly M for each M, linear before | Claim confirmed (mechanism works as traced) |
| L > M after some attempt | Claim refuted (check bypassed) |
| L never reaches M (for M=1000000) | Workload too small; increase N — not confirmed for that M |
| Capacity keeps growing after L plateaus | Memory not bounded by the trim; claim partly refuted |
| L identical for all M | Key not read (conf not applied); invalid run |

**B2h. Controls.** M=1000000 is the near-uncapped control showing the same workload grows L far past 10000. Assert the last P is a suffix of the diagnostics (trimming removes the oldest, not the newest). Run with `RETRY_FOREVER` vs `NEVER_RETRY` (one append then terminal state) to show growth comes from the retry path.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed HDFS (NN + DN) and YARN (RM + 1 NM), from `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` on the local copy; unpack under `/mydata/<run>/hadoop`. JDK 8. `HADOOP_LOG_DIR=/mydata/<run>/logs`; `hadoop.tmp.dir=/mydata/<run>/tmp`; `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`; `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`. NM heap: `export YARN_NODEMANAGER_OPTS="-Xmx1g -XX:+UseParallelGC"` in `etc/hadoop/yarn-env.sh`. `yarn-site.xml`: `yarn.nodemanager.resource.memory-mb=8192`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.container-retry-minimum-interval-ms=1000` (default), `yarn.nodemanager.container.stderr.tail.bytes=65536` (bigger chunk per failure, faster growth), and for the disk observable `yarn.nodemanager.recovery.enabled=true`, `yarn.nodemanager.recovery.dir=/mydata/<run>/nm-recovery`, `yarn.nodemanager.address=0.0.0.0:45454` (recovery needs a fixed port).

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

**B3f. Predictions.**
- Key 10000: REST diagnostics length ≤ 10000 for every sample after the first failure; `char[]` live bytes rise ≤ ~2 MB above baseline (plus noise), flat over time; `nm-recovery` stays small (≲ few MB).
- Key 10000000: diagnostics length grows ≈ 65.6 K per attempt per container, reaching 10,000,000 after ~153 attempts and then flat at 10,000,000; `char[]` live bytes rise ≈ 8 × 20 MB = ~160 MB (≤ ~320 MB with slack) above baseline, then plateau.
- Ratio of heap increase (big/small) ≫ 50.
- Wrong if diagnostics length ever exceeds the key, or heap grows unboundedly in the 10000 run.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Length ≤ key always; heap flat at 10000, ~160 MB plateau at 10 M | Claim confirmed |
| Length > key at any sample | Refuted (bypass) |
| Heap keeps climbing at key 10000 while length ≤ 10000 | Cap holds on operand but not on resource (copies/RM/other); claim refuted for memory |
| Big-key run does not grow heap (diagnostics length short) | Workload failed (stderr not tailed / no retries); not confirmed — check stderr file in container log dir and NM log |
| Both runs identical | Key not applied (check NM conf via `http://localhost:8042/conf`) |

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

none yet
