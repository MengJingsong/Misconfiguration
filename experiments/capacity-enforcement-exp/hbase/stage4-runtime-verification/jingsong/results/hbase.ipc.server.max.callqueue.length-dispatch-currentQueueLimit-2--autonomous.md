# hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 21:45:45 EST (A1–A8); unit tier run 19:45–19:47 MST; cluster attempt 1 stopped by runbook defect D1 (PE client heap); A9 and freeze 2 at 21:50:35 EST; cluster tier rerun 19:50–20:22 MST; self-checked; no run 2
>
> **Outcome class:** **true positive** — stage-3 estimate positive. Both tiers are Confirmed — caps. In the unit tier, accepted = min(N, L) for every L, and an online value of 400 above the hard limit is refused (32/32 bands). In the cluster tier, the general queue plateaued at exactly L for L ∈ {10, 40, 50, 200}, also after online changes to 20 and 240, and 400 was ignored. The pinned memory was 2 MiB per held request (79/79 bands).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands and verdict mappings of
> amendments A4 (unit) and A8 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its
> section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/` (`unit/`, `cluster/<phase>/` for
  D L10 L50 L200 PC ON, `cluster/cluster-run-*.log`, `cluster/analyze-cluster.txt`, `prefreeze/` (unit and cluster
  instrument checks), `FREEZE.txt`, `case-amended.FROZEN.md`, `known-answer-results.txt`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc99` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2-run1/`
  (`unit/{instcheck,run}/`, `cluster/out/<phase>/` with the HBase daemon logs, PE output, gzipped full histograms and NMT
  summaries, `cluster/cluster-run-*.log`, `run1-chain.out`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38` (HEAD was `d10b0fe5c` at the freeze; the case file did not change between them); sha256 as filed `2249135e7ea2d0f558c5329db000d456bae0e27cd72c36715be3bba4776d0fc3` (`case-as-filed.md`). **Frozen** after the audit's amendments A1–A8: sha256 **`5f83848614eb179399ed8fa303fd8ae22455faa7289854c86b92a2e39bddf4ae`**, 2026-12-08 21:45:45 EST (epoch 1796784345), before any reading (`run1/case-amended.FROZEN.md`; hashes in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh`, the unit test-compile (`unit-run.sh precheck`), `cluster-run.sh precheck` (distribution copy, coprocessor jar, `UpdateConf` tool), the unit instrument check (`-Do54.mode=instcheck`: L0 = 3, a resize to 400, 2 race repeats — values outside the design; `run1/prefreeze/unit-instcheck/`) and the cluster instrument check (`IC`: L = 7 → 3 → 400 online, 30 PE threads, 130 s — values outside the design; `run1/prefreeze/IC/`), and `known_answer.py`. Section D was added after the verdict, so the final `case-amended.md` hash differs (sections A–C identical to the frozen copy). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/): `TestO54CallQueueLength.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`, one ordered `@Test`; the filed `FatCall`), `unit-run.sh`, `cluster-run.sh` (precheck / instcheck / phase &lt;name&gt; / all), `chain.sh`, `cp/SlowPutObserver.java` (the filed coprocessor), `cp/UpdateConf.java` (A6: `updateConfiguration` with header priority `ADMIN_QOS`), `jmxread.py` (1-s JMX sampler), `analyze_unit.py`, `analyze_cluster.py` (the frozen bands), `known_answer.py` + `known-answer/`, `amend.py` (writes A1–A8 into the filed text), `fetch.sh` (written after the freeze; copies excerpts). Uncommitted at run time (sha256 in `run1/FREEZE.txt`; md5 equal on pc63 and pc99 before the freeze); the coordinator files it. |
