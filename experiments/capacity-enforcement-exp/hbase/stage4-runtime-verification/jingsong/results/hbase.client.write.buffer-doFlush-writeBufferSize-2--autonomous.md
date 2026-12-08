# hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous — stage-4 results  <!-- file: results/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md -->

> **Case:** [`hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 00:13 EST; unit tier 00:13–00:15 EST; cluster tier run of record 00:48–00:56 EST
> (after an interruption and two harness defects, §3; node clock MST = EST − 2 h, HBase/client logs UTC = EST + 5 h); self-checked; no run 2
>
> **Outcome class:** **true positive**: estimate `positive`; unit and cluster both Confirmed — caps (the buffer and the client's live Puts
> stay ≤ W + m and follow W exactly as traced; the uncapped control keeps all 395 MB and OOMs at 320 MiB where the capped runs fit).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/`](../harness/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/);
raw excerpts are in `hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/run1/`; the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol); the node is described in
[`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5`; repository HEAD at audit time `49f17c7b3`. sha256 as filed: `5fb940aa812946a69dd72c9229a1f9ae31692bdba12f05ac7a71f836ddd6083c`. After the audit's amendments A1–A8, frozen **2026-12-08 00:13:00 EST** (05:13:00 UTC; 22:13:00 MST on the node), before any harness run or reading, the whole-file sha256 is **`1e46caa7bd558328f1f14fd7c263e02e337e441314d9b818ef2e21eabca1dbf6`** (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). The only computation before the freeze was `MCalc` (the workload input m = `Put.heapSize()`, `run1/mcalc.txt`), not an observable. Section D takes the feedback afterwards, so the whole-file hash changes after the freeze. |
| **Harness** | [`../harness/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/`](../harness/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/): `TestBufferedMutatorWriteBufferCap.java` (the filed class plus the print-only `ENV` line, `A1-ENV.diff` against `…filed.java`), `unit-run.sh`; `BmCap.java` (the filed client, unchanged), `cluster-run.sh`, `log4j2-client.properties`; `MCalc.java` (pre-freeze m). md5 sums at the freeze: `run1/harness-md5.txt`; after the harness-only fixes of §3 (defects 1–2, `defect1-teardown.diff`, `defect2-rest-total.diff`) the run of record used `cluster-run.sh` md5 `3689fa08…` (`run1/harness-md5-final.txt`), also logged at the head of `run1/unit/unit-run.log` and `run1/cluster/cluster-run.log`. Uncommitted at run time; the coordinator files them. |
| **Tiers and values** | Unit (B2): W ∈ {64 KiB, 1 MiB, 2 MiB (default), 8 MiB, 0, `Long.MAX_VALUE`} single thread, N = 20 000 Puts of m = 1352 B, plus 8 threads at 1 MiB (informative). Cluster (B3): HBase 2.6.7 standalone on local FS; client W ∈ {4, 32, 128 MiB, 1 TiB control}, 6000 Puts of m = 65 888 B, Series H (`-Xmx1g`, histograms) and Series O (`-Xmx320m`, A5). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client heap of buffered `Mutation`s (sum of `heapSize()`), and live `Put`/`KeyValue` objects in the client JVM (B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 64 KiB, 1, 2 (default), 8 MiB, plus 0 and unlimited. B3b: 4, 32, 128 MiB plus the 1 TiB control (default 2 MiB not run in the cluster tier; it is in the unit tier). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit reads the operand only (gap named in B2d); cluster reads live objects after a full GC (`GC.class_histogram`) and the Series O heap limit. |
| A. Core question | usage driven to the limit and past it | Met | Unit: N·m = 27 MB ≫ W (≥ 3.2·W at 8 MiB). Cluster: 395 MB ≫ 128 MiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f flush counts were ranges from a guessed m (the 64 KiB range 350–370 cannot hold at the real m = 1352: exact 408); B3f used "~" bounds and an unbanded "+100 MB". **Amended** (A2, A7): exact formulas and values from the traced batch split. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words, no Invalid/Not-confirmed rows, no row for a 128 MiB Series O OOM. **Amended** (A3, A8). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Flush counts > 0 with other triggers off (unit); the buffer falling back below c at every crossing and the at-rest counts (cluster). |
| B. Logic | alternative explanations and their controls | Met | `Long.MAX_VALUE` / 1 TiB controls, `maxMutations` −1 and periodic flush 0, `getWriteBufferSize()` asserted, `READY W=`. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Paths (`~/hbase-2.6.7`, `/mydata/bmcap-run`), the `install` build and the cluster build do not fit the node. **Amended** (A1, A4). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 2 s sampling would give 2–4 samples per write phase; no timeouts; at-rest histogram without finalization; JDK 11 `jcmd`. **Amended** (A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc99` (environment.md). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly → Met | Series O at `-Xmx256m` leaves the 128 MiB run inside Parallel GC's 171 MiB old generation with ≤ 0 MB margin after counting all copies; **amended** to `-Xmx320m` (A5), where the control (395 MB) still cannot fit. Disk ≤ 8 × 0.8 GB; memory 2 GB + 1 GB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BufferedMutatorImpl.java:114-116,189-208,288-313,436-477`, `ConnectionConfiguration.java:40-41,119`, `ConnectionImplementation.java:508-510`, `BufferedMutatorParams.java:129-131`, `Mutation.java:443-466`, `AsyncProcess.java:228-302`, `SimpleRequestController.java:214-221,327-333,416-…,470-477,508-516`, `AsyncRequestFutureImpl.java:177-250,1278-1300`, root `pom.xml:728-743`. All as cited. |

**Retained copies counted before the freeze (A2, A7).** Single writer: (1) the buffer queue; (2) the in-flight batch (polled rows leave the
counter but stay referenced until the RPC completes; they were in the buffer just before, so (1)+(2) ≤ c = ⌊W/m⌋ + 1 Puts);
(3) **one completed batch can stay referenced** by the pool thread's `SingleServerRequestRunnable` between `waitUntilDone()` returning and
its `finally` (`AsyncRequestFutureImpl.java:245-246`), at most s Puts (the next submit waits for `decTaskCounters`); (4) the program's
local `p` (already inside (1)–(3)); (5) the serialized cell block, a netty buffer, not a `Put`. The batch split: one iteration sends
s' = min(s, c), s = min(⌊4 MiB/m⌋, 2048), because with one server the per-request heap/row checkers SKIP rather than END
(`SimpleRequestController.java:470-477,508-516`). So the per-sample bound is c + s (an allowance of one submit, ≤ 4 MiB, independent of
W). **Noise allowance:** none for counts (each histogram follows a full GC); ±16 MiB for the live-bytes difference.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4) | Node paths, per-case source copy, no `install`, distribution copy instead of a build, JDK 8 tools, log4j on the client classpath, surefire counts | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed paths and builds do not fit the node / break the shared `~/.m2` rule |
| R2 (A1) | Print-only `ENV` line in the test | Applied 2026-12-08 | Confirm the surefire JVM from inside the test |
| R3 (A2, A7) | Exact predictions from m (pre-freeze `MCalc`) and the traced batch split s' | Applied 2026-12-08 | The filed 64 KiB flush range could not hold; a reading must be able to contradict the prediction |
| R4 (A7) | Count every retained copy: allow one completed batch (c + s) per write-phase sample | Applied 2026-12-08 | Source shows the window (lesson of the last Hadoop batch) |
| R5 (A5) | Series O heap 256 → 320 MiB | Applied 2026-12-08 | 128 MiB peak + baseline does not fit the 256 MiB old generation |
| R6 (A6) | 0.5 s sampling, GC.run ×2 before the at-rest histogram, timeouts, `impl` check | Applied 2026-12-08 | Too few samples; finalization noise (order-3 lesson) |
| R7 (A3, A8) | Verdict words per row; the 8-thread test informative only; exact batch-split values are a trace check, not a verdict condition | Applied 2026-12-08 | Every outcome needs a row; bands only on quantities the claim needs (order-3 lesson) |
| R8 | B1's "never exceeds W + m" should allow one completed batch (≤ one submit, 4 MiB) held for a short window after `waitUntilDone()` | Left for stage 3 (A8 handles it as a recorded finding) | Changes the claim's wording, not what the test decides |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (EST on the session node `pc63`; the node clock is MST = EST − 2 h; HBase and client log lines are UTC = EST + 5 h) |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665`), 32 cores, 125 GiB RAM, `/mydata` 753 GB local disk |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, the HBase daemon, the client, `javac`, `jcmd` and `jstat` |
| Maven (`mvn -v`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:<R>/src` from `systems/hbase/source/` (`rel/2.6.7`) at repository `49f17c7b3`. Distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 client jars); the client runs on `hbase-shaded-client-2.6.7.jar` (`hbase classpath`) plus the log4j jars. |
| Case-file commit / harness commit | `c470c27c5` (as filed) plus amendments A1–A8 (uncommitted at run time; frozen sha256 in §1) / harness uncommitted at run time |
| JVMs | Surefire: `maxHeap=2051014656`, PS Scavenge / PS MarkSweep (`run1/unit/BMCAP-lines.txt`, ENV line). HBase standalone (master + RS + ZK in one JVM): `-Xmx2G -XX:+UseConcMarkSweepGC` (`run1/cluster/cluster-run.log`, "standalone pid"). Client: Series H `-Xms1g -Xmx1g`, Series O `-Xmx320m`, JDK 8 default Parallel GC, `-XX:+ExitOnOutOfMemoryError`. |
| Storage for node data | `/mydata` local disk; default ports 2181/16000/16010/16020/16030 (free at start, `cluster-run.log`) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-2-run1/` (trimmed to 3.5 MB: `unit/` with the surefire reports, `cluster/{out,logs,conf,client}`, `cluster-attempt1/`, `cluster-attempt2/`, `cluster-attempt3-aborted/`, `harness/`). The small files are copied to `run1/` here. |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | cluster attempt 1 (00:15–00:23 EST) | whole tier | **Run interruption, not a runbook defect.** This agent session was stopped by the account's usage limit at about 00:20 EST while the node script ran on. The script in fact finished all 8 client runs (`run1/cluster-attempt1/cluster-run.log` ends `cluster runs done`, 22:23:01 MST), and HBase shut down cleanly at 05:23:11 UTC (`run1/cluster-attempt1/master-shutdown.txt`). The coordinator, not knowing this, asked for the cluster tier to be restarted from the beginning on the same frozen file. | Attempt 1 is kept aside (`run1/cluster-attempt1/`) and **not used for the verdict**; its data dirs were deleted and the tier restarted. | Coordinator, 2026-12-08 00:36 EST | none (no case-file change) |
| 1 | cluster attempt 1 | teardown (A6 "no java process left on every exit path") | The teardown waited on the master pid file. `stop-hbase.sh` removes the pid file before the standalone JVM exits, so the "java left" check ran about 10 s early and listed the stopping JVM (`run1/cluster-attempt1/cluster-run.log`, last lines). Nothing was actually left: the JVM exited at 05:23:11 UTC. | `cluster-run.sh` now waits up to 120 s for any java process whose arguments contain the run folder, then kills it (`harness/defect1-teardown.diff`). | 2026-12-08 00:36 EST; predictions and conclusions unchanged; the tier restarted | none (harness only) |
| 2 | cluster attempt 2 (00:36–00:44 EST) | B3e 6d / A6 at-rest reading | The script kept only `head -25` of the at-rest histogram, which cut its `Total` line. A7's banded live-bytes difference is read from that line, so it was missing (`run1/cluster-attempt2/rest-H-*.txt`). Every other reading was complete and equal to the prediction (`run1/cluster-attempt2/readings-attempt2.txt`). | The full at-rest histogram is kept (`harness/defect2-rest-total.diff`). | 2026-12-08 00:45 EST; predictions unchanged; the tier restarted | none (harness only) |
| 3 | cluster attempt 3 (00:45:32 EST) | script edit | The first edit for defect 2 put a `#` comment before the redirect, so the at-rest file would not have been written. Seen in the diff 4 s after start; the script was killed during HBase start-up, before any client ran (`run1/cluster-attempt3-aborted/cluster-run.log`). Its teardown stopped HBase; no java process and no port were left (checked by hand). | Comment moved to its own line (the final `defect2-rest-total.diff`). | 2026-12-08 00:47 EST; tier restarted | none |

The verdict uses the **run of record, attempt 4 (00:47:58–00:55:59 EST)**, `run1/cluster/`. Attempts 1 and 2 ran the same frozen design and
gave the same values for every reading they hold (§4.2 part 2); they are supporting, not substitutes. No prediction or band was changed
after any reading.

## 4. Run 1

**Scope:** the unit tier (7 tests) and the cluster tier Series H and Series O at W = 4, 32, 128 MiB and the 1 TiB control. The optional
`pe` cross-check was not run (A4). **Command logs:** `hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/run1/unit/unit-run.log`,
`hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/run1/cluster/cluster-run.log`. Readings summary (`harness/analyze.py`):
`hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous/run1/readings.txt`.

### 4.1 Readings

**Unit tier.** m = 1352 B, N = 20 000. Surefire: `Tests run: 7, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/mvn-test.log`). Values are from
`run1/unit/BMCAP-lines.txt`; "pred" is A2's exact value.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| ENV | java 1.8.0_514, maxHeap 2051014656, PS Scavenge / PS MarkSweep, N 20000, value 1000 | `run1/unit/BMCAP-lines.txt` |
| w64k (W = 65 536) | maxAfterReturn 64 896 (pred 64 896) ∈ (W − m, W]; flushes 408 (pred 408); final 10 816 (pred 10 816) | same |
| w1m (W = 1 048 576) | 1 047 800 (pred); flushes 25 (pred 25); final 811 200 (pred) | same |
| w2mDefault (W = 2 097 152) | 2 096 952 (pred); flushes 12 (pred 12); final 1 860 352 (pred) | same |
| w8m (W = 8 388 608) | 8 387 808 (pred); flushes 7 (pred 7); final 7 657 728 (pred) ∈ (W − 4 MiB − 2m, W] | same |
| w0 (W = 0) | maxAfterReturn 0; flushes 20 000 (= N); final 0 | same |
| controlUnlimited (W = `Long.MAX_VALUE`) | flushes 0; final = max = 27 040 000 = N·m | same |
| threads8w1m (informative) | maxAfterReturn 1 050 504 = W + 1928 B (1.43 m) ≤ W + 8m = 1 059 392; passed | same |
| `getWriteBufferSize()` = W | asserted in every test; 7/7 passed | `run1/unit/mvn-test.log` |

