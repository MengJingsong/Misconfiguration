#!/usr/bin/env python3
# Inserts the dated stage-4 amendments A1-A8 (2026-12-06, before any reading) into the order-65 case file.
import sys
p = sys.argv[1]
t = open(p).read()
assert 'A1 (stage 4, 2026-12-06' not in t, 'already amended'
R = '/mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1'
A = {}
A['**B2b. Knobs.**'] = f"""> **A1 (stage 4, 2026-12-06, before any reading) — B2a on the stage-4 node (`pc82`).** Source copy with
> `copy-source.sh {R}/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which
> already holds every 3.4.2 module; the tests run with `mvn -B test` (online) inside the resourcemanager module of the copy. The
> test methods (A2) are inserted before the last `}}` of the copy's `TestZKRMStateStore.java` by `harness/unit-run.sh` from
> `harness/ZnodeLimitMethods.java.txt`. Surefire options are passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx2g -Dzookeeper.4lw.commands.whitelist=*"` (the plain `-DargLine` is ignored) and checked
> from inside the test (`ZNL-JVM` line: max heap, the 4lw property, a working `mntr`).

"""
A['**B2f. Predictions.**'] = """> **A2 (stage 4, 2026-12-06, before any reading) — B2b–B2e made decidable.**
> - **Two methods, one surefire JVM each** (`mvn -B test -Dtest=TestZKRMStateStore#<method>`), then the control
>   `testZKNodeLimit` in a third JVM. `testZnodeLimitBoundary`: L = 65536, then L = 262144, each with a fresh store
>   (`zkTester.getRMStateStore(conf)`; the L = 65536 store is closed first) on the same in-JVM `TestingServer`.
>   `testZnodeLimitDefault`: L = 1048576 (the default), with `hadoop.zk.num-retries=3` and `hadoop.zk.retry-interval-ms=200` so
>   that a ZooKeeper-side refusal ends in seconds instead of 1000 × 1 s retries.
> - **State.** `ApplicationStateData.newInstance(1352994193343, 1352994194577, ctx, "user")` with fixed times (so S depends
>   only on N); `ctx` = `ApplicationSubmissionContextPBImpl` with the app id and an AM `ContainerLaunchContextPBImpl` whose
>   environment is empty for S0 and `{PAD = "a" × N}` otherwise. S = `getProto().toByteArray().length`, the operand line 852
>   computes. N is found by N ← N + (target − S(N)) from N = target − S(0) − 16 (≤ 30 steps; an unreached target fails the test).
> - **Arms (app ids `application_1352994193343_0NNN`, one per arm).** L = 65536 and 262144: S0, L−1, L, L+1, L+50 000; at
>   L = 262144 also S = 115 536 (the L = 65536 arm's L+50 000; same S at two L); then the update arm: the L−1 app re-written
>   through `updateApplicationStateInternal` with S′ = L+50 000. L = 1048576: S0, L−16 384 (a large write below both
>   `jute.maxbuffer` and L), L+1, and L−1 **last** (the store's methods are `synchronized`, so a ZooKeeper-side hang must not
>   block the other arms). Each store call runs in a single-thread executor with a timeout (60 s; 120 s for L−16 384 and L+1;
>   180 s for default L−1; a timeout prints `TIMEOUT`).
> - **Observables per arm**, printed as
>   `ZNL,<L>,<label>,<seq>,<N>,<S>,<threw>,<dataLength|null>,<dApprox>,<dZnodes>,<pathLen>`: (i) S; (ii) the exception class
>   thrown by the store call, or `-`; (iii) `Stat.getDataLength()` of the app znode from the test's own Curator client
>   (`null` = absent); (iv) **ZooKeeper-side bytes**: the change of `zk_approximate_data_size` (`mntr` over a socket to the
>   TestingServer; ZooKeeper 3.8.4 computes it as Σ over all znodes of path length + data length, `DataTree.approximateDataSize`)
>   and of `zk_znode_count` across the call; (v) the znode path length (79 for these ids). ZooKeeper server heap is not
>   separable in this JVM (named gap; the cluster tier measures it). `Len error` lines in the surefire output are counted.

"""
A['**B2g. Readings.**'] = """> **A3 (stage 4, 2026-12-06, before any reading) — B2f made exact.** Source counted: `safeCreate` is one ZooKeeper `multi`
> (create fencing node, create app node, delete fencing node; `ZKCuratorManager.java:410-420, 457-490`), so the fencing node
> nets to zero in the data tree, and the request packet is S plus about 350 B of paths, ACLs and headers. The ZooKeeper 3.8.4
> server refuses any packet longer than `jute.maxbuffer` = 1 048 575 B (`NIOServerCnxn.readLength`, "Len error",
> `BinaryInputArchive.maxBuffer`; checked with `javap` on the distribution's `zookeeper-3.8.4.jar`).
>
> | L | arm | throws | dataLength | ΔapproxDataSize | Δznodes |
> |---|---|---|---|---|---|
> | 65536, 262144 | S0, L−1, L (and 115 536 at 262144) | `-` | S | S + 79 | +1 |
> | 65536, 262144 | L+1, L+50 000 | `StoreLimitException` | null | 0 | 0 |
> | 65536, 262144 | update L−1 → L+50 000 | `-` (no check on update) | L+50 000 | +50 001 | 0 |
> | 1048576 | S0, L−16 384 | `-` | S | S + 79 | +1 |
> | 1048576 | L+1 | `StoreLimitException` | null | 0 | 0 |
> | 1048576 | L−1 | not `StoreLimitException`: a ZooKeeper-side failure (connection loss after `Len error`) or `TIMEOUT` | null | 0 | 0 |
>
> The control `testZKNodeLimit` passes (`Tests run: 1, Failures: 0, Errors: 0`).

"""
A['**B2h. Controls.**'] = """> **A4 (stage 4, 2026-12-06, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
> The default-L L−1 arm is a side observation, not part of a verdict row (B2b: only the key's check is under test).
>
> | Row | Readings | Verdict |
> |---|---|---|
> | U0 | a method errored before its `ZNL-END` line, a `ZNL` line is missing, an arm's S ≠ its target, the `ZNL-JVM` check fails (no 4lw property or `mntr`), an S0 arm not stored, or the control `testZKNodeLimit` fails | Invalid — fix and re-run the tier |
> | U1 | any arm with S > L has a znode (dataLength not null) or did not throw `StoreLimitException`; or any arm with S ≤ L threw `StoreLimitException` (the default L−1 arm included) | **Refuted** — the creation boundary is not at L — does not cap (as traced) |
> | U2 | throws / dataLength as A3, but a refused arm moved ZooKeeper (ΔapproxDataSize ≠ 0 or Δznodes ≠ 0) or a stored create has ΔapproxDataSize ≠ S + 79 | Not confirmed — the check's outcome and ZooKeeper's bytes disagree |
> | U3 | every A3 row of L = 65536 and 262144 holds, default L+1 and L−16 384 hold, and the update arm reads dataLength = L+50 000 > L at both small L | **Confirmed — caps only on some paths (bypass)** |
> | U4 | as U3, but the update arm threw or dataLength ≤ L | Confirmed — caps (B1's update-bypass side claim refuted; to section D) |
>
> Side rows (to section D, not the verdict): default L−1 refused inside ZooKeeper (`Len error` ≥ 1, no znode) → at the default
> the effective per-znode cap is ZooKeeper's `jute.maxbuffer`, not this key; default L−1 stored → ZooKeeper took a request
> above 1 048 575 B (A3's source count wrong).

"""
A['**B3b. Knobs.**'] = f"""> **A5 (stage 4, 2026-12-06, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a …/hadoop-dist/target/hadoop-3.4.2 {R}/hadoop`); `HADOOP_CONF_DIR={R}/conf` (a copy of
> `etc/hadoop` with the B3a site files; NM memory 8192 MB instead of 4096, `yarn.nodemanager.vmem-check-enabled=false`); every
> data/log/PID dir under the run folder. **Daemons start with `--daemon`** (`hdfs --daemon start namenode|datanode`,
> `yarn --daemon start nodemanager|resourcemanager`; `start-dfs.sh`/`start-yarn.sh` need SSH to localhost, which fails on the
> nodes). ZooKeeper: `java -Dzookeeper.admin.enableServer=false -Dzookeeper.4lw.commands.whitelist=mntr,srvr,ruok,stat
> -Dzookeeper.preAllocSize=1 -Xmx512m -XX:+UseSerialGC -cp "$(hadoop classpath)" org.apache.zookeeper.server.ZooKeeperServerMain
> 2181 {R}/data/zk` (bundled `zookeeper-3.8.4.jar`; `preAllocSize=1` KiB so the transaction log's file size tracks the bytes
> written instead of 64 MiB steps). The RM log level of `org.apache.hadoop.yarn.server.resourcemanager.recovery.ZKRMStateStore`
> is DEBUG (`log4j.properties` of the run's conf), so the RM logs `Application state data size for <app> is <S>` for every
> refused app (`ZKRMStateStore.java:857-858`): S of a refused app is observed, not inferred. **Explicit waits:** ZooKeeper `ruok`
> = `imok`; `hdfs dfsadmin -safemode wait`; after each RM start a new `Transitioned to active state` line, one RUNNING node in
> `yarn node -list`, and the RM's `/conf` serving the arm's L (else the run stops). Scripts: `harness/cluster-run.sh`, driven by
> `harness/driver.sh` after the unit tier.

"""
A['**B3f. Predictions.**'] = """> **A6 (stage 4, 2026-12-06, before any reading) — B3b–B3e made decidable.**
> - **Arms, in this order** (P = total PAD bytes in `yarn.app.mapreduce.am.env`, k PAD variables of 64 000 B unless stated;
>   each job `hadoop jar …examples-3.4.2.jar pi -conf pads/<arm>.xml 1 10`, one at a time):
>   L = 131072: **K1** P = 0; **K2** P = 64 000; **K3** P = 256 000; **K4** calibration C: PAD0 = 64 000, PAD1 = x_C with
>   x_C = L − 2048 − S(K2) − 14 (aims at S ≈ L − 2048); **K5** E: x_E = x_C + (L − S(K4)), aims at S = L exactly (one retry
>   **K5r** with x_E + (L − S(K5)) if S(K5) ≠ L); **K6** F: x_F = x_E + (L + 1 − S(K5)), aims at S = L + 1.
>   RM restart with L = 524288: **K7** P = 0; **K8** P = 256 000 (K3's P); **K9** P = 448 000; **K10** P = 768 000.
>   RM restart with L = 1048576: **K11** P = 768 000. **K12** (information only): RM restart, list the apps it recovers.
> - **Per arm:** wait until the ZooKeeper zxid is unchanged over 5 s; reading R0; submit; as soon as the client log names the app
>   id, `stat` the znode `/rmstore/ZKRMStateRoot/RMAppRoot/<app>` with `ZooKeeperMain` (the **creation size** is the dataLength
>   of a stat with dataVersion 0); wait for the client to exit; `yarn application -status`; for an accepted app wait (≤ 60 s) for
>   dataVersion ≥ 1 and record the **final size** S_f; wait for zxid to settle; reading R1. Reading = `zk_approximate_data_size`
>   and `zk_znode_count` (`mntr`), Zxid (`srvr`), total size of `data/zk/version-2/log.*`, and `jmap -histo:live` of the ZooKeeper
>   JVM (`[B` bytes and `Total`). S of an accepted app = its creation size; of a refused app = the RM's DEBUG size line. Each
>   `ZooKeeperMain` stat opens and closes a session (2 small transactions), so zxid and the log grow a little in every arm; zxid
>   is recorded, not used as a criterion.
> - **Outputs:** `logs/cluster/arms.csv` (`label,L,P,k,app,client_rc,State,Final-State,S_create,dv_create,S_final,dv_final,
>   S_debug,diag_has_key`), `readings.csv` (`label,time,approx,znodes,zxid,logbytes,[B,Total`), per-arm client logs, status, RM
>   excerpts and histogram tops; ZooKeeper `Len error` and RM `StoreLimitException` counts at the end.

"""
A['**B3g. Readings.**'] = """> **A7 (stage 4, 2026-12-06, before any reading) — B3f as bands.** Source counted for the bands: the RM writes the app znode
> twice (create at submission, `setData` with the final state, `ZKRMStateStore.java:854-855, 899-904`), each a `multi` whose
> transaction carries the full data, so the transaction log grows by at least S + S_f per accepted app; the data tree holds S_f
> (one `byte[]`); ZooKeeper also keeps the last 500 committed proposals in heap (`ZKDatabase.addCommittedProposal`:
> the serialized transaction plus the `Request`), so heap may hold several copies of S and S_f while the run lasts. The app znode
> path is 63 characters; the attempt znode(s) add a few KB.
>
> | Arm | L | P | Outcome | S (observed) |
> |---|---|---|---|---|
> | K1 / K7 | 131072 / 524288 | 0 | accepted, SUCCEEDED | S0 (expected 1–30 KB) |
> | K2 | 131072 | 64 000 | accepted | S − S0 − P ∈ [0, 96] |
> | K3 | 131072 | 256 000 | refused | S − S0 − P ∈ [0, 192], S > L |
> | K4 | 131072 | 64 000 + x_C | accepted | S ∈ [L − 4096, L − 1] |
> | K5 (or K5r) | 131072 | 64 000 + x_E | accepted | S = L aimed; **S ∈ [L − 512, L] required** |
> | K6 | 131072 | 64 000 + x_F | refused | S = L + 1 aimed; **S ∈ [L + 1, L + 512] required** |
> | K8 | 524288 | 256 000 | accepted | S − S0′ − P ∈ [0, 192] |
> | K9 | 524288 | 448 000 | accepted | S − S0′ − P ∈ [0, 288] |
> | K10 | 524288 | 768 000 | refused | S − S0′ − P ∈ [0, 448], S > L |
> | K11 | 1048576 | 768 000 | accepted | as K10's S ± 64 |
>
> **Every accepted arm:** client exit 0, State FINISHED, Final-State SUCCEEDED; creation dataLength = S ≤ L (dataVersion 0);
> S_f ≥ S (dataVersion ≥ 1); ΔapproxDataSize (R1 − R0) ∈ [S_f + 63, S_f + 63 + 16 384]; Δznodes ∈ [1, 4];
> Δlog ∈ [S + S_f, S + S_f + 65 536]; Δ`[B` ≥ 0.9 × S_f.
> **Every refused arm:** client exit ≠ 0; State FAILED; diagnostics contain "exceeds the maximum allowed size for application data.
> See yarn.resourcemanager.zk-max-znode-size.bytes."; S (DEBUG) > L; no znode at either stat; ΔapproxDataSize = 0; Δznodes = 0;
> Δlog ≤ 8192 B (instrument sessions only); |Δ`[B`| ≤ 65 536 B.
> **Bypass (side claim):** S_f of K5 > L (the final update adds finish time and final state to an app stored at exactly L).
> Reported, not verdict criteria: the S − S0 − P bands (workload check) and the ratio Δ`[B` / (S + S_f) (copies held).

"""
A['**B3h. Controls.**'] = """> **A8 (stage 4, 2026-12-06, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Readings | Verdict |
> |---|---|---|
> | C0 | ZooKeeper or a daemon not up, the RM's `/conf` not serving the arm's L, K1 or K7 not SUCCEEDED, an accepted arm without a dataVersion-0 stat, a refused arm without the DEBUG size line, or a reading missing | Invalid — fix and re-run the tier |
> | C1 | an arm with S > L gets a znode or runs; or an arm with S ≤ L is FAILED with the key's message | **Refuted** — does not cap (as traced) |
> | C2 | an arm refused without the key's message in its diagnostics, an RM transition to standby / store failure, or a ZooKeeper `Len error` | Not confirmed — a different limit acted |
> | C3 | K5/K6 outside their required windows after the retry, or K3 and K8 (same P) not refused at 131072 and accepted at 524288 | Not confirmed — the limit was not shown to follow the knob at the boundary |
> | C4 | outcomes as A7 but a refused arm moved ZooKeeper (ΔapproxDataSize ≠ 0, Δznodes ≠ 0, Δlog > 8192 B or \\|Δ`[B`\\| > 65 536 B) or an accepted arm misses its ΔapproxDataSize, Δlog or Δ`[B` band | Not confirmed — the check's outcome and ZooKeeper's memory/disk disagree |
> | C5 | every A7 outcome and band (verdict criteria) holds and S_f(K5) > L | **Confirmed — caps only on some paths (bypass)** |
> | C6 | every A7 outcome and band holds and S_f(K5) ≤ L | Confirmed — caps (bypass not shown at this tier; to section D) |

"""
for anchor, text in A.items():
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, text + anchor)
open(p, 'w').write(t)
print('amended', len(A), 'blocks')
