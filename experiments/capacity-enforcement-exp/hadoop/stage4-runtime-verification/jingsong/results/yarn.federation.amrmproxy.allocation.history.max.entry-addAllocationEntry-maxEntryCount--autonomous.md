# yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous — stage-4 results  <!-- file: results/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous.md -->

> **Case:** [`yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous.md) (Jingsong's queue, order 60; `ContainerAllocationHistory.java:65`, `if (this.relaxableG.size() > this.maxEntryCount)` in `ContainerAllocationHistory.addAllocationEntry`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers, self-checked; no run 2. Unit **Not confirmed** (row U5: one A3 band, b of the max-10000 arm, missed by 0.3 %; every cap reading as U4 — caps); cluster **Confirmed — caps** (row K4)
>
> **Outcome class:** **undetermined** — the unit tier did not settle the effect (Not confirmed) while the cluster tier is Confirmed — caps; stage-3 estimate `positive` ([definition](../../../../stage4-runtime-verification/README.md#outcome-class)). Owner call (§8): read with the per-entry size corrected, the unit tier is U4 — caps and the class **true positive**.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4 and A6–A8 (setup fixes A9–A11 leave them unchanged); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o60/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount--autonomous.md` carries the dated amendments
A1–A8 and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version
frozen before run 1).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-05 outside the repository (not yet committed; repository HEAD `7903bcb3b`, `systems/hadoop/source` `git status` clean). As filed, sha256 `8823e78b7cfe2284623ea5aa7023cc719d0f1bdc70b14ab623ff2dc31e6b5e3f` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-05 14:56:54 MST = 16:56:54 EST, before any reading): sha256 `6b91048058c93ac77f962e2e00bc0f81b0de7a15a41cffcb8c8519e901605af9`** (`run1/case.FROZEN.md`, `run1/case.FROZEN.md.sha256`). After the runbook-defect fixes (§3): A9 (15:00 MST) sha256 `f18518649de583abdaaf59b55bed2240ca7e0dbd3e86d2f59ac894abe39abfd7` (`run1/case.FROZEN-A9.md`), A10 (15:05 MST) `78f67da9f2f9b2bd0c5417085dd86c4b0fc441ff73f225611a0d577325e10ebb` (`run1/case.FROZEN-A10.md`), A11 (15:11 MST) `1571bac9153c5017a7e8bfd9a71c0bb522a546404ef31bfba236c009aa596b03` (`run1/case.FROZEN-A11.md`, the version cluster attempt 3 ran; the unit restart ran under A9, and A10/A11 change only B3). Section D was added after the run, so the case file now differs from the A11 copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `d6053c9ab725f100bea35b0db3fa71eb9dbbedcb6b53b105cca1aae7d60c1631`, identical in every later version (A9–A11 sit above B2f/B3f); of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `01b7ec5f957d131e1ccdd083c5d63ef79a935334fcecec6abaffcb8c8e41ad69`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestContainerAllocationHistoryCap.java` (B2 + A2, A9; md5 `6a2bdfa4`, first attempt `e97fc279`), `unit-run.sh` (`f47b6ece`), `JhatCheck.java` (jhat known-answer check, `e205a3fd`), `cluster-run.sh` (B3 + A5/A6, A10, A11; `7d5ae999`, first attempt `c79bca60`, second `5a72478b`), `ScState.java` (A11 state-store check, `728609d6`), `driver.sh` (`a8899276`), `driver-unit2.sh` and `driver-cluster2.sh` (the restarts), `amend.py` (wrote A1–A8). Instrument checks before run 1 (14:55–14:56 MST, logs `run1/precheck/`): `unit-run.sh --compile-only` BUILD SUCCESS; `cluster-run.sh --jhat-check-only` returned `77,123` for a JVM holding a 123-entry `relaxableG` with `maxEntryCount` 77 (PASS); all shell scripts `bash -n` clean. Known-answer check inside the run: the module's existing `TestAMRMClientRelayer`; the max-0 arm is the unit instrument baseline (U0). |
| **Tiers and values** | Unit: `new ContainerAllocationHistory(conf)` with max = 0 / 100 (default) / 10000 / 10⁶ and N = 1000 / 1000 / 20,000 / 2·10⁶, the below-cap control 10⁶ with N = 5·10⁵, the uncapped control (`Integer.MAX_VALUE`, N = 2·10⁶) and the non-relaxable arm (100, N = 1000); one surefire JVM per arm, `-Xms1g -Xmx1g -XX:+UseSerialGC`. Cluster: one federated sub-cluster SC1 (ZooKeeper state store, RM, one NM with `FederationInterceptor`), NM `-Xms1g -Xmx1g -XX:+UseSerialGC`, knob 100 (default) / 1000 / 100000 plus the AMRMProxy-off control at 100000; workload `sleep -m 2000 -r 1 -mt 1 -rt 900000` per arm. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: NM heap held by `relaxableG`; an entry count with a per-entry size (64–80 B). |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A6) | B2b 0/100/10000/10⁶ is enough; B3b had 100 and 100000 (10 optional). A6 adds 1000 as the third cluster value. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A6) | B2d read used heap after `System.gc()` (noisy, o56 lesson); A2 makes histogram live bytes and class counts the instrument. B3d already used class histograms; A6 makes two-reading histograms and the jhat queue size exact readings. |
| A. Core question | usage driven to the limit and past it | Met | Unit N = 2 × max (≥ 1000); cluster R ≈ 2000 against 100 and 1000. A7 adds the validity floor R_rec ≥ 1500. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | `≈` and "noise" replaced by bands; R_rec defined from RM and NM logs. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | B2g/B3g lacked invalid, control-failed and catch-all rows, an order and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A2, A6) | Unit: `maxSeen` after every call and head/tail latency (oldest-first eviction). Cluster: jhat `relaxableG.size` = knob while R_rec ≫ knob. |
| B. Logic | alternative explanations and their controls | Partly → Met (A2) | Below-cap control was there; A2 adds an uncapped arm (same N as the capped 10⁶ arm), so "flat" cannot come from a workload that cannot grow. Cluster: AMRMProxy-off control and the after-job reading. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` into the shared `~/.m2`, `-DargLine` (ignored by surefire), `rsync ~/hadoop-3.4.2`, `start-dfs.sh` (no SSH to localhost), `mvn package -Pdist` and `HADOOP_HEAPSIZE_MAX` for all daemons replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | One JVM per arm; reading procedure; R counting; jhat query; 40-min stop condition; settle intervals. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc75` (`node3.jason92-326665`): distribution present, JDK 8 `1.8.0_514` with `jcmd`/`jhat`, Maven 3.6.3, `zookeeper-3.8.4.jar` and Curator 5.2.0 in the distribution, 694 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free, `ulimit -n` hard 1,048,576; lock taken 14:48:38 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 2·10⁶ entries (≤ 160 MB) in a 1 GB heap; cluster 2000 one-ms maps at ~15 concurrent 1 GB containers (16 GB NM), about 7 min per arm. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ContainerAllocationHistory.java:36-68` (logger, queue `:41`, knob read `:44-46`, guard `:59-62`, add `:63`, check `:65`, remove `:66`); `AMRMClientRelayer.java:147-151` (conf constructor), `:416-421`, `:442-474` (`updateMetrics`, `knownContainers.add` `:452`, call `:473`), `:509-565` (`addNewAsks`: a key whose ANY count reaches 0 is removed), `:590-604`; `ResourceRequestSet.java:54` (relaxable default), `:79-93`; `ResourceRequestSetKey.java:142-162`; `FederationInterceptor.java:332-336` (home relayer with conf), `:350`, `:695-697`; `BroadcastAMRMProxyPolicy` (sends to every active sub-cluster from the state store, so the NM must share the RM's store: ZooKeeper, not the in-memory store); `FederationPolicyUtils.java:95-140` (XML fallback); `FederationProxyProviderUtil.java:95-131` and `RMProxy.java:130-155, 411-415` (non-HA federation proxy); `YarnConfiguration.java:4113-4115`. No other `SimpleEntry` user in NM code besides `NMLeveldbStateStoreService` (not used here). All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property checked from inside, online Maven | A1 (2026-12-05) | `-am install` would overwrite the shared `~/.m2`; `-DargLine` is ignored (case-notes lesson 1). |
| 2 | One JVM per unit arm; warm-up; histogram live bytes; `maxSeen` after every call; head/tail latency; uncapped control arm | A2 | Shared-JVM deltas carry earlier objects; the disallow branch needs direct evidence; an uncapped arm separates "capped" from "cannot grow". |
| 3 | Bands for every `≈`, ratio ranges, per-entry b | A3, A7 | `≈` and "noise" are not decidable. |
| 4 | Complete B2g/B3g with order, verdict and Effect | A4, A8 | Every outcome needs a row; Effect fixed before readings. |
| 5 | Cluster on the node: distribution copy, `--daemon`, ZooKeeper command, NM-only heap flags | A5 | No SSH to localhost; no `mvn package` needed. |
| 6 | Third cluster value 1000; two-histogram readings; R_rec from RM + NM logs; jhat exact size; setup checks | A6 | Three values incl. the default; exact queue size is the direct disallow evidence. |
| 7 | B4 cleanup lists `stop-yarn.sh`/`stop-dfs.sh` | Left for stage 3 | Same SSH issue as A5; the harness stops each daemon with `--daemon stop`. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc75` = `node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`), `jcmd`, `jhat` |
| Build tool | Maven 3.6.3, online (unit tier, module test from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `7903bcb3b` → `$R/src` |
| Case-file version / harness | as filed `8823e78b…` + A1–A8 (frozen `6b910480…`) + A9 (`f1851864…`) + A10 (`78f67da9…`) + A11 (`1571bac9…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc75:/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1/logs/` |

## 3. Runbook defects

1. **Unit tier, B2c non-relaxable set (A9).** First unit attempt (14:56:58–14:59:08 MST, logs `run1/unit-attempt1/`): the six
   relaxable arms ran, but `testNonRelaxable` stopped before any call with `YarnException: None compatible asks`
   (`run1/unit-attempt1/testNonRelaxable.txt`): `ResourceRequest.newInstance(…, false)` sets `allocationRequestId` −1 and the
   harness had keyed the set with id 0, so `ResourceRequestSet.addAndOverrideRR` rejected the ask. That arm not running is row U0.
   Fix (A9, 15:00 MST; claim, bands and rows unchanged, B2f–B2h hash unchanged): the set is keyed from the ask itself, as
   `AMRMClientRelayer.addNewAsks` does. The unit tier restarted from its beginning (all seven arms, 15:00:08–15:02:52 MST). The
   first attempt's other readings are not used (they matched the restart to the byte in sizes, counts and latencies).
2. **Cluster tier, B3a/B3e job routing (A10).** First cluster attempt (14:59:21–15:04:59 MST, `pc75:…/logs/cluster-attempt1/`,
   `daemons-attempt1/`): the sleep job ran, but its AM talked straight to the RM. With `yarn.federation.enabled=true` the NM's
   `AMRMProxyService.processApplicationStartRequest` builds the pipeline only for applications whose home sub-cluster is in the
   federation state store (`checkIfAppExistsInStateStore`, `AMRMProxyService.java:789-801`), and only the Router writes it. The NM
   log had `ZookeeperFederationStateStore: Application application_1796507978840_0001 does not exist` and no `Callback received` or
   `Initializing Federation Interceptor` line. That is row K0 (job not routed through the AMRMProxy). Fix (A10, 15:05 MST; claim,
   bands and rows unchanged, B3f–B3h hash unchanged): a Router with `FederationClientInterceptor` and a client configuration
   (`yarn.resourcemanager.address` = Router 8050, `yarn.resourcemanager.scheduler.address` = AMRMProxy 8049; 8030 for the
   AMRMProxy-off control), as Federation.md documents. The job is submitted with that configuration.
3. **Cluster tier, start order (A11).** Second cluster attempt (15:05:53–15:10:37 MST, `logs/cluster-attempt2/`,
   `daemons-attempt2/`): the Router refused the submission (`No active SubCluster available to submit the request`). The RM
   registers SC1 as `SC_NEW` and marks it `SC_RUNNING` with its first membership heartbeat 30 s later. The Router, started 2 s
   after registration, had cached the empty active list. Fix (A11, 15:11 MST; hash unchanged): the harness polls the state store
   (`harness/ScState.java`) until SC1 is `SC_RUNNING`, then starts the Router. The third attempt logged `SC_NEW` four times and
   `SC_RUNNING` at 15:12:12 MST, 30.2 s after registration (`run1/cluster/cluster-run.log`). The cluster tier restarted from its
   beginning (fresh ZooKeeper, HDFS and logs) at 15:11:13 MST.

## 4. Run 1

**Scope:** both tiers, all arms. Detached drivers on `pc75`: `harness/driver.sh` (PID 1390495; unit attempt 1, then cluster attempt
1, stopped at 15:04 MST for defect 2), `driver-unit2.sh` (PID 1393905; unit restart, exited 15:02:52 MST), `driver-cluster2.sh`
(cluster attempts 2 and 3; PID 1466277 for attempt 3). The unit restart overlapped the start of cluster attempt 1 (separate JVMs;
every unit reading is per JVM). **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`.

### 4.1 Readings

**Unit tier** — each arm's surefire report `Tests run: 1, Failures: 0, Errors: 0`; `TestAMRMClientRelayer` 4 tests, 0 failures
(`run1/unit/*.txt`). Every JVM: `maxMemory=1037959168`, GC `Copy+MarkSweepCompact`, Java `1.8.0_514` (`CAH-JVM` lines); a history
built from an unset `YarnConfiguration` read 100 in all seven JVMs (`CAH-DEFAULT`). Values from `run1/unit/cah-lines.txt` (the `CAH`
lines of the surefire outputs, `run1/unit/test*-output.txt`).

| Arm | max (read back) | N | size | maxSeen | head / tail latency | Δ `SimpleEntry` / `Node` / `Long` | D (histogram live bytes) | b = D / size | insert time |
|---|---|---|---|---|---|---|---|---|---|
| max 0 | 0 | 1,000 | 0 | 0 | — | 0 / 0 / 0 | 1,880 | — | 0 ms |
| max 100 (default) | 100 | 1,000 | 100 | 100 | 1,900 / 1,999 | 100 / 100 / 200 | 19,072 | (190.7) | 0 ms |
| max 10000 | 10,000 | 20,000 | 10,000 | 10,000 | 11,000 / 20,999 | 10,000 / 10,000 / 20,000 | 963,080 | **96.308** | 6 ms |
| max 10⁶, below cap | 1,000,000 | 500,000 | 500,000 | 500,000 | 1,000 / 500,999 | 500,000 / 500,000 / 1,000,000 | 47,897,480 | 95.795 | 126 ms |
| max 10⁶ | 1,000,000 | 2,000,000 | 1,000,000 | 1,000,000 | 1,001,000 / 2,000,999 | 1,000,000 / 1,000,000 / 2,000,000 | 95,901,696 | 95.902 | 233 ms |
| uncapped | 2,147,483,647 | 2,000,000 | 2,000,000 | 2,000,000 | 1,000 / 2,000,999 | 2,000,000 / 2,000,000 / 4,000,000 | 191,848,032 | 95.924 | 348 ms |
| non-relaxable | 100 | 1,000 | 0 | 0 | — | 0 / 0 / 0 | 14,832 | — | 216 ms |

Ratios: D(10⁶, 2·10⁶) / D(10⁶, 5·10⁵) = **2.002**; D(uncapped) / D(10⁶, 5·10⁵) = **4.005**. Non-relaxable: 1000
`allocation history ignoring … relax locality is false` lines (`run1/unit/unit-run.log`). Sampled sizes rise to the cap and stay
there (`CAH-SAMPLES`, e.g. max 10000: `10000:10000 11000:10000 … 20000:10000`). The bytes of the three history classes are exactly
96 B per entry in every arm (max 10000: `SimpleEntry` 240,000 + `Node` 240,000 + `Long` 480,000 = 960,000 B after − before,
`run1/unit/testMax10000-output.txt` `CAH-READ` lines). The rest of D (max 0: 1,880 B; max 100: 9,472 B; max 10000: 3,080 B;
non-relaxable: 14,832 B) is outside the history classes. A `Long` is 24 B on this JVM (12-B header + 8-B value, padded), not
the 16 B the case file's A2 and A3 used, so an entry is 24 + 24 + 2 × 24 = 96 B.

**Cluster tier** (attempt 3, 15:11:13–16:26:10 MST) — ZooKeeper, NameNode, DataNode, RM (SC1), Router; SC1 `SC_NEW` at
15:11:45–15:12:05, `SC_RUNNING` from 15:12:12 MST and before every submission (`ScState` lines). Each NM: `InitialHeapSize=1073741824
MaxHeapSize=1073741824 UseSerialGC`; `AMRMProxyService listening` in the three federated arms, absent in the control. Each federated
arm's NM log has one `Callback received for initializing request processing pipeline`, one `Initializing Federation Interceptor`,
`Creating policy manager of type: …UniformBroadcastPolicyManager` and one `RegisteringAM`; the control has none. Every job reached
`map() completion: 1.0` (800–824 s) and was killed after h2 (`KILLED`). Values from `run1/cluster/cluster-run.log`,
`run1/cluster/histo-summary.txt`, `run1/cluster/<arm>.h<n>b.histo.txt` (the readings; the discarded first histograms are
`*.h<n>a.histo.txt.gz`) and `run1/cluster/<arm>.oql.txt`.

| Arm | knob | R_acq | I (ignored lines) | R_rec | jhat `maxEntryCount,size` | `SimpleEntry` h1 / h2 / h3 | ΔE(h2) | ΔE(h3) | Δbytes `SimpleEntry`+`Node` (h2) | `ContainerAllocationHistory` / `AMRMClientRelayer` / `FederationInterceptor` at h2 |
|---|---|---|---|---|---|---|---|---|---|---|
| k100 (default) | 100 | 2003 | 1 (no matching key) | 2002 | `100,100` | 0 / 100 / 0 | 100 | 0 | 5,184 | 1 / 1 / 1 |
| k1000 | 1000 | 2001 | 0 | 2001 | `1000,1000` | 0 / 1000 / 0 | 1000 | 0 | 48,456 | 1 / 1 / 1 |
| k100000 | 100000 | 2003 | 1 (no matching key) | 2002 | `100000,2002` | 0 / 2002 / 0 | **2002** | 0 | 96,576 | 1 / 1 / 1 |
| control (AMRMProxy off) | 100000 | 2006 | 0 (no `allocation history` line) | — | (no instance) | 0 / 0 / 0 | 0 | 0 | 312 | 0 / 0 / 0 |

The ignored container in k100 and k100000 is the last map (`container_…_002003`, priority 20, `AllocationRequestId: -1`,
`run1/cluster/k100.nm-excerpt.txt`): it arrived after the AM's ANY count for that key had dropped to 0, and `addNewAsks` had removed
the key. `Long` instances at h2 minus h1: 2,922 / 4,719 / 6,755 against 2,692 for the control. The surplus over the control is 230 /
2,027 / 4,063 ≈ 2 × the queue size, so each entry holds two uncached `Long`s here too. MR containers carry `allocationRequestId`
−1 (≠ 0), so `updateMetrics` computes a real latency (`AMRMClientRelayer.java:457-472`), not the cached −1 the case file assumed.
History bytes per entry: 24 + 24 + 2 × 24 = 96 B (192 KB at knob 100000 with 2002 entries; 9.6 KB at the default). Histogram
`Total` at h2: 45.8 / 47.3 / 47.6 / 44.2 MB (NM state of 2000 finished containers dominates; not a verdict reading).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Seven arms each in its own JVM with the argLine applied (1 GB, Serial GC); `maxRead` = the value set in every arm; the max-0 instrument check |D| = 1,880 B ≤ 200 KB [observed: `run1/unit/cah-lines.txt`, surefire reports].
2. **Readings** — nothing unusual; every count is exact and identical to the first attempt's.
3. **Matched row** — **U5 (Not confirmed)**. Row U4 needs every A3 band. All are met except one: b = D / size ∈ [64, 96] B for each arm with size ≥ 10,000. The max-10000 arm reads b = 96.308 B (963,080 / 10,000), 0.3 % above the upper edge. The other three arms are inside (95.795, 95.902, 95.924). Met: final size = `min(N, max)` and `maxSeen` = `min(N, max)` in all six relaxable arms; head = 1000 + N − size and tail = 999 + N; class deltas exactly size / size / 2·size; D bands (max 100 ≤ 1 MB, max 10000 ≤ 2 MB, 47.90 MB ∈ [30, 50], 95.90 MB ∈ [60, 100], 191.85 MB ∈ [120, 200]); ratios 2.002 ∈ [1.6, 2.4] and 4.005 ∈ [3.2, 4.8]; non-relaxable size 0 with 1000 lines [observed: same files].
4. **Excluded rows** — U0: valid as above. U1: below-cap size 500,000 with D 47.90 MB in band; uncapped size 2,000,000 with ratio 4.005 in band. **U2 (Refuted)**: no capped arm's `maxSeen` or size exceeds max. **U3 (Refuted)**: the ratio is 2.002 < 3.2 and the class deltas are exact. U4: one band missed (above).
5. **Observed vs. inferred** — all observed (queue size after every call, live objects and live bytes after a full GC). Inferred: the 3,080 B above 96 B × 10,000 is not history state. The three history classes account for exactly 960,000 B, and the arms without entries (max 0, non-relaxable) show the same kind of fixed residue (1.9–14.8 KB).
6. **Deviations and gaps** — the A9 restart (§3). The b band's upper edge (96 B) equals the exact per-entry size. A3 derived it from 16-B `Long`s (64–80 B per entry, plus a margin), and that size is wrong on this JVM (24 B). The fixed residue of a few KB therefore lifts b above the edge in the smallest arm that the band covers.
7. **Core question** — the mechanism caps exactly. The queue never holds more than max entries; the oldest entries are removed first; retained heap is 96 B × `min(N, max)`. With no binding cap the same loop retains 4.0 × the below-cap heap, but with cap 10⁶ only 2.0 ×. The frozen table still makes the tier **Not confirmed** because of the b band (owner call, §8).

**Conclusion (unit):** U5 — **Not confirmed** (effect `undetermined`; every cap reading agrees with U4 — caps; only the b band is missed).

**Cluster tier**

1. **Validity** — valid after A10/A11. SC1 `SC_RUNNING`; the job was routed through the AMRMProxy's `FederationInterceptor` in each federated arm (callback, interceptor, policy and registration lines) and not in the control; NM heap flags as A5; all histograms present [observed: `cluster-run.log`, `<arm>.nm-excerpt.txt`, `*.histo.txt`].
2. **Readings** — nothing unusual. One container per arm in two arms was ignored (no matching key), as the case file's trace allows.
3. **Matched row** — **K4**: R_rec 2002 / 2001 / 2002 ≥ 1500; jhat `100,100`, `1000,1000`, `100000,2002` (|S − R_rec| = 0), one instance each; ΔE(h2) 100 ∈ [−200, 300], 1000 ∈ [700, 1300], 2002 ∈ [1702, 2302]; Δbytes 96,576 ≥ 76,877 (0.8 × 48 × 2002); ΔE(h3) = 0 in every arm; control ΔE(h2) = 0 with no history or interceptor lines and maps at 100 % [observed: same files].
4. **Excluded rows** — K0: setup checks all present. K1: R_rec ≥ 2001. K2: control flat (0); the knob-100000 arm moved by exactly R_rec. **K3 (Refuted)**: jhat sizes equal the knob (100, 1000), not R; ΔE 100 and 1000 against R_rec ≈ 2000. K5: no band missed.
5. **Observed vs. inferred** — all observed: the queue size itself (jhat on a live-object dump, instrument checked against a known answer), live `SimpleEntry` counts after a full GC, log counts. Inferred only that each recorded allocation is one entry (R_rec = R_acq − I): the uncapped arm's jhat size equals R_rec exactly.
6. **Deviations and gaps** — the A10 and A11 restarts (§3). The workload took 800–824 s of maps per arm instead of the case file's ~7 min (container start-up); no effect on the readings.
7. **Core question** — the cap bounds the queue on the real federated path. At the default 100 and at 1000 the NM keeps exactly the knob's number of entries while about 2000 are recorded; with 100000 it keeps all 2002; with the AMRMProxy off there is none; all are released when the attempt ends. The heap at stake is small: 96 B per entry, 9.6 KB per application attempt at the default.

**Conclusion (cluster):** K4 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Unit: re-read the seven surefire summaries (`Tests run: 1 … Errors: 0` ×7, `TestAMRMClientRelayer` 4 tests) and the `CAH-JVM` / `CAH-BEGIN` lines (1,037,959,168 B, Copy+MarkSweepCompact, `maxRead` = set). Cluster: re-read the `ScState` lines (`SC_NEW` ×4 then `SC_RUNNING`), the NM `flags:` and `AMRMProxy lines` entries per arm, the six interceptor/policy lines in the three federated `nm-excerpt.txt` files and 0 in `control.nm-excerpt.txt`. |
| 2. Readings | yes | Re-read `cah-lines.txt` (all seven `CAH,` lines) and the `CAH-READ` lines of `testMax10000-output.txt` (class bytes 240,000 / 240,000 / 480,000; `Total` 3,074,288 → 4,037,368). Cluster: re-read `k100.h1b`, `k100.h2b`, `k100.h3b`, `k1000.h2b`, `k100000.h2b`, `k100000.h3b`, `control.h2b` histograms (`SimpleEntry` absent / 100 / absent / 1000 / 2002 / absent / absent; one `ContainerAllocationHistory` in each federated h2) and the three `oql.txt` files (`100,100`, `1000,1000`, `100000,2002`). |
| 3. Matched row | yes | U5: recomputed b(max 10000) = 963,080 / 10,000 = 96.308 > 96, the only band outside its range; ratios 2.0022 and 4.0054 recomputed. K4: every A7 band re-applied from the numbers above. |
| 4. Excluded rows | yes | No size above a cap anywhere (unit `maxSeen`, cluster jhat); refuting rows need that or a 4× ratio; none occurs. |
| 5. Observed vs. inferred | yes | The unit residue (3,080 B) is outside the three history classes, whose bytes are exactly 96 × size. The cluster's R_rec equals the uncapped queue size. |
| 6. Deviations and gaps | yes | A9–A11 changed setup and harness only, before the restarts; both frozen-table hashes are unchanged (`d6053c9a…`, `01b7ec5f…`). The unit restart overlapped cluster attempt 1 only (separate JVMs). |
| 7. Core question | yes | Both tiers show the queue capped exactly at the knob, oldest-first eviction (unit) and release with the attempt (cluster); the unit verdict is Not confirmed only by the b band (§8 owner call). |

### 5.2 Run 2?

**No** (2026-12-05). The readings are exact counts (queue sizes, instance counts) that a second run would reproduce. The unit
tier's Not confirmed rests on one arithmetic band edge, not on an uncertain reading. A repeat would give the same b (the first unit
attempt read the same 963,080 B). The cluster result confirms the case's own prediction; it neither refutes the case nor shows a new
bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined**. The unit tier is Not confirmed (it could not settle the effect
under the frozen bands) and the cluster tier is Confirmed — caps. A weak class does not apply: that rule covers an unsettled
*cluster* tier with a settled unit tier, not the reverse.

