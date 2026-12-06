#!/usr/bin/env python3
# Inserts the dated stage-4 amendments A1-A8 (2026-12-05, before any reading) into the order-60 case file.
import sys
p = sys.argv[1]
t = open(p).read()
assert 'A1 (stage 4, 2026-12-05' not in t, 'already amended'
R = '/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1'
A = {}
A['**B2b. Knobs.**'] = f"""> **A1 (stage 4, 2026-12-05, before any reading) — B2a on the stage-4 node.** Source copy with
> `copy-source.sh {R}/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`,
> which already holds every 3.4.2 module; the test runs with `mvn -B test` (online; offline Maven on `pc75` lacks surefire's
> JUnit Platform provider) inside the `hadoop-yarn-server-common` module of the copy. Surefire ignores `-DargLine`
> (`hadoop-project/pom.xml` sets `<argLine>${{maven-surefire-plugin.argLine}}</argLine>`): the argLine is passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx1g -Xms1g -XX:+UseSerialGC"` and checked from inside the test (max heap ≥ 0.9 GB,
> GC beans `Copy` + `MarkSweepCompact`). The test is JUnit 4, like `TestAMRMClientRelayer` in the same package.

"""
A['**B2f. Predictions.**'] = """> **A2 (stage 4, 2026-12-05, before any reading) — B2b–B2e made decidable.**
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

"""
A['**B2g. Readings.**'] = """> **A3 (stage 4, 2026-12-05, before any reading) — B2f as bands.** Per entry the queue holds one `LinkedList$Node` (24 B),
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

"""
A['**B2h. Controls.**'] = """> **A4 (stage 4, 2026-12-05, before any reading) — B2g completed: rows in order, the first that applies decides.** Claim
> tested: B1. Effect: Confirmed → `caps`; Refuted → `does not cap`; otherwise `undetermined`.
>
> | Row | Observation | Verdict |
> |---|---|---|
> | U0 | An arm did not run (surefire error, no `CAH` line), the argLine was not applied (max heap < 0.9 GB or another GC), `maxRead` ≠ the value set, or the max-0 arm has \\|D\\| > 200 KB | Invalid |
> | U1 | A positive control failed: the 10⁶ / N = 500,000 arm's size ≠ 500,000 or D outside [30, 50] MB, or the uncapped arm's size ≠ 2,000,000 or D(uncapped)/D(10⁶, 5·10⁵) outside [3.2, 4.8] | Not confirmed (the workload could not show the effect) |
> | U2 | A capped arm (max 0, 100, 10000, 10⁶) has `maxSeen` or final size > max | **Refuted** — does not cap |
> | U3 | Sizes capped, but D(10⁶, 2·10⁶)/D(10⁶, 5·10⁵) ≥ 3.2, or a capped arm's `SimpleEntry` or `Long` delta above twice its A3 upper bound (entries retained elsewhere) | **Refuted** — does not cap (retained memory) |
> | U4 | Every A3 band met for the six relaxable arms | **Confirmed** — caps |
> | U5 | Anything else (e.g. sizes exact but a heap band missed) | Not confirmed |
>
> The non-relaxable arm (B2g row 4) tests the trace of the guard, not the cap: size > 0 is recorded in section D as a trace
> error and does not change the row above.

"""
A['**B3b. Knobs.**'] = f"""> **A5 (stage 4, 2026-12-05, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution built on the
> node (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`) is copied to `{R}/hadoop` (`cp -a`), its
> `etc/hadoop` to `$R/conf` (`HADOOP_CONF_DIR`); logs in `$R/logs/daemons`, PIDs in `$R/pids`, all data (ZooKeeper, NameNode,
> DataNode, `hadoop.tmp.dir`, NM local and log dirs) under `$R/data`. Daemons start with `hdfs --daemon start …` /
> `yarn --daemon start …` (SSH to localhost fails on the nodes, so not `start-dfs.sh`/`start-yarn.sh`), with `ulimit -n 65536`.
> ZooKeeper: `java -Dzookeeper.admin.enableServer=false -Xmx512m -cp "$(hadoop classpath)" org.apache.zookeeper.server.ZooKeeperServerMain 2181 $R/data/zk`
> in the background (bundled `zookeeper-3.8.4.jar`), PID in `$R/pids/zk.pid`. NM JVM flags through
> `YARN_NODEMANAGER_OPTS="-Xms1g -Xmx1g -XX:+UseSerialGC"` only (not `HADOOP_HEAPSIZE_MAX`, which would apply to every daemon),
> checked with `jcmd <pid> VM.flags`. `hadoop.zk.address` is set in `core-site.xml` and `yarn-site.xml`; `mapred-site.xml`
> adds `HADOOP_MAPRED_HOME` for the AM, map and reduce environments. Everything else as B3a.

"""
A['**B3f. Predictions.**'] = """> **A6 (stage 4, 2026-12-05, before any reading) — B3b–B3e made decidable.**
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

"""
A['**B3g. Readings.**'] = """> **A7 (stage 4, 2026-12-05, before any reading) — B3f as bands.** Validity: R_rec ≥ 1500 in each federated arm (15× the
> default, 1.5× the 1000 arm).
> - Knob 100: jhat `100,100` (one instance); ΔE(h2) ∈ [−200, 300].
> - Knob 1000: jhat `1000,1000`; ΔE(h2) ∈ [700, 1300].
> - Knob 100000: jhat `100000,S` with |S − R_rec| ≤ 5; ΔE(h2) ∈ [R_rec − 300, R_rec + 300]; Δbytes(h2) ≥ 0.8 × 48 B × R_rec.
> - Every federated arm: one `ContainerAllocationHistory` instance at h2 (one sub-cluster, so no UAM relayer); ΔE(h3) ∈ [−300, 300]
>   after the job ended (the history is released with the attempt).
> - Control: ΔE(h2) ∈ [−300, 300]; no `allocation history` and no `Federation Interceptor` lines in its NM log; maps reached 100 %.

"""
A['**B3h. Controls.**'] = """> **A8 (stage 4, 2026-12-05, before any reading) — B3g completed: rows in order, the first that applies decides.** Claim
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

"""
for anchor, text in A.items():
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, text + anchor)
open(p, 'w').write(t)
print('amended', p)