**Cluster tier** (run of record). m = 65 888 B, s = 63, c = ⌊W/m⌋ + 1. Files under `run1/cluster/`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 4 MiB | H | `READY` / `WRITTEN` | `BufferedMutatorImpl`, W = 4194304, m = 65888; maxBufAfterReturn 4 150 944 (pred 4 150 944), bufAtRest 988 320 (pred), 4368 ms; exit 0 | `client-H-4194304.out`, `cluster-run.log` |
| 4 MiB | H | live Puts: baseline / write-phase max / at rest | 0 / **64** (c = 64; bound c + s = 127; 6 samples with Puts) / **15** (pred 15; KeyValue 16) | `base-H-4194304.txt`, `hist-H-4194304.txt`, `rest-H-4194304.txt` |
| 4 MiB | H | at-rest live bytes (`Total`) | 13 022 640 B | `rest-H-4194304.txt` |
| 32 MiB | H | `READY` / `WRITTEN` | W = 33554432; maxBufAfterReturn 33 536 992 (pred), bufAtRest 30 044 928 (pred), 4109 ms; exit 0 | `client-H-33554432.out` |
| 32 MiB | H | live Puts | 0 / **510** (c = 510; bound 573; 6 samples) / **456** (pred 456) | `base-`, `hist-`, `rest-H-33554432.txt` |
| 32 MiB | H | at-rest `Total` | 42 098 400 B | `rest-H-33554432.txt` |
| 128 MiB | H | `READY` / `WRITTEN` | W = 134217728; maxBufAfterReturn 134 213 856 (pred), bufAtRest 133 818 528 (pred), 3060 ms; exit 0 | `client-H-134217728.out` |
| 128 MiB | H | live Puts | 0 / **2038** (c = 2038; bound 2101; 5 samples) / **2031** (pred 2031) | `base-`, `hist-`, `rest-H-134217728.txt` |
| 128 MiB | H | at-rest `Total` | 145 887 192 B | `rest-H-134217728.txt` |
| — | H | Total(128) − Total(32) | **103 788 792 B** ∈ [87 006 384, 120 540 816] (pred (2031 − 456)·m = 103 773 600) | `readings.txt` |
| 1 TiB (control) | H | `WRITTEN` / live Puts | maxBufAfterReturn = bufAtRest = 395 328 000 = 6000·m (no flush before `close()`), 319 ms; Puts 0 / 1647 (one write-phase sample) / **6000** at rest | `client-H-1099511627776.out`, `hist-`, `rest-H-1099511627776.txt` |
| 1 TiB (control) | H | at-rest `Total`; Total(ctrl) − Total(128) | 404 809 832 B; 258 922 640 B (expected near 261 509 472, unbanded) | `rest-H-1099511627776.txt`, `readings.txt` |
| 4 / 32 / 128 MiB | O (`-Xmx320m`) | exit / OOM | exit 0, `WRITTEN` and `CLOSED`, 0 OOM lines, in all three; same maxBufAfterReturn and bufAtRest as Series H | `client-O-*.out`, `cluster-run.log` |
| 1 TiB (control) | O | exit / OOM | `Terminating due to java.lang.OutOfMemoryError: Java heap space`, exit 3, no `WRITTEN` | `client-O-1099511627776.out`, `cluster-run.log` |
| all | all | server and client errors | no exception in any client output; master log: RegionTooBusy 0, CallQueueTooBig 0, responseTooSlow 0, ERROR 0 | `client-*.out`, `cluster-run.log` |
| all | teardown | node state | `java left: []`, `ports left: []` | `cluster-run.log` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity:** valid. 7 of 7 tests ran and passed [observed: `run1/unit/mvn-test.log`]. The surefire JVM is JDK 8 with Parallel GC and a 2 GB
   heap [observed: ENV line]. `maxMutations` −1 and periodic flush 0 are set in `runSingle` [observed: harness source], and the control
   shows 0 flushes over 27 MB, so no other trigger fired [observed: `BMCAP-lines.txt`]. m = 1352 [observed].