**Claim tested (B1):** the number of `(timestamp, latency)` entries a relayer's `ContainerAllocationHistory` keeps on the NM heap is
`min(R, max)`; the heap it retains is about `min(R, max)` × per-entry bytes and does not grow with R once R > max. "Confirmed" means
this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Not confirmed** (U5) | undetermined | run 1 (after the A9 restart) + self-check | 2026-12-05 |
| Cluster | **Confirmed** (K4) | caps | run 1 (after the A10/A11 restarts) + self-check | 2026-12-05 |

**Outcome-class reason:** estimate `positive`; the cluster shows the queue = knob (100, 1000) or R (2002 at 100000), released after
the job, flat with the AMRMProxy off. The unit tier misses one frozen band (b ≤ 96 B in the max-10000 arm: 96.308 B), so the tiers
do not both settle → undetermined.

**Owner call (Jingsong):** A3's b band [64, 96] B came from the case file's per-entry estimate of 64–80 B. That estimate takes a
`Long` as 16 B; on this 64-bit JVM with compressed oops a `Long` is 24 B, so an entry is exactly 96 B (`Node` 24 + `SimpleEntry` 24 +
2 × `Long` 24). The upper edge therefore equals the exact value. In every arm the three history classes hold exactly
96 B × size. The max-10000 arm's extra 3,080 B are a fixed residue outside those classes (the arms with no entries show 1.9–14.8 KB of
the same). All other unit bands hold: exact sizes, `maxSeen` never above max, oldest-first eviction, the 2.00× / 4.01× ratios, the
positive controls, and the non-relaxable guard. **If the band is read as "b within 96 B ± the fixed residue", the unit tier is U4 —
Confirmed — caps, and the class is true positive** (estimate `positive`, effect `caps` at both tiers). Filed strictly as frozen:
undetermined.

