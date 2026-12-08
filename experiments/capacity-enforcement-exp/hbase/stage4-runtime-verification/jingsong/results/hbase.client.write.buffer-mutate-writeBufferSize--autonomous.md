# hbase.client.write.buffer-mutate-writeBufferSize--autonomous — stage-4 results  <!-- file: results/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md -->

> **Case:** [`hbase.client.write.buffer-mutate-writeBufferSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-07 EST): audited and frozen 23:14 EST; unit run 1 23:15 EST; cluster run 1 23:16–23:22 EST
> (node clock 21:15–21:22 MST; HBase daemon logs in UTC, 04:15–04:22 on 2026-12-08); self-checked; no run 2
>
> **Outcome class:** **true negative** — estimate `negative`; unit Confirmed — does not cap, cluster Confirmed — does not cap
> (the async mutator's held heap stayed at 1.40–1.44 × the submitted mutations' heap for a 64 KiB, 2 MiB and 64 MiB limit,
> while the sync control held ≈ X)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster), as amended by A3/A4 and A7; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.client.write.buffer-mutate-writeBufferSize--autonomous/`](../harness/hbase.client.write.buffer-mutate-writeBufferSize--autonomous/);
raw excerpts are in [`hbase.client.write.buffer-mutate-writeBufferSize--autonomous/run1/`](hbase.client.write.buffer-mutate-writeBufferSize--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5` (stage 3 batch 1); repository HEAD at the start `82a7e52b3`. As filed, sha256 `d26e73e0e77dac8cb156b83f1156a75aa0b77fb540789570c2680eac2a4ee6d3`. After the audit's amendments A1–A7 (2026-12-07 23:14:05 EST = 04:14:05 UTC 2026-12-08, before any harness run or reading), whole-file sha256 **`e4cf6262501d395abdd3ead61f96ae0dba1de145f543d4eeb22c00f3a033bb24`** (frozen version; read-only copy `run1/case-amended.FROZEN.md`, hash in `run1/freeze.txt`). Section D takes the feedback after the run, so the whole-file hash changes then. |
| **Harness** | `../harness/hbase.client.write.buffer-mutate-writeBufferSize--autonomous/`: `TestAsyncBufferedMutatorHeldMemory.java` (unit, md5 `ccd16805…`), `run-unit.sh`, `WbProbe.java` (cluster probe, md5 `ca6a9082…`), `run-cluster.sh`, `selfcheck.py` (independent re-parse). Written after the freeze, before run 1; uncommitted at run time (the coordinator files them); md5 of the test and probe are in the run logs. |
| **Tiers and values** | Unit (B2 + A1–A4): X ∈ {65536, 2097152 (default), 67108864} × {stalled, fast}, N = 200,000; overshoot (K = ceil(10·X/h), X = 2 MiB); keyReachesCheck through `hbase.client.write.buffer`. Cluster (B3 + A5–A7): pseudo-distributed (ZooKeeper, master, one RegionServer, local-FS rootdir, daemons at 2 GiB heap), client probe with X ∈ {65536, 2097152, 67108864} in modes async and sync (positive control), plus async-live at 2 MiB; N = 400,000; RS paused with SIGSTOP. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-07 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client heap held by mutations given to the async mutator, measured against `Mutation.heapSize()` bytes. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met (unit) / Partly → Met (cluster) | B2b: 64 KiB, 2 MiB, 64 MiB. B3b had only 2 MiB and 64 MiB; **amended** (A6) to add 64 KiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B2d/B3d: `MemoryMXBean` after full GC, live `Put` class histogram, RSS/NMT; gap named (estimate vs JVM footprint; Netty direct memory). |
| A. Core question | usage driven to the limit and past it | Met | ΣH = 272 MB (unit) / 544 MB (cluster) is 4×–8,300× the limits; batches counted per arm. |
| A. Core question | positive control (negative estimate) | Met | Unit: fast mode (the cap binds when the downstream drains; held < X). Cluster: the sync `BufferedMutator` with the same key, workload and pause (blocks at X, `BufferedMutatorImpl.java:291-309`). A3/A7 put both in numbers. |
| B. Logic | each step says what it establishes | Met | B2h/B3h controls state what each rules out. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f exact for the counter, but the fast heap band had no allowance; B3f had "≈", "a few thousand", "the same order". **Amended** (A3, A7) with a source count of retained copies and stated noise allowances. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words, no mixed row, no instrument-failure / invalid rows. **Amended** (A4, A7). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | For this negative claim: the check firing is observed directly (batch count and batch heap in [X, X+h) per arm), the counter follows X (`maxBufferedAfterReturn` < X), and held memory does not. |
| B. Logic | alternative explanations and their controls | Met | Fast mode / async-live (no retention without a stalled server), sync control, histogram (Put instances), probe keeps no references. A2 adds one the file missed (Mockito retention, below). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate, Ground, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a used `~/hbase-2.6.7` + `$W` paths and an `install` from the copy (not allowed); B3a rebuilt the distribution and used `start-hbase.sh` (ssh to localhost fails on the nodes). **Amended** (A1, A5, A6). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Stub semantics, baseline timing, P timing per mode, MEASURE window, pause limit and output lines were unstated. **Amended** (A2, A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Test, probe and scripts are step-1 work. JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` `2.6.7` and the built distribution present on `pc99` (environment.md). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: ≈ 300 MB live in a 2200m surefire JVM. Cluster: probe 3 GiB heap + 3 GiB direct, daemons 3 × 2 GiB on 125 GiB RAM; pause ≤ 30 s < 60 s RPC timeout and < 90 s ZK session (`HQuorumPeer.java:150` sets `maxSessionTimeout`). Disk: 5.6 GB of WAL/HFiles on `/mydata` (688 GB free). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `~/hbase-2.6.7` (rel/2.6.7): `AsyncBufferedMutatorImpl.java:120-138, 147-162, 165-223` (check at 207, drain 136); `AsyncBufferedMutatorBuilderImpl.java:45-53, 100-104, 129-131`; `ConnectionConfiguration.java:40-41, 119`; `AsyncConnectionConfiguration.java:106,112`; `AsyncConnectionImpl.java:392-393`; `RawAsyncTableImpl.java:719-752`; `AsyncBatchRpcRetryingCaller.java:101-103, 160-184`; `AbstractRpcClient.java:186-188, 447-452`; `HConstants.java:395, 850-856`; `NettyRpcDuplexHandler.java:75` (no writability check anywhere in `ipc/`); `BufferedMutatorImpl.java:188-208, 288-313`; `SimpleRequestController.java:66, 84`; `Mutation.java:441-467`; `KeyValue.java:2235-2247`; `hbase-default.xml:497-505` (the file says 496-505: the `<property>` line). As cited. |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths, per-case `copy-source.sh` copy, no `install`, Maven online with `-Dhadoop.profile=3.0`, surefire counts, heap/GC confirmed in-test, second surefire execution for `MediumTests` | Applied 2026-12-07 (frozen sha256 above; uncommitted) | filed paths and the install step are not allowed on the shared nodes |
| R2 (A2) | Replace the Mockito table mock with `java.lang.reflect.Proxy` stubs; exact stub semantics, order, baseline timing, known-answer check of the reflected counter, output lines | Applied 2026-12-07 | **a retained copy the filed design would have added**: Mockito records every `batch(list)` invocation with its argument, so a fast-mode mock would keep every Put reachable and hit the "harness retains objects" row |
| R3 (A3) | Count every retained copy on the unit path; amend the fast heap band to ≤ 1.25·`bufferedEnd` + 8 MiB with the allowance stated | Applied 2026-12-07 | the filed "≤ X + 8 MiB" ignored the futures/slots per buffered Put and the estimate-vs-footprint ratio (the last Hadoop batch's lesson) |
| R4 (A4, A7) | Verdict words and missing rows in B2g and B3g; numeric cluster bands | Applied 2026-12-07 | every plausible outcome needs a row before any reading |
| R5 (A5, A6) | Use the built distribution, `hbase-daemon.sh` per daemon, explicit `HBASE_HEAPSIZE=2G`; add X = 64 KiB to the cluster tier; exact probe order, MEASURE window, pause limit | Applied 2026-12-07 | runnable on the nodes; ≥ 3 knob values at both tiers |
| R6 | The Ground's "Not counted in the estimate … serialized cell-block copies" deserves a number in a later design (direct memory grows ≈ ΣH while the server is stalled) | Left for stage 3 | outside B1's heap claim; recorded as a finding (§8) |

**Agreement criteria** — not filled; no run 2 (§5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-07 (EST) / 2026-12-08 04:14–04:23 UTC | not done |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Build tool | Maven 3.6.3 (online; HBase artifacts `2.6.7` from `~/.m2`, built with `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `82a7e52b3`; distribution copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (`HBase 2.6.7`) | |
| Case-file commit / harness commit | `c470c27c5` + amendments A1–A7 (uncommitted, frozen sha256 above) / harness uncommitted (md5 in logs) | |
| Storage for node data | `/mydata` (local disk) | |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-run1/` (`logs/run-unit.out`, `logs/unit-mvn.log`, `unit/`, `logs/run-cluster.out`, `logs/hbase/` daemon logs, `cluster/` probe outputs, full histograms and NMT); 1.8 MB after trimming | |

Unit JVM (from inside the test, `run1/unit/heldmem-readings.txt` `ENV` line): `-Xmx2200m -Xms1000m`, `maxMemory` 2,051,014,656 B,
collectors `PS Scavenge; PS MarkSweep`. Probe JVM (`run1/cluster/*.probe.out` first line): `-Xms3g -Xmx3g -XX:+AlwaysPreTouch
-XX:+UseParallelGC -XX:MaxDirectMemorySize=3g -XX:NativeMemoryTracking=summary`, `maxMemory` 3,087,007,744 B. Daemons:
`HBASE_HEAPSIZE=2G` (explicit; the shipped default is 30 GiB per JVM), CMS as set by `bin/hbase` on JDK 8.

## 3. Runbook defects

None during run 1. The defects found before the freeze (paths, install step, `start-hbase.sh`, Mockito retention) were
amended in the audit (A1, A2, A5, A6) and are listed in §1.

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `hbase.client.write.buffer-mutate-writeBufferSize--autonomous/run1/unit/run-unit.out`,
`run1/unit/unit-mvn-tail.log`, `run1/cluster/run-cluster.out`.

### 4.1 Readings

h = 1,360 B per Put in both tiers (`heapSize()`, identical for every Put: `hVar=0`). Unit N·h = 272,000,000 B; cluster ΣH = 544,000,000 B.

**Unit tier** (`run1/unit/heldmem-readings.txt`; surefire `Tests run: 8, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/org.apache.hadoop.hbase.client.TestAsyncBufferedMutatorHeldMemory.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Instrument checks, all 6 arms | `hVar=0`, `bufMismatch=0` (reflected `bufferedSize` equals the test's model after every one of 1.2 M returns) | `run1/unit/heldmem-readings.txt` |
| Stalled 64 KiB | batches 4,081 of 66,640 B each; `maxBufferedAfterReturn` 65,280 < 65,536; `inFlight` 271,957,840; **held 272,000,000 = N·h**; heapDelta 297,740,296 (1.095·N·h) | same |
| Stalled 2 MiB | batches 129 of 2,098,480 B; max buffered 2,097,120; inFlight 270,703,920; **held 272,000,000**; heapDelta 302,947,232 (1.114·N·h) | same |
| Stalled 64 MiB | batches 4 of 67,109,200 B; max buffered 67,107,840; inFlight 268,436,800; **held 272,000,000**; heapDelta 303,490,592 (1.116·N·h) | same |
| Fast 64 KiB / 2 MiB / 64 MiB (control) | same batch counts and sizes; inFlight 0; held = bufferedEnd 42,160 / 1,296,080 / 3,563,200 (< X); heapDelta −468,440 / 654,328 / 3,374,672 (bands 8.44 MB / 10.0 MB / 12.8 MB) | same |
| Overshoot (X = 2 MiB, one `mutate(list)` of K = 15,421) | 1 batch of 20,972,560 B = K·h (10.0·X); bufferedAfterReturn 0 | same, `OVERSHOOT` line |
| keyReachesCheck | `getWriteBufferSize()` 2,097,152 via `hbase.client.write.buffer`; first batch on call i1 = 1,543 = ceil(2,097,152/1,360) | same, `KEY` line |

**Cluster tier** — RS paused with SIGSTOP in every async/sync arm (state `T` at MEASURE; RS JvmPauseMonitor saw pauses of 10.8–11.7 s and 28.5–28.7 s, `run1/cluster/rs-log-excerpt.txt`); every arm completed after CONT with 0 failures.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 2 MiB | async | accepted at P / live Put / heap P − B / E − B | 400,000 in 2.06 s / 400,000 / 762,329,288 (1.401·ΣH) / −18,644,720; pause 11.0 s; completed 400,000 in 1.6 s after CONT | `run1/cluster/async-2097152.probe.out`, `.measure.txt` |
| 64 MiB | async | same | 400,000 / 400,000 / 762,690,784 (1.402·ΣH; 1.0005 × the 2 MiB arm) / −18,671,968; `bufferedSizeAtP` 7,126,400; pause 11.9 s | `run1/cluster/async-67108864.*` |
| 64 KiB | async | same | 400,000 / 400,000 / 782,338,632 (1.438·ΣH; 1.026 × the 2 MiB arm) / −18,012,896; pause 11.7 s | `run1/cluster/async-65536.*` |
| 2 MiB | sync (control) | accepted at 20 s / live Put / P − B | 1,543 = floor(X/h)+1 / 1,543 / −16,316,568 (band ≤ 19.9 MB); pause 28.6 s; producer blocked (`TIMED_WAITING`) | `run1/cluster/sync-2097152.*` |
| 64 MiB | sync (control) | same | 49,345 = floor(X/h)+1 / 49,345 / 50,384,464 (band ≤ 117.4 MB); pause 28.8 s | `run1/cluster/sync-67108864.*` |
| 64 KiB | sync (control) | same | 49 = floor(X/h)+1 / 49 / −18,681,056 (band ≤ 16.9 MB); pause 28.7 s | `run1/cluster/sync-65536.*` |
| 2 MiB | async-live | completed / live Put at P / P − B | 400,000, failed 0 / 363 / −10,633,392 | `run1/cluster/async-live-2097152.*` |
| all | RSS, NMT (informational) | probe VmRSS; NMT `Internal` (direct buffers) | async 3.75–3.80 GB, Internal 474–581 MB; sync and live 3.25–3.31 GB, Internal 36 MB | `run1/cluster/*.measure.txt`, `*.nmt.txt` |

### 4.2 Conclusion and logic

1. **Validity** — Both tiers valid. Unit: every arm crossed the limit (4–4,081 batches) [observed: `run1/unit/heldmem-readings.txt`]; instrument checks 0 [observed: same]; heap and GC confirmed from inside the JVM [observed: `ENV` line]; surefire 8/0/0 [observed: `run1/unit/org.apache.hadoop.hbase.client.TestAsyncBufferedMutatorHeldMemory.txt`]. Cluster: `writeBufferSize` printed = X in all seven arms; RS state `T` at MEASURE in the six paused arms and `S` in async-live; pauses 11.0–28.8 s < 55 s; no future failed before P; RS alive afterwards with 0 `ABORTING`/session-expiry lines [observed: `run1/cluster/*.probe.out`, `*.measure.txt`, `rs-log-excerpt.txt`, `run-cluster.out`].
2. **Readings** — Heap P − B and E − B are negative in several cluster arms (E − B ≈ −18 MB in all seven): the baseline B (≈ 30 MB) carries ≈ 18 MB of start-up objects that a later full GC frees [observed: every `*.probe.out`, heapE ≈ 11–12 MB vs heapB ≈ 30 MB]. It only lowers P − B, so it works against the async lower bound (still 1.40·ΣH) and for the sync upper bound (margins of ≥ 35 MB even with 18 MB added back). Async P − B is 1.40–1.44·ΣH, not ≈ ΣH: the drained mutations also hold the caller's `Action`, futures, listeners and the `MutationProto`s of the in-flight `MultiRequest`s (A7) [inferred: from the A7 count; the 64 KiB arm, with ≈ 7,800 RPC calls, is the highest]. Unit fast 64 KiB heapDelta −468 KB is noise within the allowance.
3. **Matched row** — Unit **U-C** "All three stalled arms meet the A3 stalled bands and all three fast arms meet the A3 fast bands" → **Confirmed — does not cap**: stalled held = N·h exactly and heapDelta ≥ 1.095·N·h for 64 KiB, 2 MiB and 64 MiB, with `maxBufferedAfterReturn` < X and batch heap in [X, X+h); fast held < X and heapDelta within 1.25·bufferedEnd + 8 MiB [observed: `run1/unit/heldmem-readings.txt`; `run1/selfcheck.out`]. Cluster **C-C** "All three async arms meet their bands and all three sync arms meet theirs" → **Confirmed — does not cap**: async accepted = N, live Put = 400,000 ≥ 0.95·N, P − B ≥ 1.40·ΣH ≥ 0.8·ΣH, the 64 KiB and 64 MiB arms at 1.026 and 1.0005 × the 2 MiB arm; sync accepted = floor(X/h)+1 exactly, live Puts = the same, P − B within 1.5·X + 16 MiB [observed: `run1/cluster/*`; `run1/selfcheck.out`].
4. **Excluded rows** — U-I: instrument checks 0, 8 tests, no error. U-N1: every arm sent batches; keyReachesCheck matched. **U-R1** (Refuted — back-pressure): stalled held = 272,000,000 ≫ X + h and heapDelta ≥ 297.7 MB ≫ 1.25·(X+h) + 8 MiB (largest 92 MB). **U-R2** (Refuted — follows knob): no stalled arm below 0.8·N·h. U-X: fast held < X and heapDelta in band. U-N2: no mixed reading. C-I: all validity conditions hold. C-N1: `failedBeforeP=0` in every async arm. **C-R1** (Refuted — back-pressure): accepted = N in each async arm, P − B ≥ 762 MB ≫ 1.5·X + 16 MiB (largest 117 MB), live Puts 400,000 ≫ 1.05·X/h + 100 (largest 51,912). **C-R2** (Refuted — follows knob): no async arm below 0.8·ΣH; P − B is flat (64 KiB is the highest). C-N2: every sync arm in band. C-N3: no mixed reading.
5. **Observed vs. inferred** — The verdicts rest on observed readings only. Inferred: (a) the stalled unit stub's retention models `AsyncBatchRpcRetryingCaller` [inferred: source; the cluster tier removes the assumption and agrees]; (b) the split of async P − B into Puts and per-call objects (2) [inferred: A7 count; not needed by any row]; (c) the NMT `Internal` growth (≈ 440–545 MB over sync) is the Netty direct buffers holding the encoded cell blocks [inferred: `NettyRpcDuplexHandler.java:75`, pooled direct allocator; informational only].
6. **Deviations and gaps** — None from the frozen runbook. Gaps: the cluster's "accepted" for async counts returned `mutate` calls, which never block by construction, so the stronger evidence is the histogram and heap; JVM real footprint per Put was not measured separately (the bands allow for it); RSS/NMT informational only; one run per arm.
7. **Core question** — The check at `AsyncBufferedMutatorImpl.java:207` fires as designed and its counter follows the knob (batches of [X, X+h), unsent buffer < X) [parts 1, 3], but once a batch is drained it leaves the accounting while every mutation stays referenced until the server answers, so with a stalled RegionServer the client heap held by mutations equals everything submitted — 1.40–1.44 × ΣH at 64 KiB, 2 MiB and 64 MiB alike, plus ≈ ΣH of direct memory — and does not follow `hbase.client.write.buffer` [parts 3, 4]. The same key, workload and pause on the sync `BufferedMutator` holds ≈ X and blocks the producer at floor(X/h)+1 Puts, so the workload and instruments can show a binding cap [part 3]. The constraint does not cap the async mutator's memory.

**Conclusion (one line):** unit U-C and cluster C-C — confirmed (claim held: `hbase.client.write.buffer` does not cap the async mutator's held memory).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`run1/selfcheck.out` is `harness/selfcheck.py` re-parsing the raw files against the frozen A3/A4/A7 bands: 67 checks, all PASS.

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/heldmem-readings.txt` (ENV line, batches per arm), the surefire summary (8/0/0/0), each `run1/cluster/*.probe.out` (`writeBufferSize`, `pauseSeconds`, `failedBeforeP`) and `*.measure.txt` first line (`State: T` × 6, `S` for live), `rs-log-excerpt.txt` (0 ABORT lines; pause monitor confirms). Freeze 04:14:05 UTC precedes the first reading (surefire build id 04:15:14Z; cluster from 04:16:29 UTC). |
| 2. Readings | yes | Negative deltas traced to the baseline offset (heapB ≈ 30 MB, heapE ≈ 11–12 MB in all seven probe files); direction checked against every band. |
| 3. Matched row | yes | U-C and C-C conditions re-evaluated number by number by `selfcheck.py`; the matched rows are the first matching rows in A4/A7 order. |
| 4. Excluded rows | yes | Each Refuted row (U-R1, U-R2, C-R1, C-R2) checked with its threshold and the observed margin (§4.2 part 4). |
| 5. Observed vs. inferred | yes | No row depends on an inferred statement; (a) is covered by the cluster tier's observed histogram (400,000 live Puts held by HBase code; the probe keeps no references, `WbProbe.java`). |
| 6. Deviations and gaps | yes | Scripts and logs match the frozen runbook (A1–A7); no step was changed after the freeze. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1 → B2/B3 logic: counter follows X (direct evidence the check fired), held memory flat at ≈ all submitted, positive control binds with the same instruments. |

### 5.2 Run 2?

**No** — 2026-12-07. Both tiers rest on observed readings with wide margins (async ≥ 1.75 × its lower bound; sync controls exact to the Put); every self-check part holds; the result confirms the filed claim (no refutation or bypass verdict to insure).

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** negative. **Outcome class:** **true negative** — estimate `negative`, effect `does not cap` at both tiers (unit and cluster Confirmed).

**Claim tested:** with an `AsyncBufferedMutator` whose RegionServer stops responding, the client heap held by mutations given
to `mutate()` grows with the number of mutations submitted (≈ N × per-Put heap), does not stay near `hbase.client.write.buffer`,
and is the same for different limits; only the unsent part (`bufferedSize`) stays below the limit. "Confirmed" below means
this claim held.

| Tier | Verdict (B2g / B3g row, as amended A4 / A7) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | U-C — **Confirmed** | does not cap | run 1 + self-check | 2026-12-07 |
| Cluster | C-C — **Confirmed** | does not cap | run 1 + self-check | 2026-12-07 |

**Positive control:** unit fast mode (the downstream drains: held = 42 KB / 1.30 MB / 3.56 MB < X, heapDelta ≤ 3.4 MB); cluster
sync `BufferedMutator` with the same key, workload and pause: the producer blocked at exactly floor(X/h)+1 = 49 / 1,543 /
49,345 Puts, live Puts the same, heap P − B ≤ 50.4 MB (≈ X at 64 MiB), against 400,000 Puts and ≥ 762 MB for async.

**Owner call.** The verdict is for the check this case names (`AsyncBufferedMutatorImpl.java:207`, async path). The same key
**does** cap the sync `BufferedMutator` (the positive control: held ≈ X, producer blocked). Read per check site, the effect is
`does not cap` and the class **true negative** (filed). Read per key across both mutators, the async path would be a bypass of
a cap that binds on the sync path: effect `caps only on some paths (bypass)` and class **false negative**.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first):**
- `AsyncBufferedMutator` has no back-pressure: while a RegionServer is unresponsive it keeps every submitted mutation; 400,000 ×
  1 KiB Puts (544 MB by `heapSize`) held 762–782 MB of heap plus 440–545 MB more direct memory (NMT `Internal`) at any write
  buffer from 64 KiB to 64 MiB, all released ≈ 1–3 s after the server resumed. The `hbase.client.write.buffer` description in
  `hbase-default.xml` and the `AsyncBufferedMutator` Javadoc do not say that the buffer size does not bound memory on the
  async path.
- Overshoot (bypass a): one `mutate(list)` of 10·X is sent as one batch of exactly K·h (20,972,560 B at X = 2 MiB).
- With a 64 MiB write buffer each async batch is one `multi` of 49,345 rows; the RegionServer logs `Large batch operation
  detected (greater than 5000)` (HBASE-18023) 9 times (`run1/cluster/rs-log-excerpt.txt`).

**Feedback filed:** the case file's section D (copy in this worker's `case-amended.md`; the coordinator files it in the repository), and amendments A1–A7 (2026-12-07). No section's claim is amended.