2. **Readings:** nothing unusual. Every single-thread value equals A2's exact prediction (18 of 18 numbers) [observed: `BMCAP-lines.txt`,
   `readings.txt`].
3. **Matched row (A3):** "Confirmed — caps". Each capped maximum is in (W − m, W] (64 896 / 1 047 800 / 2 096 952 / 8 387 808), each final
   is ≤ W, flushes 408 / 25 / 12 / 7 are above the filed bound, W = 0 gives 0 and 20 000 flushes, and the control gives 0 flushes and
   N·m [observed: same].
4. **Excluded rows:** *Refuted*: no maximum > W; the maxima rise with W (×16, ×2, ×4) and the 8 MiB final (7.66 MB) is below W, not ~N·m.
   *Not confirmed*: no maximum ≤ W − m, no flush count below the bound. *Invalid*: it compiled, `getWriteBufferSize()` = W was asserted,
   the control grew [observed: same].
5. **Observed vs. inferred:** [inferred: each drop of the operand is a size-triggered flush from L292–L313]: rests on the other triggers
   being off (constructor arguments) and on the control showing no drop at all when W is not reached.
6. **Deviations and gaps:** the print-only ENV line (A1). The unit tier reads the operand, not real heap (named gap, B2d).
7. **Core question:** the operand never exceeds W after `mutate()` returns, comes within one Put of W, and scales with W, while the same
   workload with no binding cap keeps all 27 MB; the disallow branch fired exactly as many times as traced. **The constraint caps the
   buffer.** With 8 writer threads the after-return maximum was W + 1.43 m, within the filed W + 8m.

