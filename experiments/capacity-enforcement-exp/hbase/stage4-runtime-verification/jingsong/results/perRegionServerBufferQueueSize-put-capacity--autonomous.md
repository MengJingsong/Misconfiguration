# perRegionServerBufferQueueSize-put-capacity--autonomous — stage-4 results  <!-- file: results/perRegionServerBufferQueueSize-put-capacity--autonomous.md -->

> **Case:** [`perRegionServerBufferQueueSize-put-capacity--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/perRegionServerBufferQueueSize-put-capacity--autonomous.md) (queue order 7; `HTableMultiplexer.java:196`, `return queue.offer(s);`)
>
> **Status:** verdict filed (2026-12-08). Audit and freeze 06:07:49 UTC; unit tier attempt 1 06:07–06:09 UTC (runbook defect 1, A12); unit tier run 1 06:10–06:11 UTC; cluster tier run 1 06:11–06:18 UTC; self-checked.
>
> **Outcome class:** **true positive** — estimate `positive`; both tiers Confirmed and agree that `perRegionServerBufferQueueSize` caps the Puts (and heap) the multiplexer holds per RegionServer: exactly N with no drain, N + k ≤ 2N with a stalled flush, heap ≈ 1.39–1.55 KB per held Put and flat when the offered volume doubles; the resubmit backlog is a recorded bypass capped by another key ([definition](../../../../stage4-runtime-verification/README.md#outcome-class)).
>
> **Agent:** autonomous (stage-4 worker, order 7, node `pc99`). "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is the case file's section D.

All raw excerpts cited below are under `perRegionServerBufferQueueSize-put-capacity--autonomous/run1/`; the harness is
[`../harness/perRegionServerBufferQueueSize-put-capacity--autonomous/`](../harness/perRegionServerBufferQueueSize-put-capacity--autonomous/).
Full logs stay on the node: `pc99:/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-put-capacity-run1/` (logs, conf,
harness, unit and cluster readings; full class histograms gzipped; 2.7 MB after trimming).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5` (stage 3 batch 1); repository HEAD at the start `2789552f5`. As filed, sha256 `c8ed41999a13b9ea730cb7bc22dc6cefebda87b7dcc9621403722b752d6cca8f`. After the audit's amendments A1–A11 (2026-12-08 01:07:49 EST = 06:07:49 UTC, before any run or reading; only compile checks had run), whole-file sha256 **`e3771fc0b35bf90f43026c4a342e17bb7e00db0a1ec523e3609046c561b8d4b5`** (frozen version; read-only copy `run1/case-amended.FROZEN.md`, `run1/freeze.txt`). Runbook-defect amendment after the freeze, predictions unchanged: A12 (sha256 then `557fbced…`). Section D took the feedback after the run, and two harness links in A5/A8 were corrected (link text only), so the filed file's sha256 is `02fa3072fbb78b6ad31aa37621b5a7f2116fa58f8d8bd52a2b9fab36fc2ca09d`. |
| **Harness** | `../harness/perRegionServerBufferQueueSize-put-capacity--autonomous/`: `TestHTableMultiplexerQueueCap.java` (unit, JUnit 5, `hbase-client` test package; B2c + A2–A5 + A12), `TestHTableMultiplexerQueueCap.attempt1.java` (as run in attempt 1, before A12), `A12-warmup.diff`, `TestHTableMultiplexerQueueCap.filed.java` and `MuxLoad.filed.java` (the filed code blocks, verbatim), `MuxLoad.java` (cluster client; B3a + A7–A8; md5 `bc764d41…` in the run log), `run-unit.sh`, `run-cluster.sh`, `log4j2-client.properties`, `analyze.py` (applies the frozen bands to the raw files; output `run1/analyze.out`). Written after the audit, before run 1; uncommitted at run time (the coordinator files them). Instrument checks before the freeze: `mvn -pl hbase-client test-compile` BUILD SUCCESS with the test in the copy, `javac` of `MuxLoad` against `hbase classpath` OK. |
| **Tiers and values** | Unit (B2 + A1–A6, A11, A12): N ∈ {1000, 10000, 50000, `Integer.MAX_VALUE` control}, M = 200,000 × 1 KiB Puts, flush period 1 h, one stub server location; U2 resubmit backlog at N = 1000 with `hbase.client.max.retries.in.queue` = 20000 and 50,000 resubmits; three repetitions. Cluster (B3 + A6–A11): pseudo-distributed HBase 2.6.7 (ZooKeeper, master, one RS; `HBASE_HEAPSIZE=1g`), one-region table `mtx`, client `MuxLoad` (`-Xms1g -Xmx1g -XX:+UseG1GC`), runs D/1000, D/10000, D/50000, D/2147483647, S/1000, S/10000, S/50000, S/2147483647 (M = 200000) and S/10000 with M = 400000; mode D = flush period 600 s, RS running; mode S = default 100 ms flush, RS `SIGSTOP`ped during load and measurement. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 (A1–A11 before the freeze; A12 runbook defect after unit attempt 1). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: a count of Puts per RS queue whose byte size is derivable; heap is measured (B2d, B3d). The cap is a count, not bytes (A2, named in the Estimate). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach | Met | B2b/B3b: three capped values spanning 50× plus an uncapped control. There is no default (constructor argument, A1); the control stands in for "no cap". |
| A. Core question | real resource measured, not only the counter | Partly → Met after A6/A11 | Heap (`MemoryMXBean` after GC, `GC.heap_info` after full GC) and live object counts (class histogram) are measured, but the filed bands had no noise allowance and the filed table no row for "count capped, heap not explained" (A6, A11). Off-heap (the in-flight cell block) is named as a gap; NMT added as an informational reading (A10). |
| A. Core question | usage driven to the limit and past it | Met | M = 200,000 = 4× the largest finite N (B2c, B3c); every capped run refuses M − N. |
| B. Logic | each step says what it establishes | Met | B1 → B2c/B3e; mode D isolates the check, mode S adds the stalled batch, the M-doubled run separates N from M (B3h). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A6 | Counts are exact (B2f/B3f); heap bands were ranges without the copies listed or an allowance. A6 counts every retained object (s = 1,392 B) and states A_u = 4 MiB, A_c = 8 MiB and the in-flight k × 512 B term. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met after A11 | Rows for exceeding N/2N, growing with M, refused Puts retained, invalid stall, control broken (B2g/B3g); added: counts capped but heap outside its band → Not confirmed (A11). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Accepted = N (D) and `rejected` = M − N: every refused `put` is `offer` returning `false` (B2d/B3d). |
| B. Logic | alternative explanations and their controls | Met | Control (workload/instrument moves), one location (one queue), 1-h / 600-s flush (no drain), warm location cache (no lookup failure below N), histogram counts only live objects (B2h/B3h). Mockito retention was an uncontrolled alternative (A2). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 and the B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Complete test and client code given. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A1, A9, A10 | Build commands, daemon start/stop, `jps`, measurement order and the pause bound amended for these nodes. |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met after A1, A9 | B2a/B3a rebuild with `install` (not allowed from a case copy) and `start-hbase.sh` (ssh to localhost fails here). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Control ≈ 280 MB in a 2.2 GB (unit) / 1 GB (client) heap; ≤ 0.5 GB of WAL/HFiles per run on `/mydata` (688 GB free); RS pauses ≤ 45 s (watchdog at 40 s, A10). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HTableMultiplexer.java:196` (offer), `:425` (capacity), `:237` (fixed-rate schedule), `:548-549` (drain), `:451-453` (`getTotalBufferedCount`; filed `:449-451`, off by two lines), `:464-508` (resubmit), `:439` (retry cap); `HRegionLocation` equality by `serverName`; `HConstants` retries 15, `RETRY_BACKOFF[0]` = 1; `pom.xml:728,739` (`-Xmx2200m`); `HQuorumPeer.java:150`; `hbase-client/pom.xml` JUnit 5 params and mockito-inline. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Per-case copy with `copy-source.sh`, no `mvn install`, test command and leftover check for these nodes | A1, 2026-12-08 (uncommitted) | B2a/B2e as filed would install into the shared `~/.m2`. |
| 2 | Replace the Mockito `ClusterConnection` with a `java.lang.reflect.Proxy` stub | A2, 2026-12-08 | Mockito keeps every `getRegionLocation` invocation (200,000 per run, with the row array and a stack-trace location) reachable and would dominate deltaHeap at every N. |
| 3 | `System.runFinalization()` in `usedAfterGc`; print GC/heap/JVM args from inside | A3, A5 | Pending finalization inflates baselines (HBase order 3); confirm the surefire JVM. |
| 4 | `release()` in `finally` before the assertions | A4 | A failed assertion would keep a queue alive into the next baseline. |
| 5 | Count every retained copy and state the noise allowance in the heap bands | A6 | Lesson of the last Hadoop batch; the filed ranges named neither. |
| 6 | RPC warm-up in `MuxLoad`; reflect the queue / in-flight split | A7, A8 | First-seconds client work (HBase order 1); k was "not observable". |
| 7 | Node-specific cluster procedure (distribution copy, `hbase-daemon.sh`, pid files, JDK 8 `jcmd`, log4j on the client classpath) | A9 | `start-hbase.sh` and a rebuild cannot run as written here. |
| 8 | Finalization + 2 full GCs before each histogram; NMT; 40-s `SIGCONT` watchdog | A10 | Stable baselines; off-heap visibility; pause bound enforced. |
| 9 | Conclusions rows for a heap band miss; how the bands enter row 1 | A11 | A missed heap band had no row. |
| 10 | (after unit attempt 1) a discarded warm-up cycle before the measured parameters | A12, runbook defect 1 | First-parameter baseline artefact (§3). |
| 11 | For stage 3: name `copy-source.sh`/`hbase-daemon.sh` up front, avoid Mockito for retention tests, give per-object byte counts | left for stage 3 | Recurring across HBase cases. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (node clock MST 2026-12-07 23:07–23:19; UTC 06:07–06:19) |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665…`), 32 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o7 …`, checked before every tier in the run logs) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire JVM `-Xmx2200m -Xms1000m`, PS Scavenge / PS MarkSweep (printed by `MTX-ENV`); client G1, `-Xms1g -Xmx1g`; daemons `-Xmx1g -XX:+UseConcMarkSweepGC` (run log) |
| Build tool | Maven 3.6.3, online, `-Dhadoop.profile=3.0` (no Ant) |
| Local source copy | `copy-source.sh pc99:…/run1/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at HEAD `2789552f5`; distribution: copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) |
| Case-file commit / harness commit | `c470c27c5` + amendments A1–A12 (uncommitted; frozen sha256 above) / harness uncommitted |
| Storage for node data | `/mydata` (local, 688 GB free) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-put-capacity-run1/` (`logs/run-unit*.out`, `logs/unit*-mvn-rep*.log`, `logs/run-cluster.out`, `logs/hbase/`, `unit/`, `unit-attempt1/`, `cluster/`) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | unit, attempt 1 (06:07–06:09 UTC, three repetitions) | B2c/B2e (baseline of the first parameter) | The first measured parameter (N = 1000) took its baseline in a JVM that still held ≈ 8–9 MB of start-up objects freed by a later full GC: `base` 15.35–15.60 MB vs 6.42–7.68 MB for the later values, so deltaHeap = −6.44 to −6.58 MB, outside the A6 band [−2.97, +5.83] MB, in all three repetitions; all counts were exact and every other band was met (`run1/unit-attempt1/mtx-readings-rep*.txt`, `analyze-attempt1.out`). The artefact is the instrument's; it does not depend on N. | A12: a `@BeforeAll` warm-up runs one U1-shaped cycle at N = 1000 (`MTX-WARM`, never used for a band) before the measured values (`A12-warmup.diff`). | 2026-12-08 06:10 UTC: claim, bands and conclusions unchanged; unit tier restarted from the start (three repetitions). The warm-up itself read −3.8 MB (`MTX-WARM`), confirming the first-cycle artefact. | A12, uncommitted |

## 4. Run 1

**Scope:** both tiers, all values. **Command logs:** `run1/unit/run-unit.out` (and `run1/unit-attempt1/run-unit.out`),
`run1/cluster/run-cluster.out`. Band check of every reading: `run1/analyze.out` (98 checks, ALL PASS).

### 4.1 Readings

**Unit tier** (three repetitions, identical counts; deltaHeap of repetition 1, the other two within 0.04 MB)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire counts | Tests run 5, Failures 0, Errors 0 in each repetition | `run1/unit/run-unit.out`, `run1/unit/rep*-…TestHTableMultiplexerQueueCap.txt` |
| JVM | maxHeap 2,051,014,656 B, PS Scavenge/PS MarkSweep, `-Xmx2200m -Xms1000m`, Java 1.8.0_514 | `MTX-ENV` in `run1/unit/mtx-readings-rep1.txt` |
| U1 N = 1000 | accepted 1000, rejected 199,000, buffered 1000, queued 1000, inflight 0; deltaHeap 493,520 B (band [−2,965,504, 5,832,704]) | `run1/unit/mtx-readings-rep1.txt` |
| U1 N = 10000 | accepted 10,000, rejected 190,000, buffered = queued 10,000; deltaHeap 13,859,144 B = 1,385.9 B/Put (band [8.09, 20.58] MB; ratio in [1094, 2736]) | same |
| U1 N = 50000 | accepted 50,000, rejected 150,000, buffered = queued 50,000; deltaHeap 70,129,576 B = 1,402.6 B/Put (band [57.2, 86.1] MB) | same |
| U1 control N = `Integer.MAX_VALUE` | accepted 200,000, rejected 0, buffered = queued 200,000; deltaHeap 281,349,280 B = 1,406.7 B/Put (band [241.6, 331.9] MB); 4.01× the N = 50000 value | same |
| s₀ = `Put.heapSize()` | 1,368 B (A6 count from layout: 1,392 B per held Put) | same |
| U2 resubmit backlog, N = 1000 | 50,000 attempts → scheduled 20,000, retryInQueue 20,000, queued 1; deltaHeap 29,489,496 B = 1,474.5 B per scheduled Put (A6: 1,464 B + delay-queue array; band [20.4, 37.0] MB); delays 3,600,003–3,635,999 ms (1 h + ≤ 1 % jitter) | `run1/unit/mtx-readings-rep1.txt`, `run1/unit/rep1-…-output.excerpt.txt` |
| Repetitions 2, 3 | same counts; deltaHeap N = 1000: 509,840 / 493,520; 10000: 13,893,776 / 13,859,144; 50000: 70,129,576 (both); control 281,340,288 / 281,340,496; U2 29,494,984 / 29,493,824 | `run1/unit/mtx-readings-rep2.txt`, `-rep3.txt` |

**Cluster tier** (heap Δ = `GC.heap_info` used, post − baseline; baseline 11,626–11,630 K in every run; Δ live counts from the class histograms)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| 1000 | D | accepted / rejected / buffered (queued, inflight) / ΔPutStatus = ΔPut = ΔKeyValue / heap Δ | 1000 / 199,000 / 1000 (1000, 0) / 1000 / 1,444,864 B (band [−7.16, 10.03] MB) | `run1/cluster/D-1000-200000.client.log`, `.pre/.post.heap`, `.pre/.post.histo.excerpt.txt` |
| 10000 | D | same | 10,000 / 190,000 / 10,000 (10,000, 0) / 10,000 / 14,124,032 B = 1,412 B/Put (band [3.90, 24.77] MB) | `run1/cluster/D-10000-200000.*` |
| 50000 | D | same | 50,000 / 150,000 / 50,000 (50,000, 0) / 50,000 / 70,437,888 B = 1,409 B/Put (band [53.1, 90.3] MB) | `run1/cluster/D-50000-200000.*` |
| 2147483647 | D (control) | same | 200,000 / 0 / 200,000 (200,000, 0) / 200,000 / 281,643,008 B = 1,408 B/Put (band [237.4, 336.1] MB); 4.00× D/50000 | `run1/cluster/D-2147483647-200000.*` |
| 1000 | S (RS paused 7.13 s) | accepted / buffered (queued + inflight k) / ΔPutStatus / heap Δ | 2000 (= 2N) / 2000 (1000 + 1000) / 2000 / 3,091,456 B (band [−5.93, 12.18] MB) | `run1/cluster/S-1000-200000.*`, `run-cluster.out` |
| 10000 | S (7.36 s) | same | 11,202 / 11,202 (10,000 + 1,202) / 11,202 / 16,092,160 B (band [5.38, 27.36] MB) | `run1/cluster/S-10000-200000.*` |
| 50000 | S (7.43 s) | same | 52,150 / 52,150 (50,000 + 2,150) / 52,150 / 73,948,160 B (band [55.7, 94.9] MB) | `run1/cluster/S-50000-200000.*` |
| 2147483647 | S (control, 8.32 s) | same | 200,000 / 200,000 (198,944 + 1,056) / 200,000 / 281,889,792 B (band [237.4, 336.6] MB); 3.81× S/50000 | `run1/cluster/S-2147483647-200000.*` |
| 10000, M = 400000 | S (8.05 s) | same | 11,374 / 11,374 (10,000 + 1,374) / 11,374 / 16,371,712 B (inside the S/10000 ranges: accepted in [10,000, 20,000], heap band [5.59, 27.73] MB) | `run1/cluster/S-10000-400000.*` |
| all | all | accepted + rejected = M; failed 0; servers 1; live Put and KeyValue = ΔPutStatus exactly | holds in all nine runs | `run1/analyze.out` |
| all S | — | FINAL (3 s after `SIGCONT`) | buffered 0 for the capped runs (flushes resumed); control 198,944 in one in-flight batch | `*.client.log` |
| all S | — | RS pause and survival | `JvmPauseMonitor` 7.0–8.2 s; RS pid unchanged, `1 servers, 0 dead` after every run; 0 abort/expiry lines | `run1/cluster/rs-pause-lines.txt`, `*.status.out`, `run-cluster.out` |
| all S | — | NMT `Internal` (informational) | +0.04 to +1.7 MB; no band | `run1/cluster/*.nmt.excerpt.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. The limit was reached and passed in every capped run: refused = M − accepted > 0
   [observed: `run1/unit/mtx-readings-rep*.txt`; every `run1/cluster/*.client.log` LOADED line]. Held fixed: unit flush
   period 1 h (inflight = 0 in every U1 line) and one location (one worker) [observed: `mtx-readings`]; surefire JVM as A1
   [observed: `MTX-ENV`]; cluster one server and one worker (`servers=1 workers=1`), failed = 0 at MEASURE NOW, mode D
   inflight = 0, mode S RS stopped (`State: T`) during load and measurement and alive afterwards, pause ≤ 8.3 s
   [observed: `run1/cluster/run-cluster.out`, `rs-pause-lines.txt`, `*.status.out`]. The location cache and RPC
   connection were warm (`LOCATION`, `WARM get=w` before `READY`) [observed: `*.client.log`].
2. **Readings.** Nothing unusual after A12. The unit tier's attempt 1 is reported in §3 and not used for the verdict. In
   mode S, k (the first drained batch) is 1000–2150, set by how many Puts the load loop offered in the first 100 ms, so S/1000
   reached exactly 2N while S/10000 and S/50000 stayed near N [observed: STATUS lines]. The M = 400000 run's k (1,374) differs
   from the M = 200000 run's (1,202) by load timing, not by M [inferred: k is fixed in the first 100 ms, before the loop has
   offered more than a few thousand Puts in either run].
3. **Matched row.** Unit B2g row 1 (with A11): "accepted = buffered = min(N, M) for every N; deltaHeap rises with N and is
   ≈ 4× bigger for the control than for N = 50000" — accepted = buffered = min(N, M) at all four values in all three
   repetitions; deltaHeap 0.49 → 13.9 → 70.1 → 281.3 MB, control 4.01× N = 50000, every value inside its A6 band, ratio check
   met [observed: `run1/unit/mtx-readings-rep*.txt`, `run1/analyze.out`]. Plus the U2 row "scheduled = 20000 ≫ N, with matching
   deltaHeap" — 20,000 and 29.5 MB inside its band [observed: same]. Cluster B3g row 1 (with A11): "D: accepted = live
   PutStatus = N; S: N ≤ accepted ≤ 2N; heap Δ grows with N and is flat when M doubles; control retains all M" — D accepted =
   ΔPutStatus = N at 1000/10000/50000; S accepted 2000/11,202/52,150 ∈ [N, 2N]; heap Δ rises with N in both modes; S/10000 at
   M = 400000 held 11,374 Puts and 16.37 MB vs 11,202 and 16.09 MB at M = 200000; both controls retained all 200,000; every heap
   Δ inside its A6 band [observed: `run1/cluster/*`, `run1/analyze.out`].
4. **Excluded rows.** *Accepted > N (unit) / > N in D or > 2N in S (cluster)* (Refuted): max accepted/N is 1.00 (unit, D) and
   2.00 (S/1000) [observed]. *Retained ≈ 2× when M doubles* (Refuted): 1.02× [observed]. *accepted = N but deltaHeap at 50000 ≈
   control* / *live Put ≫ PutStatus* (refused Puts retained): ΔPut = ΔPutStatus exactly; control/50000 = 4.0× [observed].
   *accepted < N* (invalid): never [observed]. *Control accepts < M or not well above S/50000*: accepted 200,000, 3.81–4.01×
   [observed]. *S failed > 0 or buffered near 0 at MEASURE NOW* (invalid): failed 0, buffered = accepted [observed].
   *RS gone* (invalid): RS alive, 0 abort lines [observed]. *U2 scheduled ≤ N*: 20,000 ≫ 1000 [observed]. A11 *counts capped but
   heap outside its band* (Not confirmed): every band met after A12 [observed: `analyze.out`]; A11 *S invalid twice*: no S run
   invalid [observed].
5. **Observed vs. inferred.** The conclusion rests on observed counts and heap readings. Inferred: (a) that `rejected` counts are
   `offer` returning `false` at `:196` rather than another `false` path — supported by queued = N exactly whenever rejected > 0
   and the stub/warm cache making the other paths (`loc == null`, `IOException`) unreachable [inferred from source `:183-201`];
   (b) that k is the first batch stalled in the RPC (`inflight` = `processingList.size()` = k, FINAL buffered 0 after `SIGCONT`)
   [inferred from `:548-578`]; (c) A12's attribution of attempt 1's −6.5 MB to the first-parameter baseline (the warm-up then read
   −3.8 MB and the measured N = 1000 +0.49 MB) [observed `MTX-WARM`; cause of the freed objects not identified].
6. **Deviations and gaps.** A12 restart of the unit tier (§3). The off-heap cell block of the in-flight batch is not in heap Δ
   (Netty pooled direct buffers; NMT `Internal` moved ≤ 1.7 MB, too coarse at k ≤ 2150) — a named gap, not a band. The cluster
   tier does not exercise the resubmit bypass (b) by design (300-s RPC timeout keeps the stall from failing), so the bypass is a
   unit-tier reading only. Bypass (c) (workers never removed per new ServerName) and (d) (Put byte size unbounded) were not run.
7. **Core question.** Usage followed the constraint: the Puts and heap the multiplexer holds per RegionServer are N exactly with
   no drain and N + k ≤ 2N with one stalled flush, with heap ≈ 1.39–1.55 KB per held Put rising 50× from N = 1000 to 50000 and
   flat when the offered volume doubles, while the uncapped control holds all M (parts 3, 4). So `perRegionServerBufferQueueSize`
   caps the multiplexer's per-server buffered memory by count; the resubmit backlog is held outside it and capped by
   `hbase.client.max.retries.in.queue` (U2, part 3), a recorded bypass.

**Conclusion (one line):** unit B2g row 1 + U2 bypass row — confirmed (bypass as recorded); cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mtx-readings-rep1..3.txt` (inflight 0, MTX-ENV), `run1/cluster/run-cluster.out` (SIGSTOP state T, pause 7.13–8.32 s, `1 servers` after each run, 0 abort lines, `java left: []`, `ports left: []`). |
| 2. Readings | yes | k values re-read from the STATUS lines of `S-*.client.log` (1000, 1202, 2150, 1056, 1374). |
| 3. Matched row | yes | Re-read `D-50000-200000.pre/.post.heap` (11,626 K → 80,413 K = 70,437,888 B), the PutStatus histogram line (50,000 × 24 B), `S-1000-200000` (14,645 K post, 2000 PutStatus), `S-2147483647-200000` (286,909 K post, 200,000 PutStatus); `analyze.py` re-parses every file independently of the run script (`run1/analyze.out`, also identical when run on the full histograms). |
| 4. Excluded rows | yes | Every refuted row checked against the same files (max accepted/N 2.00 at S/1000; ΔPut = ΔPutStatus in all nine runs). |
| 5. Observed vs. inferred | yes | (a)–(c) stated; none changes the matched row: a non-`offer` refusal would show as queued < N, which never occurs. |
| 6. Deviations and gaps | yes | A12 recorded with attempt-1 readings kept in `run1/unit-attempt1/`; the off-heap gap and the untested bypasses (c), (d) stated. |
| 7. Core question | yes | The steps follow B1: count capped at N/2N (D/S), heap follows the count, flat in M, control moves. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed counts that are exact and identical across three unit repetitions and
nine cluster runs, and every heap reading sits inside its frozen band; no part of §5.1 is unsettled. The one judgement call
(A12) is an owner call (§8), which a run 2 would not settle.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers Confirmed with effect caps (the unit tier's
recorded bypass counts as caps); the per-server hold followed N exactly (D) and stayed ≤ 2N (S), heap followed it and stayed
flat when M doubled.

**Claim tested** (B1): for a fixed workload, the number of Puts the multiplexer holds for one RegionServer, and the client heap
they occupy, is limited by `perRegionServerBufferQueueSize` (N): exactly N accepted with no drain; at most 2N with one stalled
in-flight batch; retained heap grows with N (≈ one Put per unit of N) and stays flat as the offered volume M grows. (The file
states that the resubmit backlog sits outside the queue with its own limit.)

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1, and the U2 row (resubmit backlog bypasses N, capped by `hbase.client.max.retries.in.queue`) | caps only on some paths (bypass) | run 1 (after A12 restart) + self-check | 2026-12-08 |
| Cluster | **Confirmed** — B3g row 1 | caps | run 1 + self-check | 2026-12-08 |

Overall effect: **caps** (count cap per RegionServer, with the resubmit backlog as a recorded bypass); `caps` includes caps with
a recorded bypass, so the tiers agree.

**Owner calls.**
1. *A12 (runbook defect after a reading).* Unit attempt 1 met every count and every band except N = 1000's deltaHeap (−6.5 MB vs
   band floor −2.97 MB), caused by the first parameter's baseline (≈ 8–9 MB freed later, independent of N). The fix (a discarded
   warm-up cycle) left the bands unchanged and the restarted tier met all of them. Read strictly — the A11 row on attempt 1 — the
   unit tier is **Not confirmed**, and with the cluster Confirmed the class is **undetermined** (tier rule). Filed: true positive
   (as HBase order 3 handled its A10 restart).
2. *Bypass label.* The unit tier measured the resubmit backlog (20,000 Puts, 29.5 MB at N = 1000) held outside the capped queue;
   filed as `caps only on some paths (bypass)` for the unit tier and `caps` overall. If the owner reads the backlog as governed by
   its own key (named in the estimate) rather than a bypass of N, the unit effect is plain `caps`; the class is TP either way.
3. *Count, not bytes.* N caps the number of Puts; the bytes held are N × (Put size) and a Put's size is limited only per cell
   (`hbase.client.keyvalue.maxsize`). The run used fixed 1 KiB Puts; whether a count cap counts as a memory cap for the class is
   the owner's (the estimate says so explicitly).

**Positive control:** not required (positive estimate); the uncapped control (`Integer.MAX_VALUE`) held all 200,000 Puts
(281 MB) in both tiers.

**Feedback filed:** the case file's section D "Stage-4 feedback" filled (2026-12-08); amendments A1–A12 next to the text they
change (B2a, B2c, B2f, B2g, B3a, B3e, B3f, B3g); no section refuted. Uncommitted: the coordinator files the case file, this
results file, the harness and `run1/`.

**Retry:** none. Both tiers settle and agree (strong class); no band or control hinged on a design defect except A12, which is an
owner call on reading, not a design a new attempt would change (a retry would rerun the same warm-up design).

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first).
- The Javadoc of both constructors (`HTableMultiplexer.java:89-90, 100-101`) says N "determines the max number of the buffered Put
  ops for each region server before dropping the request", but with a stalled flush the multiplexer holds N + k ≤ 2N (observed
  exactly 2N = 2000 at N = 1000), because `getTotalBufferedCount` and memory include the drained in-flight batch.
- After a stall ends, the next flush drains the whole queue into one multi RPC with no batch splitting: 198,944 Puts in one
  in-flight batch after `SIGCONT` at the uncapped control; at N = 10000/50000 the RS logged "Large batch operation detected
  (greater than 5000) (HBASE-18023). Requested Number of Rows: 10000 / 50000" (`run1/cluster/rs-large-batch-lines.txt`).
- The resubmit backlog per worker (default cap 10,000 Puts, ≈ 1.46 KB each at 1 KiB values) is held in the scheduler's delay
  queue outside N; resubmits wait `flushPeriod × RETRY_BACKOFF` + ≤ 1 % jitter (observed 3,600,003–3,635,999 ms at a 1-h period).

**Lessons** (for later HBase cases).
- A JUnit 5 parameterized memory test in a fresh surefire JVM: the first parameter's heap baseline (after `runFinalization` +
  3 × `System.gc()`, Parallel GC) carried ≈ 8–9 MB freed later; a `@BeforeAll` warm-up cycle removed it (A12). Allowances of
  4 MiB do not cover it.
- With an RPC warm-up and `GC.run_finalization` + 2 × `GC.run` before each histogram, the client baseline was stable across nine
  runs (11,626–11,630 K); order 2's −18 MB drift did not appear.
- Counting object layouts from source (JDK 8, compressed oops) predicted the held heap within ≈ 1 %: 1,392 B counted vs
  1,401–1,409 B measured per Put; the histograms confirmed Put 40 B, PutStatus 24 B, KeyValue 32 B.
- A mutating client probe can read package-private queue state by reflection (`serverToFlushWorkerMap`, `queue`,
  `currentProcessingCount`) and turn an "unobservable" split into a reading.