**Per-entry size (a miss of the filed estimate):** 96 B per entry at both tiers, not 64–80 B. In the cluster, MR containers carry
`allocationRequestId` −1, so `updateMetrics` computes a real latency (an uncached `Long`), not the cached −1. Heap at stake: 9.6 KB
per application attempt at the default 100, 96 MB at 10⁶.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- **The AMRMProxy skips every application not submitted through the Router when federation is on.** With
  `yarn.federation.enabled=true` on the NM, `AMRMProxyService.processApplicationStartRequest` (`:405-412`, `checkIfAppExistsInStateStore`
  `:789-801`) builds the pipeline only for applications whose home sub-cluster is in the state store. A job submitted straight to the
  RM silently bypasses the AMRMProxy, and the NM logs a ZooKeeper-store `ERROR … Application … does not exist`. Federation.md's NM
  section does not say that clients must go through the Router for the AMRMProxy to apply.
- **The Router caches an empty active sub-cluster list at start-up.** A Router started within the RM's first 30 s (SC1 still
  `SC_NEW`) refused submissions with `No active SubCluster available` for up to `yarn.federation.cache-ttl.secs` (300 s).
- The allocation history is write-only in 3.4.2 (`getAllocationHistory()` has no caller), so the key bounds a structure nothing
  reads.
