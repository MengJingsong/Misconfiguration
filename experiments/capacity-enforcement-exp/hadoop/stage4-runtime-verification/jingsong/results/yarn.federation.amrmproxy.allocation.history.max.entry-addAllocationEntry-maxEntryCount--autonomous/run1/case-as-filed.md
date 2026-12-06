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

**B2f. Predictions.**
- `max=0`: size 0 throughout.
- `max=100`: size = min(i, 100). The final size is 100. The heap delta is in GC noise (under 1 MB).
- `max=10000`: final size 10000. The heap delta is under 2 MB.
- `max=1000000`:
  - With N = 500000: size 500000, heap delta about 40 MB (30-50 MB).
  - With N = 2000000: size 1000000, heap delta about 80 MB (60-100 MB). That is about twice the
    N = 500000 delta, not four times.
- Non-relaxable set: size 0.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Final size = `min(N, max)` for every knob and the heap delta is about `size × 64-96 B` | Mechanism works as traced; claim holds at unit level |
| Size exceeds `max` (beyond the transient +1) or keeps growing with N | Claim wrong: cap not enforced |
| Heap delta at `max=10^6, N=2×10^6` about 4× the N=5×10^5 delta | Claim wrong for retained memory (entries leak elsewhere) |
| Non-relaxable control shows size > 0 | Trace of the relaxable guard is wrong |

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

**B3f. Predictions.** Let ΔE be the increase of `SimpleEntry` instances from baseline to histogram 2.
- Knob = 100: ΔE ≤ about 100 + noise (under 300). The ΔBytes of SimpleEntry+Node are under 50 KB.
- Knob = 100000: ΔE ≈ R_recorded (≥ 1800, about 2000). The ΔBytes of SimpleEntry+LinkedList$Node
  are ≈ R × 48 B, about 96 KB (≥ 80 KB).
- After the job ends: ΔE falls back to about 0 for both values.
- A heap dump shows `relaxableG.size == 100` with the default and `== R_recorded` with 100000.
- If ΔE at 100000 is no larger than at 100 even though R ≈ 2000 entries were recorded per the log,
  the trace is wrong.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| ΔE ≈ 100 at knob 100 and ≈ R at knob 100000, both drop after job end | Claim confirmed: retained history heap follows `min(R, max)` |
| ΔE ≈ R at knob 100 | Claim wrong: cap not enforced on the real path |
| ΔE ≈ 0 at both values and log shows most containers "ignoring" | Limit never reached (key mismatch/non-relaxable): not confirmed; fix resource normalization and rerun |
| No FederationInterceptor in NM log / job not routed via AMRMProxy | Setup invalid: not confirmed |
| Control (AMRMProxy off) shows the same ΔE as knob 100000 | Increase came from elsewhere; claim not confirmed |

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

none yet