**Conclusion (one line):** A3 row "Confirmed — caps", confirmed.

**Cluster tier**

1. **Validity:** valid. HBase standalone came up with 1 server and `-Xmx2G` [observed: `cluster-run.log`]. Every client printed
   `impl=org.apache.hadoop.hbase.client.BufferedMutatorImpl`, the configured W and m = 65 888 [observed: `client-*.out`]. There were no
   client exceptions and no server pushback [observed: same, `cluster-run.log`]. The client `hbase-site.xml` sets no write-buffer,
   maxmutations or periodic-flush key [observed: `run1/cluster/hbase-site.xml`: its properties are `hbase.cluster.distributed`, `hbase.tmp.dir`, `hbase.unsafe.stream.capability.enforce`, `hbase.rootdir` and `hbase.zookeeper.property.dataDir`; the script's "client-conf write-buffer keys: 3" count matched only the run-folder name inside the three path values]. The limit was reached: the buffer
   fell back after crossing W in every capped run [observed: maxBufAfterReturn = (c − 1)·m and at-rest count < 6000].
2. **Readings:** every reading is in its frozen band, and every exact value equals A7's prediction [observed: `readings.txt`]. The
   write-phase maxima equal c exactly (64 / 510 / 2038): samples caught a flush in progress (buffer plus in-flight batch). No sample fell in
   the completed-batch window (c, c + s] that A7 allowed. Only 5–6 samples per capped run, and 1 for the control (its write phase lasted
   319 ms), contained Puts. The earlier attempts 1 and 2 gave the same exact values in every run [observed:
   `cluster-attempt1/readings-attempt1.txt`, `cluster-attempt2/readings-attempt2.txt`].
3. **Matched row (A8):** "Confirmed — caps". Every capped run: `BufferedMutatorImpl`, W and m as configured, exit 0, no
   `RetriesExhausted…`; maxBufAfterReturn ∈ (W − m, W]; write-phase samples ≤ c + s (in fact ≤ c); at-rest count ≤ ⌊W/m⌋ and equal to
   bufAtRest/m (15, 456, 2031); counts rise with W while the control holds 6000 (395 MB). Series O: the capped runs complete at
   `-Xmx320m`, and the control ends with `java.lang.OutOfMemoryError: Java heap space` [observed: `client-*.out`, `rest-*`, `hist-*`].
4. **Excluded rows:** *Refuted*: no sample > c + s, no at-rest count > ⌊W/m⌋, no maxBufAfterReturn > W, the counts rise with W, no capped
   OOM. *Not confirmed*: no capped OOM, the live-bytes difference is in band (103.8 MB), the control OOMed. *Invalid*: printed W and m
   match, the mutator is `BufferedMutatorImpl`, there are no exceptions, and the control grew to 6000 [observed: `readings.txt`].
5. **Observed vs. inferred:** (a) [inferred] the at-rest Put count is the live mutation heap held by the buffer. It rests on the count
   equalling bufAtRest/m in every run and on the writer thread having ended. (b) [inferred] the live-bytes rise follows the buffer. It rests
   on the 128 − 32 MiB difference matching (2031 − 456)·m to within 15 192 B (0.015%).
6. **Deviations and gaps:** the tier was restarted three times (§3: one interruption, two harness defects, one aborted edit); the
   predictions and bands never changed. The peak between samples is not observed; it is bounded by c Puts plus one completed batch (A7).
   Series O uses 320 MiB, not the filed 256 MiB (A5, before the freeze). The optional `pe` run was not done.
7. **Core question:** usage follows W. The live mutation heap at rest is 1.0 / 30.0 / 133.8 MB at W = 4 / 32 / 128 MiB (count × m), and
   the client's total live heap rises by 103.8 MB from 32 to 128 MiB, as traced. The disallow branch fired at every crossing (the buffer
   never exceeded c Puts). With the cap not binding, the same client holds all 395 MB and runs out of a 320 MiB heap that the capped runs
   fit in. **The constraint caps the client's buffered-mutation heap.**

