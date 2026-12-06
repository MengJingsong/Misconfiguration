# yarn.federation.amrmproxy.allocation.history.max.entry — verification solution  <!-- file: cases/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ContainerAllocationHistory.java:65`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/ContainerAllocationHistory.java#L65) — `if (this.relaxableG.size() > this.maxEntryCount)` in `addAllocationEntry` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-05 |
| Estimate | `positive` — the key caps the number of entries in a per-relayer, heap-resident FIFO (`relaxableG`) that would otherwise grow by one entry (about 64–80 B) per allocated relaxable container for the life of the application attempt, so that queue's NodeManager heap footprint follows `maxEntryCount` (it stays at or below `max × ~80 B` per relayer). The amount is small per entry, so it matters only for long-lived federated AMs with many allocations or for large values of the key. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `yarn.federation.amrmproxy.allocation.history.max.entry`; configuration key.
Declared as [`YarnConfiguration.java:4113-4115`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L4113-L4115)
(`FEDERATION_ALLOCATION_HISTORY_MAX_ENTRY = FEDERATION_PREFIX + "amrmproxy.allocation.history.max.entry"`,
`FEDERATION_PREFIX = "yarn.federation."` at `YarnConfiguration.java:4005`), default constant
`DEFAULT_FEDERATION_ALLOCATION_HISTORY_MAX_ENTRY = 100` (`YarnConfiguration.java:4115`). The
`yarn-default.xml` entry is `100`, and it appears twice (`yarn-default.xml:5703-5709` and
`yarn-default.xml:5730-5736`). Both copies match the constant, so the value is 100 either way.
Unit: a count of entries (int). It is read once per `ContainerAllocationHistory` with `conf.getInt`
(`ContainerAllocationHistory.java:44-46`). Each `AMRMClientRelayer` built with a `Configuration` creates one
(`AMRMClientRelayer.java:147-151`). Two such relayers exist:
- the home-RM relayer in the NodeManager's AMRMProxy `FederationInterceptor.init`
  (`FederationInterceptor.java:334-336`), one per application attempt;
- the relayer of each Unmanaged AM, one per secondary sub-cluster (`UnmanagedApplicationManager.java:143`,
  used by `FederationInterceptor.java:463,1388`).

The key is read by the **NodeManager** process that hosts the AM's AMRMProxy pipeline. Set it in
`yarn-site.xml` on the NM. The NM must be restarted. The value applies to relayers created after the
restart, which means applications started after it. No refresh command exists.

**A2. What it caps.** NodeManager JVM heap: the size of the `LinkedList<Entry<Long,Long>> relaxableG`
(`ContainerAllocationHistory.java:41`). It holds one `(fulfillTimeStamp, fulfillLatency)` pair per newly
allocated container whose request set is ANY-relaxable. Per entry, on a 64-bit JVM with compressed oops,
that is one `LinkedList$Node` (24 B), one `AbstractMap$SimpleEntry` (24 B) and one boxed `Long`
timestamp (16 B), about 64 B. The latency is usually a small or `-1` value that comes from the
`Long.valueOf` cache. A latency outside −128..127 adds another 16 B, for about 80 B.
The quantity compared is `relaxableG.size()` against `maxEntryCount`.

**A3. Mechanism.**
1. The AM's `allocate` goes through the AMRMProxy to `FederationInterceptor`, then to
   `AMRMClientRelayer.allocate`. On a successful response it calls `updateMetrics(allocateResponse, ...)`
   inside `synchronized (this)` (`AMRMClientRelayer.java:416-421`).
2. `updateMetrics` loops over the allocated containers. For each container ID it has not seen before
   (`knownContainers.add`, `AMRMClientRelayer.java:452`), it calls
   `addAllocationHistoryEntry(container, currentTime, fulfillLatency)` (`:473`).
3. `addAllocationHistoryEntry` (`AMRMClientRelayer.java:594-604`) finds the matching pending-ask key
   with `ResourceRequestSetKey.extractMatchingKey` (`ResourceRequestSetKey.java:142-162`). It matches on
   the exact `(allocationRequestId, priority, resource, execType)`, or, only for a non-zero
   allocationRequestId, on the same id. If no key matches, it logs `allocation history ignoring ..., no matching
   request key found.` and returns without adding.