| **Tiers and values** | Unit (B2): `BalancedQueueRpcExecutor("default.BQ", 10, L0, null, conf, null)` not started, one fifo queue; S1 default derivation (30 handlers, −1); S2 L0 ∈ {5, 100, 300} × 400 `FatCall(1 MiB)`; S3 online on one executor (L0 = 100): 20 → 400 (above hard) → 240 → key removed → 0; S4 race L0 = 50, 8 threads × 100, 20 repeats; discarded warm-up arm W. Cluster (B3): pseudo-distributed HBase 2.6.7 on pc99, one RegionServer (4 handlers → one general fifo queue, the filed `SlowPutObserver` 500 ms per put, `-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g`, NMT, CMS as shipped, Netty allocator `unpooled` per A7), the filed PE workload (300 threads, one connection, 1 MiB values, autoFlush) 180 s per restart phase: key unset (derived 40), L = 10, 50, 200; positive control PC (L = 200, byte cap 64 MiB); online phase ON (start 200, then 20, 400, 240 at t0 + 90/180/270 s, 480 s). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 (A1–A8, frozen 21:45:45 EST) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | Estimate, A2, B1: a count of queued `CallRunner`s, each pinning its request frame (a count with a derivable byte size) — RegionServer memory held by waiting requests. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit L0 {5, 100, 300} + derived default + online 20/400/240/unset/0; cluster unset (derived 40, the default for 4 handlers), 10, 50, 200 + online 20/400/240. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB-granular, orders 16/26) → **A3**: live `jcmd GC.class_histogram` `Total`. Cluster filed `nettyDirectMemoryUsage` (pooled DEFAULT; counts whole 4 MiB chunks, keeps freed chunks) and `queueSize` (the server's own counter) → **A7**: allocator `unpooled`, NMT `Internal` committed per held frame; `queueSize` kept as the counter. |
| A. Core question | usage driven to the limit and past it | Met | Unit N = 400 > every L0 (filed). Cluster 300 synchronous writers ≫ L + 4 for every L ≤ 250; a completing writer re-sends at once, so the queue refills each time a handler frees a slot. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (drain, L0 = 300 hard-limit contrast, byte-cap positive control, busy handlers, derived default). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact (B2f, B3f). Memory "± 16 MiB" (unit) had no counted per-call size; cluster "≈ (L+4)–2(L+4) MiB" sits exactly on r = 2.0, which source predicts (power-of-two cumulation) → **A1, A3, A4, A8**: bands from a counted retained-copy list with stated allowances. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for over-limit, eviction, guard, raise, flat heap, not saturated, direct vs heap, byte cap; no verdict mapping → **A4, A8** add it. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Plateau = L across L; disallow: `dispatch` false → `exceptions.callQueueTooBig` (`ServerRpcConnection.java:656-666`), hard-limit refusal WARN (`RpcExecutor.java:463-469`). |
| B. Logic | alternative explanations and their controls | Met | Byte cap high (1 GiB) + byte-cap positive control; busy handlers (`numActiveGeneralHandler`); drain controls; warm-up arm (A3) and warm-up PE (A5) added. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), `start-hbase.sh` (ssh to localhost fails), `hbase classpath` (shaded; the coprocessor does not compile), `truncate` + one region with 1.4 GB per phase (splits at 256 MiB), shell `update_config` (NORMAL_QOS → the full general queue) → **A2, A5, A6**. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | JMX every 5 s (values refresh per ~10 s snapshot), NMT time only "t = 120 s", online times relative to an unnamed t0 → **A6, A7, A8**. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3 online, the node's built 2.6.7 distribution (includes `hbase-mapreduce-2.6.7-tests.jar` for `hbase pe`) and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 8 puts/s × 1 MiB: ≤ 1.4 GB per 180-s phase, 3.8 GB for ON, fresh data dir per phase; RS peak direct (240 + 6) × 2 MiB ≈ 0.5 GiB < 2 GiB; PE client 3 GiB; ≈ 45 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RpcExecutor.java:59-61, 111-114, 133-207, 209-211, 450-471`; `BalancedQueueRpcExecutor.java:39-63`; `FastPathBalancedQueueRpcExecutor.java:65-74`; `SimpleRpcScheduler.java:70-104, 149-162, 215-236`; `CallRunner.java:62-70`; `ServerRpcConnection.java:578-590, 652-666`; `NettyRpcServer.java:289-318`; `NettyRpcFrameDecoder.java:95-104`; `AnnotationReadingPriorityFunction.java:152-187`; `RSRpcServices.java:3911-3916`; `HRegionServer.java:3949`; `ByteBuffAllocator.java:182-185`; `ConnectionConfiguration.java:178-190`; `pom.xml:725-743, 785`. All as cited. |