- The last container of a key is ignored once the AM's ANY count reaches 0 (`addNewAsks` removes the key before the response is
  processed), so the history misses the tail allocation of each request set (one of ~2000 per arm here).
- `yarn-default.xml` lists this key twice (case file A1).

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

Node lock `pc75:/mydata/s4/NODE-LOCK` taken 14:48:38 MST, released 16:27:07 MST. Drivers: `driver.sh` (PID 1390495) stopped by
this worker at 15:04 MST (defect 2); `driver-unit2.sh` (1393905) exited 15:02:52; `driver-cluster2.sh` (1466277, attempt 3) exited
16:26:10 MST; `DRIVER-jingsong-h60.pid` and `DRIVER-jingsong-h60-unit2.pid` removed. Daemons were stopped by `cluster-run.sh` after
each attempt: `leftover-after-stop.txt` was empty, and the NodeManager needed the daemon script's `kill -9` after 5 s. Checked
afterwards: no Java process of any user on `pc75`, and none of ports 2181/9000/9870/8088/8030–8033/8040/8042/8049/8050/8052/8089/7401
listening. Deleted on the node: the distribution copy, source copy, ZooKeeper/NameNode/DataNode data, NM local and log dirs, tmp and
heap dumps (each deleted after its query). Kept: `logs/` gzipped, `harness/`, `conf/`, `conf-client/`; 5.6 MB in
`/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1/`. Left untouched:
`/tmp/hadoop-yarn-jason92/node-attribute/` (12 KB, created 2026-11-25 by an earlier run and rewritten by this RM's default
node-attribute store) and earlier run folders on `pc75`.