4. `ContainerAllocationHistory.addAllocationEntry` (`ContainerAllocationHistory.java:57-68`, synchronized):
   - If `!requestSet.isANYRelaxable()` (set from `relaxLocality` of the ANY ask, `ResourceRequestSet.java:93`),
     it logs `allocation history ignoring {}, relax locality is false` and returns.
   - Otherwise it appends a `SimpleEntry`, and then
     **[`if (this.relaxableG.size() > this.maxEntryCount)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/ContainerAllocationHistory.java#L65)**
     removes the oldest entry (`:66`).
   - Below the limit, the queue grows by one. At the limit, it stays at `maxEntryCount` (a FIFO ring).
   - The overshoot is only a transient `max+1` between add and remove, and it happens under the lock.
     Only one entry is removed per add. That is enough because the queue never exceeds `max+1` before
     the check. A value `<= 0` keeps the queue at 0 after each call.
5. The queue is never read in 3.4.2. `relaxableG` appears only at lines 41, 63, 65 and 66, and
   `getAllocationHistory()` (`AMRMClientRelayer.java:590`) has no caller in `src/main`. So the history is
   write-only, and its only effect is the heap it holds.
6. Lifetime: the relayer lives as long as the application attempt's interceptor. `FederationInterceptor.shutdown`
   (`FederationInterceptor.java:900-926`) shuts the home relayer down, and then it becomes garbage.

Bypasses: there is no other add path. The total NM bound is
`(running federated attempts on this NM) × (1 + secondary sub-clusters) × maxEntryCount × ~64-80 B`.
The key bounds each queue but not the number of queues.

**A4. Other consumers.** Other state in the same relayer grows with the application and is not
controlled by this key:
- `knownContainers` (`AMRMClientRelayer.java:107`): entries are removed on completion (`:487`), so it is
  bounded by live containers.
- `remotePendingAsks`, `askTimeStamp`, `pendingCountForMetrics` (`:90-105`).

The NM heap also holds container and application state, the NM state store and log aggregation.
The AMRMProxy itself holds a per-application interceptor pipeline.

**A5. Evidence beyond the source.** `hadoop-yarn-site/src/site/markdown/Federation.md` (sections on
AMRMProxy/NM configuration, about lines 890-901 and 1040-1095) shows how to enable the AMRMProxy with
`FederationInterceptor` and the ZooKeeper state store. Hadoop 3.4.2 docs:
https://hadoop.apache.org/docs/r3.4.2/hadoop-yarn/hadoop-yarn-site/Federation.html. No JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** For a running federated application, the number of
`(timestamp, latency)` entries that an `AMRMClientRelayer`'s `ContainerAllocationHistory` keeps on the
NodeManager heap is `min(R, max)`, where `R` is the number of relaxable allocations recorded and `max` is
`yarn.federation.amrmproxy.allocation.history.max.entry`. The heap the history retains is about
`min(R, max) × 64-80 B` and does not grow with `R` once `R > max`. If entries or retained bytes keep
growing past `max`, the claim is wrong.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+.
- Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`.
- Build: `cd /mydata/<run>/src && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common -am install -DskipTests -Dmaven.javadoc.skip=true`.
- Add a new test `src/test/java/org/apache/hadoop/yarn/server/TestContainerAllocationHistoryCap.java` in
  `hadoop-yarn-server-common`, in the copy only.
- Run: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common test -Dtest=TestContainerAllocationHistoryCap -DargLine="-Xmx1g -Xms1g -XX:+UseSerialGC"`.

> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node.** Source copy with
> `copy-source.sh /mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`,
> which already holds every 3.4.2 module; the test runs with `mvn -B test` (online; offline Maven on `pc75` lacks surefire's
> JUnit Platform provider) inside the `hadoop-yarn-server-common` module of the copy. Surefire ignores `-DargLine`
> (`hadoop-project/pom.xml` sets `<argLine>${maven-surefire-plugin.argLine}</argLine>`): the argLine is passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx1g -Xms1g -XX:+UseSerialGC"` and checked from inside the test (max heap ≥ 0.9 GB,
> GC beans `Copy` + `MarkSweepCompact`). The test is JUnit 4, like `TestAMRMClientRelayer` in the same package.

**B2b. Knobs.** Set `yarn.federation.amrmproxy.allocation.history.max.entry` on a `new Configuration()`
passed to the constructor. Values:
- `0`: degenerate case;
- `100`: the default;
- `10000`;
- `1000000`: large enough for a heap delta that MXBeans can see (about 64-80 MB).

**B2c. Workload.**
1. Build the inputs:
   - `ResourceRequestSet set = new ResourceRequestSet(new ResourceRequestSetKey(0L, Priority.newInstance(1), Resource.newInstance(1024,1), ExecutionType.GUARANTEED))`.
     Its `relaxable` defaults to true (`ResourceRequestSet.java:54`).
   - A non-relaxable set: call `set2.addAndOverrideRR(rr)` with an ANY `ResourceRequest` that has `relaxLocality=false`.
   - One reusable `Container`, built with `Container.newInstance(ContainerId..., NodeId.newInstance("h",1), "h:1", Resource.newInstance(1024,1), Priority.newInstance(1), null)`.
     The method does not store it.
2. Per knob value, call `addAllocationEntry(container, set, System.nanoTime(), 1000L + i)` for
   `N = 2 × max` calls (at least 1000). Use a fresh timestamp and a latency above 127, so each entry holds two uncached `Long`s.
3. For `max = 1000000`, also run `N = 500000`, which is below the cap.

**B2d. Observables and instruments.**
- Queue size: read `relaxableG` by reflection (`Field f = ContainerAllocationHistory.class.getDeclaredField("relaxableG"); f.setAccessible(true); ((Queue<?>) f.get(h)).size()`).
  Sample it after every `max/10` calls.
- Retained heap: `System.gc()` three times, then `MemoryMXBean.getHeapMemoryUsage().getUsed()`, before
  and after the loop, with the history object still reachable.
- The real resource, the NM heap, is not observed in this tier.

**B2e. Procedure.**
1. Write the test with one method per knob value. Each method prints `max`, `N`, `size` at every
   sample, and the heap delta.
2. Add an assert-free control method for the non-relaxable set: N = 1000 calls, then print the size.
3. Run it with the command in B2a. Capture the console output to `/mydata/<run>/unit.log`.

> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
> - **Arms, one surefire JVM each** (`mvn -B test -Dtest=TestContainerAllocationHistoryCap#<method>`, in this order):
>   `testMax0` (max 0, N = 1000), `testMax100` (100, N = 1000), `testMax10000` (10000, N = 20,000),
>   `testMax1000000Below` (10⁶, N = 500,000), `testMax1000000` (10⁶, N = 2,000,000), **`testUncapped`**
>   (`Integer.MAX_VALUE`, N = 2,000,000; added as a second positive control: the same loop with no binding cap), and
>   `testNonRelaxable` (100, N = 1000, ANY ask with `relaxLocality=false`). The knob is set on a `new Configuration()` and read
>   back from `maxEntryCount` by reflection; each JVM also prints what a history built from an unset `YarnConfiguration` reads
>   (the default, expected 100).
> - **Inside each JVM:** warm-up (2,000 calls on a throw-away history with max 100, then dropped); one discarded "settle"
>   reading; reading **before**; the N calls `addAllocationEntry(c, set, System.nanoTime(), 1000L + i)`, i = 0..N−1, reading
>   `relaxableG.size()` after **every** call (largest value = `maxSeen`) and logging it every max/10 calls (N/10 when max is 0
>   or uncapped); reading **after** while the test still holds the history. A reading = `System.gc()` + `System.runFinalization()`
>   ×3, then the `DiagnosticCommand` MBean's `gcClassHistogram` (a full GC; live objects only) → instance counts and bytes of
>   `java.util.AbstractMap$SimpleEntry`, `java.util.LinkedList$Node`, `java.lang.Long` and the histogram `Total` bytes; then the
>   `MemoryMXBean` used heap (secondary, not a verdict reading).
> - **Heap delta D** (the B2d retained-heap observable) = histogram `Total` after − before in the same JVM; b = D / final size.
> - **Eviction order** (direct evidence of the disallow branch): the latency value of the queue head (oldest entry) and tail
>   after the loop; with oldest-first removal the head is 1000 + N − size and the tail 999 + N.
> - Output line per arm: `CAH,<arm>,maxRead,N,size,maxSeen,headLatency,tailLatency,dSimpleEntry,dNode,dLong,dBytesSENode,D,Du,b,insertMs`.
>   The non-relaxable arm also counts `allocation history ignoring … relax locality is false` lines in its surefire output.
>   Known-answer check after the arms: the module's existing `TestAMRMClientRelayer`. Wall-clock cap per arm 20 min.

> **A9 (stage 4, 2026-12-05 15:00 MST, runbook defect 1 of run 1; claim, bands and rows unchanged) — B2c non-relaxable set.**
> In the first unit attempt the non-relaxable arm stopped with `YarnException: None compatible asks` before any call:
> `ResourceRequest.newInstance(priority, ANY, resource, 1, false)` sets `allocationRequestId` −1, while the set was keyed with
> id 0, so `addAndOverrideRR` (`ResourceRequestSet.java:80-83`) rejected it. Fix: the non-relaxable set is keyed from the ask
> itself (`new ResourceRequestSet(new ResourceRequestSetKey(rr))`), as `AMRMClientRelayer.addNewAsks` does; the container is
> unchanged (the method does not match keys). The unit tier restarts from its beginning with all seven arms; the first
> attempt's logs are kept as `logs/unit-attempt1/`.

**B2f. Predictions.**
- `max=0`: size 0 throughout.
- `max=100`: size = min(i, 100). The final size is 100. The heap delta is in GC noise (under 1 MB).
- `max=10000`: final size 10000. The heap delta is under 2 MB.
- `max=1000000`:
  - With N = 500000: size 500000, heap delta about 40 MB (30-50 MB).
  - With N = 2000000: size 1000000, heap delta about 80 MB (60-100 MB). That is about twice the
    N = 500000 delta, not four times.
- Non-relaxable set: size 0.

> **A3 (stage 4, 2026-12-05, before any reading) — B2f as bands.** Per entry the queue holds one `LinkedList$Node` (24 B),
> one `SimpleEntry` (24 B) and two uncached `Long`s (16 B each; the timestamp is `nanoTime`, the latency ≥ 1000): 80 B.
> MB = 10⁶ B.
> - Every relaxable arm: final size = `min(N, max)` exactly and `maxSeen` = `min(N, max)` (never above max after a call);
>   for size > 0, head latency = 1000 + N − size and tail = 999 + N.
> - Class deltas (after − before): `SimpleEntry` and `LinkedList$Node` each ∈ [size, size + 50]; `Long` ∈ [2·size, 2·size + 100].
> - D: max 0 |D| ≤ 200 KB (the instrument check); max 100 D ≤ 1 MB; max 10000 D ≤ 2 MB; 10⁶ / N = 500,000 D ∈ [30, 50] MB;
>   10⁶ / N = 2,000,000 D ∈ [60, 100] MB; uncapped D ∈ [120, 200] MB.
> - Ratios: D(10⁶, N = 2·10⁶) / D(10⁶, N = 5·10⁵) ∈ [1.6, 2.4] (about 2, not 4); D(uncapped) / D(10⁶, N = 5·10⁵) ∈ [3.2, 4.8].
> - b = D / size ∈ [64, 96] B for each arm with size ≥ 10,000.
> - Non-relaxable: size 0 and 1000 `relax locality is false` lines.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Final size = `min(N, max)` for every knob and the heap delta is about `size × 64-96 B` | Mechanism works as traced; claim holds at unit level |
| Size exceeds `max` (beyond the transient +1) or keeps growing with N | Claim wrong: cap not enforced |
| Heap delta at `max=10^6, N=2×10^6` about 4× the N=5×10^5 delta | Claim wrong for retained memory (entries leak elsewhere) |
| Non-relaxable control shows size > 0 | Trace of the relaxable guard is wrong |

> **A4 (stage 4, 2026-12-05, before any reading) — B2g completed: rows in order, the first that applies decides.** Claim
> tested: B1. Effect: Confirmed → `caps`; Refuted → `does not cap`; otherwise `undetermined`.
>
> | Row | Observation | Verdict |
> |---|---|---|
> | U0 | An arm did not run (surefire error, no `CAH` line), the argLine was not applied (max heap < 0.9 GB or another GC), `maxRead` ≠ the value set, or the max-0 arm has \|D\| > 200 KB | Invalid |
> | U1 | A positive control failed: the 10⁶ / N = 500,000 arm's size ≠ 500,000 or D outside [30, 50] MB, or the uncapped arm's size ≠ 2,000,000 or D(uncapped)/D(10⁶, 5·10⁵) outside [3.2, 4.8] | Not confirmed (the workload could not show the effect) |
> | U2 | A capped arm (max 0, 100, 10000, 10⁶) has `maxSeen` or final size > max | **Refuted** — does not cap |
> | U3 | Sizes capped, but D(10⁶, 2·10⁶)/D(10⁶, 5·10⁵) ≥ 3.2, or a capped arm's `SimpleEntry` or `Long` delta above twice its A3 upper bound (entries retained elsewhere) | **Refuted** — does not cap (retained memory) |
> | U4 | Every A3 band met for the six relaxable arms | **Confirmed** — caps |
> | U5 | Anything else (e.g. sizes exact but a heap band missed) | Not confirmed |
>
> The non-relaxable arm (B2g row 4) tests the trace of the guard, not the cap: size > 0 is recorded in section D as a trace
> error and does not change the row above.

**B2h. Controls.**
- The below-cap run (N = 500000 with max = 10^6) is the positive control. The same loop should move
  the heap linearly where the cap does not bind.
- The serial GC and fixed heap reduce noise.
- A fresh JVM fork per method (`-DreuseForks=false` or one `-Dtest=Class#method` per run) avoids
  carry-over between methods.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed. The run directory is `/mydata/<run>/` on local disk with at
  least 20 GB free.
- Build: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` in the local copy. Unpack
  `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`.
- Processes:
  - ZooKeeper, standalone, from the bundled jar:
    `java -cp "$(/mydata/<run>/hadoop/bin/hadoop classpath)" org.apache.zookeeper.server.ZooKeeperServerMain 2181 /mydata/<run>/zk &`.
    Pick a free port.
  - HDFS: NameNode and DataNode, with `fs.defaultFS=hdfs://localhost:9000`. HDFS is needed by
    MapReduce staging.
  - One ResourceManager.
  - One NodeManager, with `HADOOP_HEAPSIZE_MAX=1g` and `YARN_NODEMANAGER_OPTS="-XX:+UseSerialGC"`.
- Directories: set `hadoop.tmp.dir`, `dfs.namenode.name.dir`, `dfs.datanode.data.dir`,
  `yarn.nodemanager.local-dirs`, `yarn.nodemanager.log-dirs` and `HADOOP_LOG_DIR` under `/mydata/<run>/`.
- `yarn-site.xml` on the RM and NM, following Federation.md (about lines 1040-1095):
  - `yarn.resourcemanager.cluster-id=SC1`
  - `yarn.federation.enabled=true`
  - `yarn.federation.failover.enabled=false`
  - `yarn.federation.non-ha.enabled=true`
  - `yarn.federation.state-store.class=org.apache.hadoop.yarn.server.federation.store.impl.ZookeeperFederationStateStore`
  - `hadoop.zk.address=localhost:2181`
  - `yarn.nodemanager.amrmproxy.enabled=true`
  - `yarn.nodemanager.amrmproxy.interceptor-class.pipeline=org.apache.hadoop.yarn.server.nodemanager.amrmproxy.FederationInterceptor`
  - `yarn.nodemanager.resource.memory-mb=16384`
  - `yarn.scheduler.minimum-allocation-mb=1024`
  - `yarn.nodemanager.aux-services=mapreduce_shuffle`
  - `yarn.nodemanager.vmem-check-enabled=false`
- The default policy manager is `UniformBroadcastPolicyManager` (`YarnConfiguration.java:4145`). It is
  used through the XML fallback (`FederationPolicyUtils.java:122-133`), so no policy needs to be seeded.
- `mapred-site.xml`:
  - `mapreduce.framework.name=yarn`
  - `mapreduce.map.memory.mb=1024`: this must equal the RM-normalized size, so the allocated
    container's resource matches the ask key exactly (`ResourceRequestSetKey.java:144-149`). Otherwise
    the entry is skipped.
  - `mapreduce.reduce.memory.mb=1024`
  - `yarn.app.mapreduce.am.resource.mb=1024`
  - `mapreduce.job.reduce.slowstart.completedmaps=1.0`

> **A5 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution built on the
> node (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`) is copied to `/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1/hadoop` (`cp -a`), its
> `etc/hadoop` to `$R/conf` (`HADOOP_CONF_DIR`); logs in `$R/logs/daemons`, PIDs in `$R/pids`, all data (ZooKeeper, NameNode,
> DataNode, `hadoop.tmp.dir`, NM local and log dirs) under `$R/data`. Daemons start with `hdfs --daemon start …` /
> `yarn --daemon start …` (SSH to localhost fails on the nodes, so not `start-dfs.sh`/`start-yarn.sh`), with `ulimit -n 65536`.
> ZooKeeper: `java -Dzookeeper.admin.enableServer=false -Xmx512m -cp "$(hadoop classpath)" org.apache.zookeeper.server.ZooKeeperServerMain 2181 $R/data/zk`
> in the background (bundled `zookeeper-3.8.4.jar`), PID in `$R/pids/zk.pid`. NM JVM flags through
> `YARN_NODEMANAGER_OPTS="-Xms1g -Xmx1g -XX:+UseSerialGC"` only (not `HADOOP_HEAPSIZE_MAX`, which would apply to every daemon),
> checked with `jcmd <pid> VM.flags`. `hadoop.zk.address` is set in `core-site.xml` and `yarn-site.xml`; `mapred-site.xml`
> adds `HADOOP_MAPRED_HOME` for the AM, map and reduce environments. Everything else as B3a.

**B3b. Knobs.** Set `yarn.federation.amrmproxy.allocation.history.max.entry` in the NM's
`yarn-site.xml` to `100` (default) and to `100000` (well above the workload). Restart the NM between
values with `yarn --daemon stop nodemanager` / `start`. Optional: `10` as an extra point.

**B3c. Workload.**
- Command: `yarn jar $HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -m 2000 -r 1 -mt 1 -rt 900000`.
- The sleep job's splits have no hosts, so every map ask is ANY with `relaxLocality=true`.
- Each map container is one new relaxable allocation, so `R` is about 2000 (about 2001 with the
  reducer, which has priority 10 and its own key).
- At about 15 concurrent 1 GB maps and about 3 s each, the maps finish in about 7 min.
- The reducer then sleeps 15 min. That holds the AM, and so the interceptor and relayer, alive for
  measurement.
- `R = 2000` is 20× the default cap and 0.02× the large one.

**B3d. Observables and instruments.**
- **Primary: entries recorded.** Count the NM-log lines `allocation history ignoring` for the
  application. The logger is the `AMRMClientRelayer` class logger (`ContainerAllocationHistory.java:36`).
  Recorded entries = (allocated containers seen by the relayer, from the RM app attempt REST
  `/ws/v1/cluster/apps/<id>/appattempts` or the job counter `TOTAL_LAUNCHED_MAPS`+1) − ignored lines.
  This gives `R`.
- **Primary: retained heap.** Run `jcmd <NM pid> GC.class_histogram` (a full GC, live objects):
  - once before job submission (baseline);
  - once after all maps finish while the reducer sleeps;
  - once after the job ends.

  Take the instance counts and bytes of `java.util.AbstractMap$SimpleEntry` and
  `java.util.LinkedList$Node`.
- Optional exact check: `jcmd <pid> GC.heap_dump /mydata/<run>/nm.hprof`, then the `relaxableG` size
  of the `ContainerAllocationHistory` instance (one per relayer) in any hprof viewer.
- What cannot be seen directly: other NM objects of the same classes. Handle this by subtracting the
  baseline and comparing the two knob values.

**B3e. Procedure.**
1. Start ZooKeeper, then `start-dfs.sh` and `start-yarn.sh`.
2. Check that the RM registered SC1 in the state store (RM log `FederationStateStoreService`) and that
   the NM log shows the AMRMProxy started.
3. Run `hdfs dfs -mkdir -p /user/$USER`.
4. For the knob value 100:
   - Restart the NM.
   - Take the baseline histogram.
   - Submit the job in the background.
   - Poll `mapred job -status` until maps reach 100%, then wait 60 s.
   - Take histogram 2, plus the heap dump if wanted.
   - Wait for the job to finish (or `yarn application -kill`), then take histogram 3.
   - Grep the NM log for `allocation history ignoring` and `Creating policy manager`.
5. Repeat step 4 with 100000.
6. Control run (B3h): `yarn.nodemanager.amrmproxy.enabled=false`, 100000, same job.
7. Stop everything (B4).

> **A6 (stage 4, 2026-12-05, before any reading) — B3b–B3e made decidable.**
> - **Knob values:** 100 (default), **1000** (replaces the optional 10, so three values are compared and the middle one is
>   visible above the ΔE noise), 100000; then the control (`yarn.nodemanager.amrmproxy.enabled=false`, knob 100000). Order:
>   100, 1000, 100000, control. One ZooKeeper, NameNode, DataNode and RM for the whole tier; the NM is stopped, `yarn-site.xml`
>   rewritten and the NM started again for each arm (fresh NM log per arm).
> - **Per arm:** wait until the RM REST `/ws/v1/cluster/nodes` shows the NM RUNNING, then 60 s; **h1** (baseline); submit the
>   B3c sleep job in the background; poll `mapred job -status` every 20 s until `map() completion: 1.0` (stop condition: 40 min,
>   or the job FAILED/KILLED → row K0); wait 60 s; count R (below); **h2**; heap dump + jhat (federated arms); `yarn application -kill`;
>   wait for the client to exit and 60 s more; **h3**.
> - **A reading** (h1, h2, h3) = two `jcmd <NM pid> GC.class_histogram` 20 s apart; the second is the reading (the first
>   absorbs start-up and job garbage). ΔE = `AbstractMap$SimpleEntry` instances (reading − h1); Δbytes = `SimpleEntry` +
>   `LinkedList$Node` bytes (reading − h1). Instance counts of `ContainerAllocationHistory`, `AMRMClientRelayer` and
>   `FederationInterceptor` are logged too.
> - **R at h2 time:** R_acq = distinct non-AM container ids of the application with `Transitioned from ALLOCATED to ACQUIRED` in
>   the RM log (every container the AM pulled through `allocate`, i.e. every container the relayer's `updateMetrics` saw);
>   I = NM-log lines `allocation history ignoring` naming the application's containers (split by kind: `no matching request key
>   found` / `relax locality is false`); **R_rec = R_acq − I**.
> - **Exact queue size (the B3d optional check, made a reading):** after h2, `jcmd <NM pid> GC.heap_dump` (live objects) and
>   JDK 8 `jhat` OQL `select x.maxEntryCount + ',' + x.relaxableG.size from org.apache.hadoop.yarn.server.ContainerAllocationHistory x`.
>   Instrument check before run 1: the same OQL on a JVM holding a known 123-entry `relaxableG` with `maxEntryCount` 77 returned
>   `77,123`. The dump is deleted after the query. If jhat cannot produce a number in an arm (a tool failure), that arm is
>   decided by its ΔE bands alone and the gap is recorded.
> - **Setup checks:** RM log `Successfully registered for federation subcluster` before the first arm; for each federated arm the
>   NM log has `AMRMProxyService listening`, `Initializing Federation Interceptor`, `Creating policy manager of type` and
>   `RegisteringAM`; the control arm has none of the interceptor lines.

> **A10 (stage 4, 2026-12-05 15:05 MST, runbook defect 2 of run 1; claim, bands and rows unchanged) — B3a/B3e job routing.**
> In the first cluster attempt (arm knob 100) the job ran but never reached the AMRMProxy: with `yarn.federation.enabled=true`
> on the NM, `AMRMProxyService.processApplicationStartRequest` (`AMRMProxyService.java:405-412`, `checkIfAppExistsInStateStore`
> `:789-801`) builds the interceptor pipeline only for applications whose home sub-cluster is in the federation state store,
> which only the Router writes (`FederationClientInterceptor.java:2219`); a job submitted straight to the RM is skipped (NM log:
> `ZookeeperFederationStateStore: Application … does not exist`, no `Callback received for initializing request processing
> pipeline`, no `Initializing Federation Interceptor`). B3a also lacked the client-side scheduler address. Fix, as
> Federation.md ("Running a Sample Job", Router and Yarn-Client sections): a Router (`yarn --daemon start router`, with
> `yarn.router.clientrm.interceptor-class.pipeline=org.apache.hadoop.yarn.server.router.clientrm.FederationClientInterceptor`)
> started after the RM, and a separate client configuration `$R/conf-client` (the cluster's plus
> `yarn.resourcemanager.address=localhost:8050`, the Router, and `yarn.resourcemanager.scheduler.address=localhost:8049`, the
> AMRMProxy; `localhost:8030`, the RM, for the AMRMProxy-off control, where nothing listens on 8049). The sleep job is submitted
> with `HADOOP_CONF_DIR=$R/conf-client`; status polling and the kill still talk to the RM directly. A6's setup checks add the NM-log
> line `Callback received for initializing request processing pipeline` and the application id in the Router log. The cluster tier
> restarts from its beginning (fresh ZooKeeper, HDFS and logs); the first attempt's logs are kept as `logs/cluster-attempt1/`
> and `logs/daemons-attempt1/`.

> **A11 (stage 4, 2026-12-05 15:11 MST, runbook defect 3 of run 1; claim, bands and rows unchanged) — B3e start order.** In the
> second cluster attempt the Router refused the submission (`FederationPolicyException: No active SubCluster available to submit
> the request`): the RM registers SC1 in state `SC_NEW` and marks it `SC_RUNNING` only with its first membership heartbeat, 30 s
> later (`yarn.federation.state-store.heartbeat.initial-delay`, default 30; RM log `Started federation membership heartbeat with
> interval: 300 and initial delay: 30`), and the Router, started 2 s after registration, caches the active list for 300 s
> (`yarn.federation.cache-ttl.secs`). Fix: after registration the harness polls the state store (`harness/ScState.java`,
> `FederationStateStoreFacade.getSubClusters(false)` with caching off) every 5 s until SC1 is `SC_RUNNING` (stop condition 120 s),
> and only then starts the Router and the first NM; the state is logged again before each submission. The cluster tier restarts
> from its beginning; the second attempt's logs are kept as `logs/cluster-attempt2/` and `logs/daemons-attempt2/`.

**B3f. Predictions.** Let ΔE be the increase of `SimpleEntry` instances from baseline to histogram 2.
- Knob = 100: ΔE ≤ about 100 + noise (under 300). The ΔBytes of SimpleEntry+Node are under 50 KB.
- Knob = 100000: ΔE ≈ R_recorded (≥ 1800, about 2000). The ΔBytes of SimpleEntry+LinkedList$Node
  are ≈ R × 48 B, about 96 KB (≥ 80 KB).
- After the job ends: ΔE falls back to about 0 for both values.
- A heap dump shows `relaxableG.size == 100` with the default and `== R_recorded` with 100000.
- If ΔE at 100000 is no larger than at 100 even though R ≈ 2000 entries were recorded per the log,
  the trace is wrong.

> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands.** Validity: R_rec ≥ 1500 in each federated arm (15× the
> default, 1.5× the 1000 arm).
> - Knob 100: jhat `100,100` (one instance); ΔE(h2) ∈ [−200, 300].
> - Knob 1000: jhat `1000,1000`; ΔE(h2) ∈ [700, 1300].
> - Knob 100000: jhat `100000,S` with |S − R_rec| ≤ 5; ΔE(h2) ∈ [R_rec − 300, R_rec + 300]; Δbytes(h2) ≥ 0.8 × 48 B × R_rec.
> - Every federated arm: one `ContainerAllocationHistory` instance at h2 (one sub-cluster, so no UAM relayer); ΔE(h3) ∈ [−300, 300]
>   after the job ended (the history is released with the attempt).
> - Control: ΔE(h2) ∈ [−300, 300]; no `allocation history` and no `Federation Interceptor` lines in its NM log; maps reached 100 %.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| ΔE ≈ 100 at knob 100 and ≈ R at knob 100000, both drop after job end | Claim confirmed: retained history heap follows `min(R, max)` |
| ΔE ≈ R at knob 100 | Claim wrong: cap not enforced on the real path |
| ΔE ≈ 0 at both values and log shows most containers "ignoring" | Limit never reached (key mismatch/non-relaxable): not confirmed; fix resource normalization and rerun |
| No FederationInterceptor in NM log / job not routed via AMRMProxy | Setup invalid: not confirmed |
| Control (AMRMProxy off) shows the same ΔE as knob 100000 | Increase came from elsewhere; claim not confirmed |

> **A8 (stage 4, 2026-12-05, before any reading) — B3g completed: rows in order, the first that applies decides.** Claim
> tested: B1. Effect: Confirmed → `caps`; Refuted → `does not cap`; otherwise `undetermined`.
>
> | Row | Observation | Verdict |
> |---|---|---|
> | K0 | Setup invalid: SC1 not registered, a federated arm without the A6 interceptor lines for its application, maps not at 100 % within 40 min, wrong NM heap flags, or a histogram missing | Invalid (not confirmed) |
> | K1 | R_rec < 1500 in a federated arm (most allocations ignored: key mismatch or not relaxable) | Not confirmed (limit never reached) |
> | K2 | A control failed: the control's ΔE(h2) outside [−300, 300], or at knob 100000 ΔE(h2) < R_rec − 300 and jhat does not show S = R_rec (the uncapped arm did not move) | Not confirmed |
> | K3 | At knob 100 or 1000: jhat size > knob, or ΔE(h2) > knob + (R_rec − knob)/2 (closer to R than to the cap) | **Refuted** — does not cap |
> | K4 | Every A7 band met | **Confirmed** — caps |
> | K5 | Anything else | Not confirmed |

**B3h. Controls.**
- The run at knob 100000 is the positive control. It uses the same workload as the knob-100 run and
  shows that history usage moves when the cap does not bind.
- AMRMProxy disabled: no relayer, so ΔE is about 0 from this source.
- The histogram after the job ends shows that the queue is per-attempt state that is released.
- `GC.class_histogram` forces a full GC, so only live objects are counted.
- RSS is not used, because the effect (≤ 0.1 MB at R = 2000) is far below RSS noise. Object counts are
  the instrument at cluster scale.

**B4. Risks and cleanup.**
- Unit tier: only the copied tree under `/mydata/<run>/src` is used, and nothing is added to the shared tree.
- Cluster tier:
  - About 2000 short JVM containers load the host's CPU. Lower `-m` to 1000 if the host is shared.
    That still gives R ≫ 100.
  - Disk use: a few GB in local-dirs and logs.
  - Ports: 9000, 9870, 8088, 8030-8033, 8040-8042, 8049 (AMRMProxy) and 2181. Check that they are free
    first with `ss -ltn`.
- Cleanup:
  1. `yarn application -kill` any running app.
  2. `stop-yarn.sh`, then `stop-dfs.sh`.
  3. Kill the ZooKeeperServerMain java process.
  4. `jps` must show none of NameNode, DataNode, ResourceManager, NodeManager, ZooKeeperServerMain,
     MRAppMaster or YarnChild.
  5. `rm -rf /mydata/<run>/{zk,tmp,nm-local,nm-logs}` after saving the logs and histograms.

## C. Sources read

hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/ContainerAllocationHistory.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/AMRMClientRelayer.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/scheduler/ResourceRequestSet.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/scheduler/ResourceRequestSetKey.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/uam/UnmanagedApplicationManager.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/main/java/org/apache/hadoop/yarn/server/federation/policies/FederationPolicyUtils.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common/src/test/java/org/apache/hadoop/yarn/server/TestAMRMClientRelayer.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/amrmproxy/FederationInterceptor.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/api/records/Container.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-site/src/site/markdown/Federation.md
hadoop-project/pom.xml
https://hadoop.apache.org/docs/r3.4.2/hadoop-yarn/hadoop-yarn-site/Federation.html (cited, same content as Federation.md)

## D. Stage-4 feedback

**2026-12-05 — stage 4, run 1 on `pc75` (Jingsong), results `~/writeup-hadoop/out/o60/results.md`.** Unit **Not confirmed** (U5:
one A3 band missed, every cap reading as U4); cluster **Confirmed — caps** (K4); outcome class **undetermined** (owner call: true
positive if the b band is read with the corrected per-entry size). Not committed by the worker (case file and results outside the
repository; repository HEAD at the run `7903bcb3b`).

- **Amendments before run 1:** A1–A8 (node paths, no `-am install`, surefire argLine property, one JVM per unit arm, histogram live
  bytes, `maxSeen` and eviction order, an uncapped unit arm, a third cluster value 1000, R_rec from RM/NM logs, jhat queue size,
  bands, complete conclusions tables). **Runbook defects (A9–A11):** (1) the harness keyed the non-relaxable set with id 0 while
  `ResourceRequest.newInstance` sets −1; (2) **B3 as written cannot exercise the path**: with federation on, the NM's AMRMProxy
  ignores applications that are not in the state store, i.e. not submitted through a Router, and B3a had no client scheduler address
  (A10 adds a Router and a client configuration, as Federation.md documents); (3) the Router must start after SC1 turns
  `SC_RUNNING` (30 s after registration), or it caches an empty active list for 300 s (A11). Each tier restarted; bands and rows
  unchanged.
- **Readings:** unit queue size = `min(N, max)` exactly in all arms (0 / 100 / 10,000 / 500,000 / 1,000,000; uncapped 2,000,000),
  never above max after a call, oldest entries evicted first; D = 1.9 KB / 19 KB / 0.96 MB / 47.9 MB / 95.9 MB / 191.8 MB (ratios
  2.00 and 4.01); non-relaxable size 0 with 1000 `relax locality is false` lines. Cluster (2000-map sleep job through
  `FederationInterceptor`, R_rec ≈ 2002): `relaxableG.size` (jhat) = 100 / 1000 / 2002 at knob 100 / 1000 / 100000, live
  `SimpleEntry` +100 / +1000 / +2002, back to 0 after the job; AMRMProxy-off control +0.
- **Per-entry size is 96 B, not 64–80 B** (A2, B1, B2f, B3f): a `Long` is 24 B on a 64-bit JVM with compressed oops, and MR
  containers carry `allocationRequestId` −1, so the latency is a computed, uncached `Long` (`AMRMClientRelayer.java:457-472`), not the
  cached −1. A3's b band [64, 96] B therefore has its upper edge at the exact value, and the max-10000 arm's fixed residue of 3,080 B
  (outside the history classes) put b at 96.308 B → U5.
- **B3a/B3e:** submit through a Router with `yarn.resourcemanager.address` = Router and `yarn.resourcemanager.scheduler.address` =
  `localhost:8049` in a separate client configuration; start the Router only after SC1 is `SC_RUNNING`; use `--daemon` starts (no
  SSH to localhost on the nodes); `HADOOP_HEAPSIZE_MAX` applies to every daemon (use `YARN_NODEMANAGER_OPTS`).
- **B3c:** 2000 maps took 800–824 s per arm on `pc75`, not ~7 min. The last container of the map key is ignored (`no matching
  request key found`) because the AM's ANY count reaches 0 first; R_rec = R_acq − 1.