**Retained copies and noise counted before the freeze (A1, A3, A7, A8).** Unit: per queued call `byte[1048576]` (1,048,592 B)
+ `FatCall` (40 B) + `LinkedBlockingQueue$Node` (24 B) = 1,048,656 B; nothing else (null server, no Mockito); allowance ± 16 MiB
(filed). Cluster: per held request (queued + 4 running) one 2 MiB cumulation buffer (the frame is a `readRetainedSlice` of a
power-of-two-grown cumulation; 1 MiB + ~0.2 KiB → 2,097,152 B), parsed with aliasing (no copy); allowance −3 frames − 4 MiB
/ +2 frames + 24 MiB (RS `ByteBuffAllocator` pool ≤ 15.7 MiB direct, one 4 MiB pooled chunk of the RS's own RPC client, 4 MiB
other native). Recorded only: W, `[B`/`FatCall` columns, `TestSimpleRpcScheduler`, idle baseline, `nettyDirectMemoryUsage`,
histogram `Total` and `NettyServerCall`/`CallRunner` counts, VmRSS, NMT total, memstore, PE output.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Read "request size" in B1 as the bytes one queued request pins (2 MiB per 1 MiB put, counted from source) | Applied 2026-12-08, uncommitted (frozen) | B1's literal "× request size" vs the filed B3f's own 2× column; no claim change |
| R2 (A2) | Unit runbook: `copy-source.sh` copy, no `mvn install`, no `-DargLine`, online `mvn -pl hbase-server test`, surefire counts, `TestSimpleRpcScheduler` reference | Applied 2026-12-08 | Shared `~/.m2`; argLine |
| R3 (A3) | Unit instruments: histogram `Total`, warm-up arm W, banded drain readings, one S3 baseline, race payload 0, WARN read from the log; counted per-call bytes | Applied 2026-12-08 | TLAB-granular reading; first-baseline noise (order 7) |
| R4 (A4) | Unit bands and verdict mapping | Applied 2026-12-08 | No mapping filed |
| R5 (A5) | Cluster runbook: distribution copy, `hbase-daemon.sh`, two conf dirs, `--internal-classpath`, fresh data per phase, `DisabledRegionSplitPolicy`, warm-up PE | Applied 2026-12-08 | ssh to localhost fails; shaded classpath; split at 256 MiB |
| R6 (A6) | Online change via `updateConfiguration` with header priority `ADMIN_QOS`; exact schedule | Applied 2026-12-08 | Shell `update_config` is NORMAL_QOS and would be refused by the full general queue it changes |
| R7 (A7) | Cluster instruments: allocator `unpooled` + NMT Internal, 1-s JMX, fixed NMT offsets | Applied 2026-12-08 | Pooled chunks blur per-frame bytes; JMX snapshot cache |
| R8 (A8) | Cluster bands, PC bands, validity, verdict mapping | Applied 2026-12-08 | Filed ranges had no allowance; no mapping |
| R9 | B2a/B3a build commands, `start-hbase.sh`, `truncate`, shell `update_config`, `MemoryMXBean` heap, 5-s sampling | Left for stage 3 (recorded in A1–A8 and section D) | Wording of the stage-3 design; the run uses A1–A8 |

### Analysis scripts at freeze

Each script was tested before the freeze on hand-made known-answer inputs, one per verdict branch (`harness/known-answer/`,
built by `known_answer.py`; `run1/known-answer-results.txt`, KNOWN-ANSWER ALL OK), and end to end on the real pre-freeze
instrument checks (unit `run1/prefreeze/unit-instcheck/`, cluster `run1/prefreeze/IC/`), whose outputs were checked by hand
against the raw lines (e.g. IC: `queueSize` 11,536,107 = 11 × 1,048,737 B at L = 7; ΔI 23,192 KB vs 11 × 2,048 KB; 11 live
`NettyServerCall`). One harness fix before the freeze: the IC run showed that the coprocessor-loaded line is written when the
table's region opens (after the warm-up), not at RS start; its grep moved from `validity` to `finish` in `cluster-run.sh`
(for the IC analysis it was re-grepped from the IC RS log). No script changed after the freeze.