**Conclusion (one line):** A8 row "Confirmed — caps", confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mvn-test.log` (Tests run 7, F 0, E 0), the `BMCAP ENV` line, `run1/cluster/cluster-run.log` (HBase up, `-Xmx2G`, java/ports left empty), `run1/cluster/hbase-site.xml` (no write-buffer, maxmutations or periodic-flush property) and the 8 `client-*.out` (READY lines; exceptions grepped: none). |
| 2. Readings | yes | `analyze.py` re-parses the raw files; it recomputes every prediction from the printed m and the A2/A7 formulas, so no number in §4.1 is typed by hand. Its output for attempts 1 and 2 matches as well. |
| 3. Matched row | yes | Each conjunct of A3's and A8's Confirmed rows was checked against a cited file. The 8-thread test is informative only (A3) and passed anyway. |
| 4. Excluded rows | yes | Every Refuted, Not confirmed and Invalid row of A3/A8 and B2g/B3g has a reading that excludes it (§4.2 part 4). |
| 5. Observed vs. inferred | yes | (a) The at-rest Put count equals bufAtRest/m in all four runs (`rest-H-*.txt` vs `client-H-*.out`), and the client's writer thread had ended (`WRITTEN` printed after `join`). (b) The live-bytes difference matches (2031 − 456)·m to 0.015%. |
| 6. Deviations and gaps | yes | Restarts are recorded in §3 with their files. The run of record has a complete set of files. No band was changed: the frozen copy `run1/case-amended.FROZEN.md` has the same A7/A8 text as used here. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (exact at-rest counts and maxima), disallow evidence (flushes / falls below c), real resource (live objects after a full GC, live bytes, and the OOM boundary), positive control (all 6000 kept, OOM at 320 MiB). |

### 5.2 Run 2?

**No** (2026-12-08). Every conclusion rests on readings that equal exact predictions; the inferred statements are checked by equalities
in the raw files; the result confirms the case and does not refute it or confirm a bypass. Two earlier complete cluster attempts of the
same frozen design gave identical values.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers are Confirmed — caps.

**Claim tested (B1):** for a `BufferedMutator` from a `Connection` configured with `hbase.client.write.buffer = W`, written to by one thread
with single-mutation `mutate()` calls of heap size m, the client's retained mutation heap stays at about W (`currentWriteBufferSize ≤ W`
after every `mutate()`; buffered plus in flight ≤ W + m), so client heap used by buffered writes scales with W, not with the number of
mutations; with W effectively unlimited the same workload retains all mutations.
"Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row as amended A3 / A8) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (all single-thread values exact; control keeps N·m) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (live Puts ≤ c, at-rest counts exact, live heap +103.8 MB from 32 to 128 MiB; capped runs fit 320 MiB, control OOMs) | caps | run 1 (run of record, attempt 4) + self-check | 2026-12-08 |

**Findings beyond the verdict.**
- One flush iteration sends at most s' = min(⌊4 MiB/m⌋, 2048, c) rows, because with one server the per-request heap and row checkers
  SKIP rather than END. So for W above one request the sync buffer hovers in (W − s'·m, W] and does not drain to 0. All 18 unit and 12
  cluster exact values followed from this.
- Source (not observed in this run): a completed batch can stay referenced by the pool thread for a moment after `waitUntilDone()`
  returns (`AsyncRequestFutureImpl.java:245-246`). B1's "≤ W + m" should read "≤ W + m plus at most one completed submit (≤ 4 MiB)
  for that window" (R8, for stage 3).
- With 8 writer threads at 1 MiB the after-return maximum was W + 1.43 m (unit), within the filed W + 8m.

**Feedback filed:** the case file's section D "Stage-4 feedback" is written in `case-amended.md` (for the coordinator to file with the
amendments A1–A8). No section of the claim is refuted. R8 is left for stage 3.
