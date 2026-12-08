# hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous — stage-4 results  <!-- file: results/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md -->

> **Case:** [`hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-07): audited and frozen 23:12 EST; unit tier 23:12–23:13 EST; cluster attempt 0 23:15–23:17 EST
> (instrument defects, discarded); cluster run 1 23:18–23:28 EST plus the A9 repeat 23:29–23:33 EST (node clock MST = EST − 2 h; HBase and
> client log lines are UTC = EST + 5 h); self-checked; no run 2
>
> **Outcome class:** **weak true positive**: estimate `positive`; unit Confirmed (caps); cluster Not confirmed, because the client's
> live-Put peak in run P8 missed the frozen band by 5.4% in one start-up sample. Every request-size, count and positive-control reading
> matched.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/`](../harness/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/);
raw excerpts are in `hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/run1/`; the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol); the node is described in
[`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5`. The repository HEAD at audit time was `82a7e52b3` (`f9b080587` when this file was written). sha256 as filed: `ca072d9ae910e643f59dac75563b9f2c4f4e9a6ef59e36514c307d82156a5232`. After the audit's amendments A1–A9, frozen 2026-12-07 23:12:19 EST (21:12:19 MST, 04:12:19 UTC), before any harness run or reading, the whole-file sha256 is **`db024e907f540e110f7afbb93c27e40941af74f43813a672f3e76427c3013f72`** (read-only copy `run1/case-amended.FROZEN.md`). A10 and A11 were added later as runbook-defect notes (§3); they change neither the predictions nor the conclusions. Section D takes the feedback, so the whole-file hash changes after the freeze. |
| **Harness** | [`../harness/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/`](../harness/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/). Unit tier: `TestAsyncBufferedMutatorWriteBufferCap.java` (md5 `4f37c67e…`; the filed class plus the print-only A2 lines, `A2.diff` against `…filed.java`) and `unit-run.sh`. Cluster tier: `AbmLoad.java` (md5 `986e2dd0…`; the filed program plus the print-only `STAT` line, `A6-AbmLoad.diff`), `sample.sh` (`a9cd98ec…`), `log4j2-client.properties` (`95f816cf…`), `cluster-run.sh` (`956863ea…`), and `analyze.py`, which re-parses the raw files. The md5 sums are logged in `run1/unit/unit-run.log` and `run1/cluster/out/cluster-run.log`. Uncommitted at run time; the coordinator files them. |
| **Tiers and values** | Unit (B2): W ∈ {16 KiB, 1 MiB, 8 MiB, 64 MiB} × puts per call k ∈ {1, 64}, plus bigcall, the uncapped control (W = 2^40), the stalled table and the conf path. Cluster (B3): a pseudo-distributed HBase 2.6.7 on local FS, with runs P1 / P8 / P64 (W = 1 / 8 / 64 MiB, paced at 16 MiB/s, 1 GiB), BIG (W = 8 MiB, 25 000 puts per call), CTRL (W = 1 GiB, explicit flush every 128 MiB) and U8 (unpaced, informative), plus P8r8, the A9 repeat of P8 at 8 MiB/s (supporting reading). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-07 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the mutator's buffered mutation heap (`bufferedSize`, a sum of `Mutation.heapSize()`), and so the bytes of each batch and `multi` request. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b uses four values (16 KiB, 1, 8, 64 MiB) around the 2 MiB default, and B3b uses three paced values plus CTRL. The default itself is not run; it lies between 1 and 8 MiB, and the conf test shows the default reaches the mutator (2097152). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | The unit tier reads the estimate, and B2d names the gap. The cluster tier measures the RS request bytes (`RequestSize_max`) and client live `Put` instances after a full GC. B3d names what it cannot split (buffered versus in-flight). |
| A. Core question | usage driven to the limit and past it | Met | T ≥ 8·W per arm (B2c); bigcall and BIG overshoot by one call. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Batch counts were "≈ T/W" (an exact 8 for 64 MiB would miss by one), and BIG said "16" where ⌈T/Hcall⌉ applies. **Amended** (A3 unit, A8 cluster): exact formulas. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g gave no verdict words, no "limit never reached" row and no invalid rows. **Amended** (A4, A9). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: size-triggered batches with the other triggers off (unit), and the TRACE line at `AsyncBufferedMutatorImpl.java:208` (cluster). |
| B. Logic | alternative explanations and their controls | Met | Uncapped control, CTRL, the conf path, periodic flush and maxMutations forced off, the `CONFIG wb=` echo. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed paths (`~/hbase-2.6.7`, `/mydata/$USER-s4`) and the install build do not fit the node. **Amended** (A1, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The sampler did not set `$RUN`, its 5 s gate could skip JMX samples, and its `jcmd` was JDK 11. There were no run timeouts. **Amended** (A6, A7). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, the `~/.m2` 2.6.7 artifacts and the built distribution are on `pc75` (environment.md). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 1 GiB of heap per paced run takes about 64 s at 16 MiB/s. Disk peaked at about 0.8 GB root + 0.8 GB WAL per run; the cluster folder was 12 GB at the end. Heap: 2 GB per daemon, 1 GB client, 2.2 GB surefire. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `AsyncBufferedMutatorImpl.java:90,120-138,175-178,204-214`, `ConnectionConfiguration.java:40-41,119`, `AsyncConnectionConfiguration.java:112-113`, `AsyncBufferedMutatorBuilderImpl.java:48,100-105,128-131`, `AsyncConnectionImpl.java:393,399`, `Mutation.java:443-466`, `RpcServer.java:463,474`, `HistogramImpl.java:80-81`, `hbase-client/pom.xml:182-205` (JUnit 5, Mockito), root `pom.xml:728,739-743,785` (argLine). All as cited. |

**Retained copies counted before the freeze (A8).** Live `Put` instances = the buffer (≤ n − 1 puts after `mutate()` returns) + every
drained batch whose RPC has not completed (n each) + the program's current call list (k) + the probe (1). The P bands
[0.5W, 2(W+h)] therefore assumed **at most one batch in flight**. Noise allowance: none for counts (each histogram follows a full GC),
and for `RequestSize` the band's 0.6–1.0 range is the allowance. This is the assumption that the P8 start-up sample broke (§4.2).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths, per-case source copy, distribution copy instead of a build, explicit JDK 8, surefire counts | Applied 2026-12-07, uncommitted (frozen sha256 above) | The filed paths do not exist on the node |
| R2 (A2, A6) | Print-only instrument lines (`ENV`, `capx`, `STAT`); a two-loop sampler with JDK 8 `jcmd` | Applied 2026-12-07 | Confirm the JVM from inside the test; no skipped JMX samples |
| R3 (A3, A8) | Exact batch and trace counts; bands for BIG and CTRL; retained-copy count; noise allowance stated | Applied 2026-12-07 | So that a reading can contradict the prediction |
| R4 (A4, A9) | Verdict words per row; limit-not-reached and invalid rows | Applied 2026-12-07 | Every outcome needs a row before any reading |
| R5 (A7) | Table checks, timeouts, RS-log greps, teardown on exit | Applied 2026-12-07 | Runnable and safe |
| R6 | A Pmax band for a client that has just connected should allow for the first RPC's set-up time, or the runbook should warm up the connection before the measured window | **Not seen at audit time**: found by the reading (§4.2), left for stage 3 / 4-R | Discovered from data, so it cannot be applied to this run |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-07 (EST; the node clock is MST, HBase and client logs are UTC) |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665`), 40 cores, 125 GiB RAM, `/mydata` 753 GB local |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the build, surefire, the daemons, the client and `jcmd` |
| Maven (`mvn -v`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:<R>/src` from `systems/hbase/source/` (`rel/2.6.7`) at repository `82a7e52b3`. Distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 client jars). The client runs on `hbase-shaded-client-2.6.7.jar` (what `hbase classpath` gives). |
| Case-file commit / harness commit | `c470c27c5` (as filed) plus amendments A1–A11 (uncommitted at run time) / harness uncommitted at run time |
| JVMs | Surefire: `maxHeap=2051014656`, PS Scavenge/PS MarkSweep, assertions on (`run1/unit/RESULT-lines.txt`, ENV line). Daemons: `-Xmx2g` each, `MaxHeapSize=2147483648`, `+UseConcMarkSweepGC` (`run1/cluster/out/cluster-run.log`). Client: `-Xmx1g`, JDK 8 default ParallelGC. |
| Storage for node data | `/mydata` local disk; ports 22181/26000/26010/26020/26030 |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-2-run1/` (trimmed to 2.2 MB: `unit/`, `cluster/{out,logs,conf,client}`, `cluster-attempt0/`, `harness/`, nohup files); the same files are in `run1/` here |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | cluster attempt 0 | B3d sampler (JMX) | The IPC bean names its histogram attributes `RequestSize_max`, `RequestSize_num_ops`, `ProcessCallTime_max`, `QueueCallTime_max` (capital letter); the filed `requestSize_max` raised `KeyError`, so there were 0 JMX samples (`run1/cluster-attempt0/cluster-P1.nohup`, `run1/cluster-attempt0/out/P1.jmx-before.json`). A10 had wrongly lower-cased A6's call-time names. | `sample.sh` reads the capitalised names; `cluster-run.sh` checks the bean before the first run (`JMXCHECK` line). A10 withdrawn. | A11, 2026-12-07 23:18 EST; predictions unchanged; the cluster tier restarted from B3e step 1 | uncommitted (A11) |
| 2 | cluster attempt 0 | B3a "Compile and run the client" | `hbase classpath` resolves to the shaded client and leaves out the log4j jars (`bin/hbase:313-319`). SLF4J fell back to NOP, so there was no TRACE line and no trace count (`run1/cluster-attempt0/out/P1.stderr`). | Prepend `lib/client-facing-thirdparty/log4j*.jar`, as `bin/hbase:873-877` does for its own commands. | A11, same | uncommitted (A11) |

Attempt 0 ran only P1 (`DONE failed=0`). Its files are kept in `run1/cluster-attempt0/` and are not used for the verdict. One of its 1 s
histogram samples showed 4657 live Puts at 1.4 s after start (`run1/cluster-attempt0/out/P1.puts`), the same start-up effect as in §4.2. The
frozen bands were not changed after this reading.

## 4. Run 1

**Scope:** the unit tier (12 tests) and the cluster tier runs P1, P8, P64, BIG, CTRL and U8, plus P8r8 (the A9 repeat at 8 MiB/s). **Command
logs:** `hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/run1/unit/unit-run.log`,
`hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/run1/cluster/out/cluster-run.log`. Readings summary:
`hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous/run1/cluster/out/readings.txt` (`analyze.py`).

### 4.1 Readings

**Unit tier.** h = `Put.heapSize()` = 1352 B. Surefire: `Tests run: 12, Failures: 0, Errors: 0` (`run1/unit/mvn-test.log`). Every value
below is from `run1/unit/RESULT-lines.txt`; "pred" is A3's exact value (the `capx` line).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| cap W=16384 k=1 | maxBuffered 16224 (pred 16224) < W; every batch 17576 (pred 17576) ∈ [W, W+h); 1909 batches (pred 1909) | `run1/unit/RESULT-lines.txt` |
| cap W=16384 k=64 | maxBuffered 0 (pred 0); every batch 86528 = Hcall; 388 batches (pred 388 = calls) | same |
| cap W=1 MiB k=1 | 1047800 (pred 1047800); batch 1049152 (pred); 31 (pred 31) | same |
| cap W=1 MiB k=64 | 1038336 (pred); batch 1124864 (pred) < W+Hcall; 29 (pred 29) | same |
| cap W=8 MiB k=1 | 8387808 (pred); batch 8389160 (pred); 7 (pred 7) | same |
| cap W=8 MiB k=64 | 8306688 (pred); batch 8393216 (pred); 8 (pred 8) | same |
| cap W=64 MiB k=1 | 67107872 (pred); batch 67109224 (pred); 7 (pred 7) | same |
| cap W=64 MiB k=64 | 67059200 (pred); batch 67145728 (pred); 7 (pred 7) | same |
| bigcall W=1 MiB | 1 batch of 16778320 B = Hcall = 16.0·W | same |
| control W=2^40 | maxBuffered 67109224 ≥ T; 0 batches before `flush()`; flush batch 67109224 = C·h | same |
| stalled W=1 MiB | maxBuffered 1047800 < W; 31 batches in flight, inFlightHeap 32523712 (= 31·776·1352), pendingFutures 24056, loopMs 422 (not blocked) | same |
| conf | default 2097152, set 3145728 | same |
| ENV | java 1.8.0_514, maxHeap 2051014656, PS GC, assertions on | same |

**Cluster tier.** h = 1352, serialized cell = 1038 B (`CONFIG`). Bands are from A8; n = ⌈W/h⌉. Files are under `run1/cluster/out/`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 1 MiB | P1 | `CONFIG wb=` / `DONE` | 1048576 / 794188 ok, failed 0 | `P1.stdout` |
| 1 MiB | P1 | trace count | 1023 (pred ⌊794188/776⌋ = 1023) | `P1.client.log` |
| 1 MiB | P1 | `RequestSize_max` | 840,372 B = 0.801·W ∈ [629,146, 1,049,928] | `P1.jmx` |
| 1 MiB | P1 | Pmax | 1089 Puts = 1,472,328 B ≤ 4 MiB | `P1.puts` |
| 8 MiB | P8 | `CONFIG` / `DONE` / trace | 8388608 / failed 0 / 127 (pred 127) | `P8.stdout`, `P8.client.log` |
| 8 MiB | P8 | `RequestSize_max` | 6,719,980 B = 0.801·W ∈ [5,033,165, 8,389,960] | `P8.jmx` |
| 8 MiB | P8 | **Pmax** | **13,077 Puts = 17,680,104 B > 2(W+h) = 16,779,920 B (band missed by 900,184 B, 5.4%)**, one sample at 2.6 s after the sampler started. The next-highest sample is 7897 Puts (10,676,744 B). The client's `STAT` at 1 s: issued 12410, outstanding 12410 (two full batches, neither completed); from 2 s on, outstanding 6205 | `P8.puts`, `P8.stdout` |
| 8 MiB | P8 | RS call times | `ProcessCallTime_max` 132 ms, `QueueCallTime_max` 5 ms (fill time W/rate = 500 ms) | `P8.jmx` |
| 64 MiB | P64 | `CONFIG` / `DONE` / trace | 67108864 / failed 0 / 15 (pred 15) | `P64.stdout`, `P64.client.log` |
| 64 MiB | P64 | `RequestSize_max` | 53,790,088 B = 0.802·W ∈ [40,265,318, 67,110,216] | `P64.jmx` |
| 64 MiB | P64 | Pmax | 81,589 Puts = 110,308,328 B = 1.64·W ∈ [33.5 M, 134.2 M] | `P64.puts` |
| — | P1/P8/P64 | ratios | `RequestSize_max` P8/P1 = 7.996, P64/P8 = 8.005 (frozen 8 ± 20%); Pmax P64 > P8 > P1 | `readings.txt` |
| 8 MiB, 25 000/call | BIG | trace / `RequestSize_max` / Pmax | 16 (pred ⌈536870912/33800000⌉ = 16); 27,083,580 B = 0.801·Hcall = 3.23·W ∈ [0.6·Hcall, Hcall]; 25,001 Puts = 33.8 MB ≤ 3·Hcall; failed 0 | `BIG.*` |
| 1 GiB + flush 128 MiB | CTRL | trace / `RequestSize_max` / Pmax | 0 (pred 0); 107,596,598 B ∈ [0.6·F, F+h], F = 134,218,448 (16× P8, 2× P64); 151,556 Puts = 204,903,712 B ≥ 64 MiB; failed 0 | `CTRL.*` |
| 8 MiB unpaced | U8 (informative) | trace / `RequestSize_max` / Pmax | 255 (pred 255); 6,719,979 B (= P8); 74,460 Puts = 100,669,920 B = 12.0·W ≫ 2(W+h); 2 GiB in 8.07 s, failed 0; `ProcessCallTime_max` 109 ms | `U8.*` |
| 8 MiB at 8 MiB/s | P8r8 (A9 repeat, supporting) | trace / `RequestSize_max` / Pmax | 127; 6,719,979 B; 7470 Puts = 10,099,440 B, in band. `STAT` at 2 s: outstanding 12410 (two batches) again, between histogram samples | `P8r8.*` |
| all | all | RS log | RegionTooBusy 0, CallQueueTooBig 0, responseTooSlow 0. `Large batch operation detected (greater than 5000)` once per batch of ≥ 5000 rows (P8 128, P64 16, BIG 16, CTRL 8, U8 256, P1 0) | `<run>.rs.log`, `cluster-run.log` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity:** valid. 12 of 12 tests ran and passed [observed: `run1/unit/mvn-test.log`]. The JVM is as A1 states [observed: ENV
   line]. Periodic flush 0 and maxMutations −1 are set in the constructor [observed: harness source], and every size-triggered batch is ≥ W
   [observed: `RESULT-lines.txt`].
2. **Readings:** nothing unusual. Every exact value equals A3's prediction [observed: `capx` and `cap` lines].
3. **Matched row (A4):** "**Confirmed — caps** if all 12 tests run and pass, every `cap` line matches A3's three exact values, `control`
   and `conf` hold as in B2f, and `bigcall` gives one batch of k·h." All parts hold [observed: `RESULT-lines.txt`].
4. **Excluded rows:** *Refuted*: no maxBuffered ≥ W, no batch ≥ W + Hcall, both rise with W (16224 → 67107872 at k=1), and conf
   set = 3145728. *Not confirmed*: every cap case has ≥ 7 size-triggered batches, none is < W, the control has 0 batches before
   `flush()`, and there is no exact-value mismatch. *Invalid*: it compiled and 12 tests ran [observed: same files].
5. **Observed vs. inferred:** [inferred: with the other triggers off, every batch sent before `close()`/`flush()` came from line 207–210];
   it rests on the constructor arguments (0, −1) and on the control showing 0 batches when W is not reached.
6. **Deviations and gaps:** A2's print-only lines. Real heap is not measured at this tier (named gap).
7. **Core question:** the buffer's estimated heap is capped below W and each size-triggered batch lies in [W, W + Hcall), exactly as
   traced, and both scale with W (parts 3 and 4). With no cap binding, the same workload grows the buffer to T (control). The key reaches the
   mutator (conf). **The constraint caps the buffer.** In-flight batches are not capped (stalled: 31 batches, 32.5 MB held, loop not
   blocked), as A3 c says.

**Conclusion (one line):** A4 row "Confirmed — caps", confirmed.

**Cluster tier**

1. **Validity:** valid. All daemons were up with `-Xmx2g` [observed: `cluster-run.log`]. `CONFIG wb=` equals W in every run, `DONE
   failed=0` in every run, and there was no RegionTooBusy [observed: `<run>.stdout`, `<run>.rs.log`]. The table is one region with
   `SPLIT_ENABLED => 'false'` [observed: `cluster-run.log`, describe/list_regions]. The JMX bean passed the instrument check [observed:
   `JMXCHECK` line]. The limit was reached: there are trace lines in every P/BIG run [observed: `<run>.client.log`].
2. **Readings:** one reading is outside its frozen band. The P8 Pmax sample of 13,077 Puts at 2.6 s exceeds 2(W+h) by 666 Puts
   [observed: `P8.puts`]. At that time the client reported two full batches outstanding [observed: `P8.stdout` STAT 1 s: outstanding
   12410]. From 2 s on it reported one (6205), and every later sample is ≤ 7897 Puts [observed: `P8.puts`]. RS call times stayed ≤ 132 ms,
   below the 500 ms fill time [observed: `P8.jmx`]. The repeat at 8 MiB/s again shows two batches outstanding at 2 s, but its 1 s histogram
   did not sample that moment, and its Pmax is in band [observed: `P8r8.stdout`, `P8r8.puts`]. Every other reading is in band.
3. **Matched row (A9):** the "Confirmed — caps" row needs "row 2 holds (Pmax P8 and P64 in band …)". **It fails on P8.** The "Not
   confirmed" row closest to the reading is "a Pmax band is missed while the RS call times reach the fill time (in-flight work dominates)".
   The miss is in-flight work: the extra Puts are a second, uncompleted batch [observed: STAT outstanding = 2n]. But the latency that left
   that batch uncompleted is the client's first RPC (connection and region-location set-up before the first `multi`), not an RS call time
   [inferred: RS `ProcessCallTime_max` + `QueueCallTime_max` = 137 ms < 500 ms, and the excess appears only in the first second].
   **No frozen row fits exactly.** The conclusion is downgraded to **Not confirmed**, as §5.1 requires for an unsettled part. The other
   conjuncts of the Confirmed row all hold: row 1 (request bytes 0.80·W, ratios 7.996 / 8.005, trace counts exact), CTRL, P1 and P64 Pmax.
4. **Excluded rows:** *Refuted* would need `RequestSize_max` ≥ W + Hcall (max 0.802·W), maxima flat across W (ratio 64.0), trace counts
   0, or a P64 Pmax > 2(W+h) with no RS stall (P64 Pmax = 1.64·W, in band). None holds [observed: `readings.txt`]. *Not confirmed by
   CTRL*: CTRL moved both observables far above the capped runs (107.6 MB requests, 204.9 MB Pmax). *failed > 0 / RegionTooBusy*: none.
   *Ratio miss*: none. *Invalid*: none.
5. **Observed vs. inferred:** (a) [inferred] the P8 excess is the start-up RPC latency of the first batch. It rests on STAT outstanding =
   12410 at 1 s and 6205 afterwards (observed), RS call times ≪ fill time (observed), and the same two-batch STAT at start-up in P8r8 and
   in attempt 0's P1 sample (observed). (b) [inferred] each batch is one `multi` RPC, so `RequestSize_max` is one batch: request ≈ 0.801 ×
   batch heap in every run, and per-cell serialized/heap = 1038/1352 = 0.77 plus protobuf.
6. **Deviations and gaps:** attempt 0 was discarded for instrument defects 1–2 (§3). P8r8 is the A9 repeat (supporting, not a substitute
   reading). JMX histogram windows can be lost to snapshot-and-reset. 25–31 of 33 samples per P run were non-zero, and every batch in a run
   has the same size, so the maximum is the batch size.
7. **Core question:** usage follows W. Request bytes are 0.80·W in every paced run, scale ×8 per step (7.996, 8.005), stay below W + h,
   and the disallow branch fired exactly the predicted number of times (1023 / 127 / 15). With W not binding (CTRL) the same workload sends
   16× larger requests. The client's live mutation heap rises with W (1.5 / 17.7 / 110 MB). The cap does not cover the first in-flight
   batch at start-up (P8), nor unpaced in-flight work (U8: 12·W held while each request stays 0.80·W). Both are outside B1 (A3 c), but
   the frozen P8 band did not allow for the first one.

**Conclusion (one line):** A9 "Confirmed — caps" **not met** (P8 Pmax 5.4% over band). Cluster tier: **Not confirmed**. Every other
reading matches "Confirmed — caps".

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mvn-test.log` (`Tests run: 12, Failures: 0, Errors: 0`), every `<run>.stdout` CONFIG/DONE line (failed=0, wb=W), `cluster-run.log` (status, `-Xmx2g`, `JMXCHECK`, SPLIT_ENABLED false). |
| 2. Readings | yes | Re-read `P8.puts` line 3 (`1796703699.843806479 13077`, the third sample) and `P8.stdout` STAT lines (12410 at 1 s, then 6205); `P8.jmx` max proc 132. Recomputed by `grep`/`sort` independently of `analyze.py`: the maxima match. |
| 3. Matched row | yes (unit) / **no → downgraded** (cluster) | Unit: all A4 conjuncts hold against `RESULT-lines.txt`. Cluster: the Confirmed row fails on P8 Pmax, and no Not-confirmed or Refuted row fits exactly, so the cluster tier is downgraded to Not confirmed (protocol: a part that does not hold downgrades). |
| 4. Excluded rows | yes | Every Refuted condition checked against `readings.txt` and the raw files (max `RequestSize`/W = 0.802; ratios 7.996/8.005; trace counts 1023/127/15; P64 Pmax 1.64·W). |
| 5. Observed vs. inferred | yes | The start-up explanation rests on observed STAT values in `P8.stdout` and `P8r8.stdout`. It does not change the verdict; it is the basis of the owner call. |
| 6. Deviations and gaps | yes | Attempt 0 files re-read (`cluster-attempt0/out/P1.stderr` SLF4J NOP; `P1.jmx` empty). |
| 7. Core question | yes | The steps follow the audited logic: request size follows W (row 1), disallow evidence (trace), positive control (CTRL), client heap (row 2, which fails on one start-up sample). |

### 5.2 Run 2?

**No**, decided 2026-12-07. The verdicts do not rest on an unsettled inference. The unit tier is exact. The cluster downgrade comes from a
frozen band that a second run of the same design cannot change, and its start-up sample is a matter of timing. What would settle the
cluster tier is a changed design (warm-up, or a band for two batches in flight), which is a retry (§8), not a run 2.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive**: the unit tier settles `caps`; the cluster tier is Not
confirmed, so it does not settle (tier rule 2026-12-07; weak-class rule 2026-10-29).

**Claim tested (B1):** for an `AsyncBufferedMutator`, the estimated heap of buffered mutations stays below `hbase.client.write.buffer` (W)
whenever `mutate()` returns; every size-triggered batch (and so every `multi` request) has estimated heap in [W, W + H_call); measured
buffer, batch and request sizes scale with W; with paced producers, client live mutation heap follows W. In-flight memory is not claimed
to be capped.

| Tier | Verdict (for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A4 row 1; every exact value of A3 met) | caps | run 1 + self-check | 2026-12-07 |
| Cluster | **Not confirmed** (A9 "Confirmed — caps" not met: P8 Pmax 17,680,104 B > 16,779,920 B in one start-up sample; no frozen row fits exactly) | undetermined (every request-size, count and control reading matches `caps`) | run 1 + self-check | 2026-12-07 |

**Positive control:** not required (positive estimate). It was run anyway: unit `control` (buffer grows to T, 0 batches) and cluster CTRL
(16× larger requests, Pmax 204.9 MB).

**Owner call.** Accept the P8 start-up sample as in-flight memory, which B1 and A3 c exclude. The extra Puts are a second, uncompleted
batch in the first second, before the client's first RPC finished. With that, the cluster tier is **Confirmed — caps** and the class is
**true positive**. The two readings: P8 Pmax 13,077 Puts = 17,680,104 B against the frozen 2(W+h) = 16,779,920 B (`run1/cluster/out/P8.puts`,
2.6 s; STAT outstanding 12410 at 1 s, then 6205, `P8.stdout`). The steady-state maximum is 7897 Puts = 10,676,744 B, and the A9 repeat at
8 MiB/s gives 10,099,440 B, in band (`P8r8.puts`). Read strictly, as filed, the cluster tier stays Not confirmed and the class is weak true
positive.

**Retry (redesign-playbook entry rule).** Yes: the class is weak, a better design can plausibly settle the cluster tier, and the verdict
hinged on a design defect (a frozen band that assumed at most one batch in flight without a warm-up). Attempt 2 should warm the connection
(one small put and `flush()`, waited on) before the measured window, or start the Pmax window after the first completed batch. Its band
should also count the client's outstanding futures (`STAT`), so that in-flight batches are separated from the buffer.

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):
- **No backpressure, measured.** In U8 (unpaced) the client held 74,460 live Puts = 100.7 MB = 12·W, while every request stayed
  6.72 MB = 0.80·W and the RS absorbed 2 GiB in 8 s. In the unit tier's stalled test, 31 batches (32.5 MB) were held, the buffer stayed
  < W, and `mutate()` never blocked (422 ms). `hbase.client.write.buffer` bounds each RPC, not the client's write memory. `hbase-default.xml`
  describes it as client memory.
- **One call is never split.** A `mutate(list)` of 25,000 Puts (33.8 MB of heap) went out as one 27.1 MB request against W = 8 MiB (BIG),
  and the unit bigcall gave 16·W, although the interface javadoc allows splitting (`AsyncBufferedMutator.java:64-67`).
- **Every batch of ≥ 5000 rows logs a RegionServer WARN** (`Large batch operation detected (greater than 5000) (HBASE-18023)`, threshold
  `hbase.rpc.rows.warning.threshold`). With 1 KB cells, W = 8 MiB (6205 rows) triggers it on every batch. With small cells (below about
  420 B of heap per Put), the 2 MiB default does too, so the default write buffer and the RS row-warning threshold disagree.
- **Unit bug in the periodic flush (source, not exercised):** `AsyncConnectionConfiguration.java:113` stores
  `getWriteBufferPeriodicFlushTimeoutMs()` (milliseconds) into `writeBufferPeriodicFlushTimeoutNs`, and `AsyncBufferedMutatorImpl:202`
  uses it as nanoseconds. A configured `hbase.client.write.buffer.periodicflush.timeout.ms` therefore fires about 10^6 times early. Stage
  3 noted it; the audit confirmed the lines.

**Feedback filed:** the case file's section D is filled (in `case-amended.md`, for the coordinator to file), and amendments A1–A11 are
next to the sections they change.