| File | sha256 | Known-answer inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze_unit.py` | `18c623ce2a645a8f84b712c9169d402f37216ae9bf3a31d84a4f52535b0854c4` | `unit-pass` / `unit-marker` (`O54-S2X … accepted=999`, an echoed `O54-S2 L0=100 accepted=999` inside a HISTO label) / `unit-refute` (S2 L0 = 100 accepted 101) / `unit-partial` (S3b queueLen 99) / `unit-harness` (S2 L0 = 300 heap flat) / `unit-invalid` (no `O54-END`); real IC output (mode instcheck) | Confirmed / Confirmed / Refuted / Partial / Not confirmed / Not confirmed; IC Confirmed (9/9) | same, all OK |
| `analyze_cluster.py` | `cd4d10436dc84bef6098db20bcc86a9f9ddad995fc6fb31546ffd68044376063` | `cluster-pass` / `cluster-marker` (`JMX epoch=abc`, `MARK broken`) / `cluster-na` (an all-`NA` sample in the L50 window) / `cluster-refute` (L50 max 53) / `cluster-partial` (L10 ΔI below band) / `cluster-invalid` (L200 Instantiated line wrong) / `cluster-unsat` (D plateau 20, callQueueTooBig flat); real IC output (mode instcheck) | Confirmed / Confirmed / Confirmed / Refuted / Partial / Not confirmed / Not confirmed; IC Confirmed (18/18) | same, all OK |
| `known_answer.py` | `b3fac80c9db276b884c4fa8d7dd6fd9a7b0fc7d8b0599573be8572df1bf7a15e` | builds the inputs above | — | KNOWN-ANSWER ALL OK |
| `jmxread.py` (sampler; not a verdict parser) | `f3bbff38b776dd1423fa4c4d3df7b7ebd692322bc9c034ee850be48391cc886d` | IC `samples.txt` (1-s lines, NA on a failed read) | — | — |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (unit 19:45:50–19:47:15 MST; cluster attempt 1 19:47–19:49 MST, stopped by D1; cluster 19:50:44–20:22:12 MST, node clock) | not done |
| Node (CloudLab name and type) | `pc99` (hostname `node4`), 32 CPUs Intel Xeon E5-2667 v2 @ 3.30 GHz, 125 GiB RAM | — |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, 5.15.0-203-generic | — |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`, set by the harness; the node default is JDK 11) | — |
| Maven (`mvn -v`; Ant n/a for HBase) | Apache Maven 3.6.3 | — |
| Local source copy | `copy-source.sh` copy of `systems/hbase/source/` (`rel/2.6.7`) into the run folder (`run1/copy-source.log`) | — |
| Case-file commit / harness commit | Repository HEAD `30de2bb38` at the start, `d10b0fe5c` at the freeze (case file unchanged between them); case file as filed sha256 `2249135e7ea2d0f558c5329db000d456bae0e27cd72c36715be3bba4776d0fc3`; frozen `case-amended.md` sha256 `5f83848614eb179399ed8fa303fd8ae22455faa7289854c86b92a2e39bddf4ae` (freeze 1, A1–A8, 21:45:45 EST) and `427daee0fc64240d3e95da97d488b308f84de3867b34834933e5b8f224c4d61e` (freeze 2, A1–A9, 21:50:35 EST); harness uncommitted (filed by the coordinator), sha256s in [`run1/FREEZE.txt`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/FREEZE.txt) | — |
| Storage for node data | local disk `/mydata` on `pc99` | — |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2-run1/` (trimmed to 19 MB: `unit/`, `cluster/<phase>/`, `cluster/attempt1-D1/`, chain and precheck logs; source, distribution copy and data deleted) | — |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1 | B3c (PE client, `HBASE_HEAPSIZE=3g`) | PE with 300 threads died at thread start with `java.lang.OutOfMemoryError: Java heap space` (rc 137) before sending any put; phase D's queue stayed 0 ([`run1/cluster/attempt1-D1/attempt1-D-excerpt.txt`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/cluster/attempt1-D1/attempt1-D-excerpt.txt)). Each PE thread allocates about ten `UniformReservoir(512000)` histograms, about 40 MiB, so 300 threads need about 12 GiB | A9: PE client `HBASE_HEAPSIZE=16g`; claim, predictions, bands and mapping unchanged; cluster tier restarted from phase D under freeze 2; only `cluster-run.sh` changed (that one line) | 2026-12-08 21:50 EST, worker (listed in owner calls) | uncommitted; A9 in `case-amended.md` (freeze 2) |

The unit tier was not affected: it ran complete under freeze 1 before the defect.

## 4. Run 1

**Scope:** unit tier B2 (arms W, S1, S2 L0 ∈ {5, 100, 300} × 400 calls, S3 a–g, S4 20-repeat race) and cluster tier B3
(phases D = key unset → 40, L10, L50, L200, PC = L 200 with byte cap 64 MiB, ON = online 200 → 20 → 400 → 240), both as
amended A1–A9. **Command log:** [`run1/unit/unit-run-run.log`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/unit/unit-run-run.log),
[`run1/cluster/cluster-run-all.log`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/cluster/cluster-run-all.log),
[`run1/cluster/run1-chain2-excerpt.txt`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/cluster/run1-chain2-excerpt.txt).

### 4.1 Readings

**Unit tier** (all from [`run1/unit/analyze-unit.txt`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/unit/analyze-unit.txt), raw lines in `run1/unit/lines-TestO54CallQueueLength.txt`; 32/32 checks)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire `TestO54CallQueueLength` | 1 run, 0 failures/errors/skipped | `run1/unit/org.apache.hadoop.hbase.ipc.TestO54CallQueueLength.txt` |
| S1 defaults | numCallQueues 3, currentQueueLimit 100, queueHardLimit 250 (pred 3/100/250) | `analyze-unit.txt` |
| S2 L0 = 5 / 100 / 300, 400 offers | accepted = queueLen = 5 / 100 / 300; first refusal at call 6 / 101 / 301; hard limit 250 / 250 / 300 | `analyze-unit.txt` |
| S2 heap Δ`Total` | 5,243,480 / 104,865,824 / 314,596,864 B vs predicted 5,243,280 / 104,865,600 / 314,596,800 (difference ≤ 224 B) | `analyze-unit.txt` |
| S2 drain | queueLen 0; Δ 360 / 472 / 7,200 B | `analyze-unit.txt` |
| S3 resizes | 20 → limit 20; 400 → stays 20 (one WARN line); 240 → 240; key unset → stays 240; 0 → 0 | `analyze-unit.txt`, `run1/unit/warn-lines.txt` |
| S3 a–g accepted/queueLen | a 100/100; b 0/100 (no eviction); c 20/20; d 0/20; e 220/240; f limit 240; g 0/0 | `analyze-unit.txt` |
| S3 heap Δ | a 104,865,776; b 104,866,296; c 20,974,536; d 20,974,640; e 251,679,072; g 1,904 B (each within 1.7 KB of queueLen × 1,048,656 B) | `analyze-unit.txt` |
| S4 race (20 repeats, L 50) | queueLen 50–57 (one 57, one 54, four 51, rest 50); band [50, 57] | `analyze-unit.txt` |
| Reference `TestSimpleRpcScheduler` (recorded only) | 16 tests, 0 failures, 0 errors | `run1/unit/org.apache.hadoop.hbase.ipc.TestSimpleRpcScheduler.txt` |
| W warm-up (recorded only) | +116 KB | `run1/unit/lines-TestO54CallQueueLength.txt` |

**Cluster tier** (all from [`run1/cluster/analyze-cluster.txt`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/cluster/analyze-cluster.txt), raw samples in `run1/cluster/<phase>/samples.txt`, NMT in `<phase>/mem.txt`, histogram counts in [`run1/cluster/recorded-only.txt`](hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous/run1/cluster/recorded-only.txt); 79/79 checks; f = 1,048,737 B)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| unset (derived 40) | D | plateau median / max; queueSize; ΔInternal; callQueueTooBig | 40 / 40; 46,144,428 B = 44 f; 97,632 KB; 0 → 5,139 | `analyze-cluster.txt`, `D/samples.txt`, `D/mem.txt` |
| 10 | L10 | same | 10 / 10; 14,682,318 B = 14 f; 35,644 KB; 0 → 5,627 | `analyze-cluster.txt`, `L10/` |
| 50 | L50 | same | 50 / 50; 56,631,798 B = 54 f; 116,154 KB; 0 → 4,782 | `analyze-cluster.txt`, `L50/` |
| 200 | L200 | same | 200 / 200; 213,942,348 B = 204 f; 423,215 KB; 0 → 1,966 | `analyze-cluster.txt`, `L200/` |
| 200 + byte cap 64 MiB | PC (control: byte cap binds) | same | 59 / 59; 66,070,431 B = 63 f; 136,059 KB; 0 → 4,713 | `analyze-cluster.txt`, `PC/` |
| 200 (online, start) | ON S200 [60, 90) | same | 200 / 200; 213,942,348 B; 422,223 KB | `analyze-cluster.txt`, `ON/` |
| online → 20 | ON S20 [150, 180) | same | 20 / 20; 25,169,688 B = 24 f; 54,774 KB | `analyze-cluster.txt`, `ON/update-20.out` |
| online → 400 (above hard limit 250) | ON S400 [195, 270) | same; WARN | stays 20 / 20; 25,169,688 B; 54,777 KB; 1 WARN line | `analyze-cluster.txt`, `ON/warn-lines.txt`, `ON/update-400.out` |
| online → 240 | ON S240 [370, 470) | same | 240 / 240; 255,892,072 B = 244 f; 505,418 KB; callQueueTooBig 0 → 7,335 over ON | `analyze-cluster.txt`, `ON/update-240.out` |
| all phases (recorded only) | — | live `NettyServerCall` (histogram) | 44 / 14 / 54 / 204 / 63; ON 204 / 24 / 244 = held = queued + 4 running in every phase | `recorded-only.txt` |
| all phases (recorded only) | — | ΔInternal vs held | fit ΔI = 6,765.6 KB + 2,041.1 KB × held, R² = 0.99998 (one 2 MiB cumulation buffer per held 1 MiB put) | `recorded-only.txt` |
| ON (recorded only) | — | timing | after the update to 20 (done t0+92.3 s) the queue drained 200 → 180 → 104 → 24 → 20 by t0+124 (no eviction; max 200 in [90, 150)); after 240 (done t0+272.2 s) 20 → 40 → 213 → 240 by t0+294 | `recorded-only.txt` |
| all phases (recorded only) | — | `nettyDirectMemoryUsage` | 8,388,608 B constant (pooled-allocator metric; blind to the unpooled allocator) | `recorded-only.txt` |

### 4.2 Conclusion and logic

1. **Validity.**
   - Unit: surefire counts 1/0/0/0, `O54-END` present, every expected line present, every 1 MiB row retained its payload. [observed: `run1/unit/analyze-unit.txt`]
   - Cluster: in each of the six phases the RegionServer logged `Instantiated default.FPBQ.Fifo … numCallQueues=1, maxQueueLength=<40/10/50/200/200/200>, handlerCount=4`. Each phase also had the unpooled allocator line, `o54.SlowPutObserver loaded`, a median of 4 active general handlers in every window, PE alive past the last window, and every UpdateConf `OK`. [observed: `run1/cluster/analyze-cluster.txt`, `run1/cluster/<phase>/rs-instantiated.txt`, `rs-allocator.txt`, `rs-cp-loaded.txt`, `ON/update-*.out`]
   - The limit was reached in every window: plateau = L, and callQueueTooBig grew in every phase. [observed: same]
   - Hold-fixed settings were the same in every phase: one RS, 4 handlers, fifo, 1 MiB values, 300 PE threads, fresh data per phase. [observed: `<phase>/conf-rs-hbase-site.xml`, `rs-conf-keys.txt`, `pe-main-excerpt.txt`]
   - The run is valid.
2. **Readings.**
   - No gaps; no all-NA sample in any window.
   - The S4 race reached 57 once, the top of the B1 overshoot band (L + dispatching threads − 1). [observed: `analyze-unit.txt`]
   - `nettyDirectMemoryUsage` did not move. This is the B3g row 4 situation ("queueSize scales with L but nettyDirectMemoryUsage does not"). A7 anticipated it: the metric reads only the pooled `PooledByteBufAllocator.DEFAULT`, and the run used the unpooled allocator. NMT Internal, the A7 instrument, moved exactly. [observed: `recorded-only.txt`; inferred: A7 source reading]
   - Nothing contradicts anything else.
3. **Matched row.**
   - Unit, B2g row 1: "accepted = min(N, L) and heap Δ ≈ L MiB for each L — mechanism works as traced; supports claim". Matched by the S2 counts and heap deltas (within 224 B of queueLen × 1,048,656 B), and by S3 c/e for the online values. The A4 mapping reads "Confirmed — caps if every band holds", and all 32 bands hold. [observed: `analyze-unit.txt`]
   - Cluster, B3g row 1: "plateau = L and queueSize ≈ (L + 4)·s for each L; online changes followed — claim confirmed". Matched by plateau = L and queueSize = (L + 4)·f exactly in D/L10/L50/L200/S200/S20/S240, and by S400 staying 20. B3g row 6, the control, also holds: PC capped at 59 queued (63 held, 66 MB queueSize) under L = 200, where the byte cap binds as known. All 79 bands hold. [observed: `analyze-cluster.txt`]
4. **Excluded rows.**
   - Unit:
     - "accepted > L / heap Δ ≫": max accepted = L and Δ ≤ queueLen × 1,048,656 B + 1.7 KB.
     - "3b queueLen drops below 100": b stayed 100.
     - "3d limit becomes 400 or accepted > 0": the limit stayed 20 and 0 were accepted.
     - "3e accepted ≠ 220": 220 were accepted.
     - "step 4 queueLen > 57": max 57.
     - "heap Δ flat": every Δ ≈ queueLen MiB.
     - [observed: `analyze-unit.txt`]
   - Cluster:
     - Row 2, "plateau > L or queueSize ≫": max = L in every window, and C4 is inside its band.
     - Row 3, "did not saturate": callQueueTooBig grew by 1,966–7,335 per phase, and the handlers were busy.
     - Row 5, "online → 400 raises plateau above 250": S400 stayed 20 with one WARN.
     - Row 7, "RSS grows without bound": ΔInternal returned to the same per-held line in every phase (fit R² 0.99998), and B0 was taken per phase.
     - Row 4 is discussed in part 2; it does not refute the claim.
     - [observed: `analyze-cluster.txt`, `recorded-only.txt`]
5. **Observed vs. inferred.** The conclusion depends on two inferred statements:
   - (i) Each held 1 MiB request pins one 2 MiB cumulation buffer (A1, A7: from the source; observed as 2,041 KB per held request in the fit and as live NettyServerCall = held).
   - (ii) `nettyDirectMemoryUsage` is blind to unpooled buffers (source; consistent with its constant 8 MiB).
   
   Neither changes a verdict: the C1–C3 counts are observed directly.
6. **Deviations and gaps.**
   - D1/A9 (PE heap 16g) restarted the cluster tier; it was a client-side change only.
   - The online change used a priority-100 `UpdateConf` client (A6) instead of the shell `update_config`. NORMAL_QOS would queue behind the full general queue it is meant to change.
   - Sampling was every 1 s instead of every 5 s (A7).
   - Only one RegionServer and one PE connection were used, so the cluster tier exercised the one-dispatcher case; the multi-thread overshoot is covered by unit S4 only.
   - The byte cap's 2× undercount (finding) is outside B1's claim.
7. **Core question.**
   - Usage followed the constraint. In the unit tier the queue held exactly min(N, L) calls, and the online lowering, raising and hard-limit refusal all behaved as traced (parts 1, 3).
   - On a live RegionServer the general queue plateaued at exactly L for L ∈ {10, 40, 50, 200} and for online values 20 and 240, and ignored 400 (parts 1, 3).
   - The pinned request memory moved with L at 2 MiB per held request (part 5 i).
   - The constraint caps usage.

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — confirmed (Confirmed — caps, both tiers).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `cluster/<phase>/rs-instantiated.txt` (maxQueueLength 40/10/50/200/200/200, handlerCount 4), `rs-cp-loaded.txt`, `rs-allocator.txt`, `ON/update-{20,400,240}.out` (OK), `unit/org.apache.hadoop.hbase.ipc.TestO54CallQueueLength.txt` (1/0/0/0) |
| 2. Readings | yes | `analyze-unit.txt` S4 list (max 57); `recorded-only.txt` (nettyDirectMemoryUsage 8,388,608 throughout) |
| 3. Matched row | yes | `analyze-unit.txt` SUMMARY 32/32; `analyze-cluster.txt` SUMMARY 79/79; spot-checked L200 `samples.txt` (numCallsInGeneralQueue 200, queueSize 213,942,348) and `mem.txt` (B0 vs P) by hand |
| 4. Excluded rows | yes | Same files; `ON/warn-lines.txt` holds the single hard-limit WARN for 400 |
| 5. Observed vs. inferred | yes | Inferred (i) is matched by the observed live `NettyServerCall` = held in all 8 windows and by the fit; (ii) does not enter any band |
| 6. Deviations and gaps | yes | D1/A9 recorded in `FREEZE.txt` and `attempt1-D1/`; analysis scripts unchanged (sha256 as in §1) |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1 → B2g/B3g row 1 → A4/A8 mapping "all pass → Confirmed — caps" |

### 5.2 Run 2?

**No** (2026-12-08). Every part of §5.1 settles from run 1's observed readings. The result confirms the case (no refutation,
no bypass). The inferred statements do not decide any band.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive estimate; both tiers Confirmed — caps).

**Claim tested:** (B1) "With fifo queues, the number of calls waiting in each general call queue never exceeds
`hbase.ipc.server.max.callqueue.length` (plus at most the number of concurrent dispatching threads − 1), so the RegionServer
memory pinned by queued requests is ≤ `numCallQueues × limit × request size` and moves with the limit, including after an
online lowering or raising (up to the hard limit fixed at startup); an online value above the hard limit has no effect."
(A1: "request size" = the bytes one queued request pins, 2 MiB per 1 MiB put.)

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g row 1; A4 mapping, 32/32 bands) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — caps (B3g rows 1 and 6; A8 mapping, 79/79 bands; run under freeze 2 after D1/A9) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate). The B3h byte-cap control still ran. With L = 200 and
`hbase.ipc.server.max.callqueue.size` = 64 MiB, the queue capped at 59 (63 held, queueSize 66,070,431 B). This shows the
workload drives usage to a known cap. ΔInternal was 136,059 KB (133 MiB), about twice the 64 MiB byte cap, because each
1 MiB frame pins 2 MiB.

**Further findings (beyond the verdict):**

- **The byte cap undercounts real memory by about 2×.** `hbase.ipc.server.max.callqueue.size` counts frame bytes, but each 1 MiB
  request pins a 2 MiB cumulation buffer.
- **`update_config` cannot change the queue limit while the general queue is full.** By source it is NORMAL_QOS, so it lands
  in that same queue. It needed a client-side priority ≥ 10.
- **`nettyDirectMemoryUsage` does not show request memory** under the unpooled or heap allocators.
- **The key is missing from `hbase-default.xml`.**

**Feedback filed:** case file section D filled in `case-amended.md` (2026-12-08; amendments A1–A9). The coordinator
commits it.


## Owner ruling (2026-12-08, Jingsong)

All three accepted: (1) freeze 2 for the cluster tier after runbook defect D1 (the filed 3 GB PE client heap failed at thread start and sent no request; A9 raised it to 16 GB, nothing else changed, the tier restarted with no prior reading); (2) A7, the unpooled allocator + NMT Internal instrument instead of nettyDirectMemoryUsage (made before the freeze); (3) A6, the priority-100 updateConfiguration client (made before the freeze). Class true positive. Strict reading: (2) and (3) do not change it; under (1) the cluster tier as first frozen never produced a reading (unit tier only: weak true positive). Rule for the paper (owner, 2026-12-08, review item 9): report both the strict (literal frozen result) and the lenient (accepted correction) counts.
