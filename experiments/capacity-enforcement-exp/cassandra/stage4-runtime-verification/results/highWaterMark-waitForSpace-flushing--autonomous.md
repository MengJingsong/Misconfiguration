# highWaterMark-waitForSpace-flushing--autonomous — stage-4 results  <!-- file: results/highWaterMark-waitForSpace-flushing--autonomous.md -->

> **Case:** [`highWaterMark-waitForSpace-flushing--autonomous`](../../stage3-ai-deep-read/cases/highWaterMark-waitForSpace-flushing--autonomous.md) (Cassandra extension set, order 180)
>
> **Status:** verdict filed (run 1 + self-check, no run 2) — 2026-11-29
>
> **Outcome class:** true positive — unit Confirmed (caps), cluster Confirmed (caps)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the case file's feedback section is section D.

**Location note.** Written outside the repository (`~/writeup-ext/out/o180/results.md`) by the stage-4 agent of 2026-11-29; harness in `~/writeup-ext/out/o180/harness/`, run excerpts in `~/writeup-ext/out/o180/run1/`, amended case file in `~/writeup-ext/out/o180/case-amended.md`. Nothing was committed.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `fbf13e8c0` (HEAD `bd3b62711` at the start). sha256 **before** the audit, recorded before any reading (2026-11-29 21:25 EST): `63e26f19cac59b15704232978270752a77d57af92d39206377d58a67609f5f40`. sha256 **after** the audit's amendments (frozen version, before run 1): `b306ee2f784760549cf0133b481c75345dbb6b5aa1c265433755b97392f25063`. After the unit-tier runbook-defect fix (§3 #1, B2e step 3 only): `7f6b68f7a6f9b3e1265e7647eef372f8ec197158c058b2c32eb2b0e11a043afd` (the unit tier's readings). After the cluster-tier runbook-defect fix (§3 #2, B3e step 5 only): `3554d03abbb11d504862b8cf37180902b5ca8c85e6187f850646c74e7dc6748e` (the cluster tier's readings). B2f/B2g/B3f/B3g are identical in all four versions. With section D filled at the end, the file's sha256 is given in §8 (the value for `_INDEX.md`). |
| **Harness** | `~/writeup-ext/out/o180/harness/` (not committed; to go under `cassandra/stage4-runtime-verification/harness/highWaterMark-waitForSpace-flushing--autonomous/` on commit): `S4WaterMarkCapTest.java` (unit test, B2e), `run-unit.sh`, `parse-unit.py`; `patch-b3a.py` (the B3a patch, verbatim), `setup-cluster.sh`, `run-knob.sh` (B3e, one knob per call), `S4JmxSampler.java` (JMX sampler, B3d amendment), `analyze-knob.py`. |
| **Tiers and values** | Unit: W1–W6 and C of B2b (64 MiB offered each), 3 repeats. Cluster: K0, K1, K2, C, K0 of B3b on two nodes (127.0.0.1/127.0.0.2) on one host. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: in-flight bytes `flushing − flushed` and the networking-pool off-heap bytes they pin. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b six mark settings incl. the default W2 + control; B3b K0 (default), K1, K2 + control. The knob is not operator-settable (A1), so the unit tier sets the channel option and the cluster tier patches a `-D` property (B3a) — stated and justified. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B2d/B3d measure both the operand and `BufferPool` `UsedSize` (real pooled off-heap), plus JDK direct `MemoryUsed`; kernel socket buffers named as unobservable (B2d, B3d). |
| A. Core question | usage driven to the limit and past it | Met | B2c: 64 MiB offered, 4× the largest finite P; B3c: ~144 MiB offered during a 6 s stall vs largest P 32 MiB. |
| B. Logic | each step says what it establishes | Met | B2h/B3h tie each control to what it rules out. |
| B. Logic | prediction in numbers or clear relation | Met | B2f exact P per row (`P ≤ peak ≤ P + 8 KiB`), pool `P ± 128 KiB`; B3f numeric per knob. |
| B. Logic | every plausible outcome has a row | Partly | B2g/B3g cover exceeds-limit, flat-across-knob, counter-capped-but-memory-grows, limit-never-reached (C stays small). B3f/B3g silently assume one stream in flight; with parallel file transfers the node-wide rise is N × P and no row covers it — fixed by amendment 1 (pin parallel transfers to 1). |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | Both tiers require the writer parked in `parkUntilFlushed` (B2f, B3f K0/K2) together with the plateau following the marks. |
| B. Logic | alternative explanations and their controls | Met | Kernel buffers (small `SO_*BUF`, W3–W5 must differ), producer stop (parked-writer check), drift (K0 twice), steady pool use (baseline). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + the B2b/B3b tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly | B3d names the writer thread `Stream-Out` (actual: `NettyStreaming-Outbound-*`, `StreamingMultiplexedChannel.java:134`) — amendment 2. B2e step 3 names the XML report for system-out (found wrong at run time, §3 #1). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met | All given; B2e stop rule (parked + no progress 500 ms, 60 s timeout). |
| D. Runnable | harness and prerequisites exist or are listed | Met | Test elements fully listed in B2e; patch given verbatim in B3a; environment per `environment.md` (JDK 11.0.33, Ant 1.10.12 present on pc82). |
| D. Runnable | workload arithmetic reaches the limit | Partly | Unit: yes. Cluster: offered 144 MiB ≫ 32 MiB, direct memory 2 GiB, disk ~1 GiB/node vs 657 GiB free. But B3d's 1 s sampling with `nodetool sjk` is not achievable (each call starts a JVM, `environment.md` §4) — amendment 3 (same MBeans via a JMX sampler). |
| D. Runnable | load-bearing citations spot-checked | Met | Checked against `systems/cassandra/source` (md5 of the two `net/` files equal to the run copy): `AsyncChannelOutputPlus.java:134-141` (`waitForSpace`, `flushing +=` at :141), `:156` check, `:167-177` park, `:184-191` release; `AsyncStreamingOutputPlus.java:60-68` (marks from the channel), `:91` doFlush `(0, MAX)`, `:123-125` limiter → `beginFlush` → `bufferPool.get`; `BufferPool.java:282-285` `usedSizeInBytes = memoryInUse + overflow`; no `WRITE_BUFFER_WATER_MARK` in `net/` (only `PipelineConfigurator.java:139`); Netty 4.1.130.Final (`.build/parent-pom-template.xml:749`); `CassandraCompressedStreamWriter.java:43,89` (64 KiB, `writeToChannel`). Extra: `CassandraStreamWriter` (uncompressed tables) also uses `writeToChannel` with 64 KiB blocks (`:50`, `:85` of the method), so either writer exercises the path. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Pass `-Dcassandra.streaming.session.parallelTransfers=1` to both nodes in every cluster run. | Applied, dated amendment 2026-11-29 in B3b (case-amended.md) | `StreamingMultiplexedChannel.java:94-98,133-134` allows `getAvailableProcessors()` (40) concurrent file transfers, each with its own `AsyncStreamingOutputPlus`; B3f's `UsedSize` ranges assume one. Needed for an unambiguous run; claim, B3f and B3g unchanged; reason does not depend on any reading. |
| 2 | Writer thread name and dump tool. | Applied (B3d) | Thread is `NettyStreaming-Outbound-*`; `jcmd <pid> Thread.print` used. |
| 3 | Sample `UsedSize`/`OverflowSize`/direct `MemoryUsed` with one JMX client at 500 ms instead of `nodetool sjk` per sample. | Applied (B3d) | `sjk` cannot meet 1 s; observable unchanged. |
| 4 | Local copy and `$WORK` per `environment.md`. | Applied (B2a) | `cp -a /mydata/s4/cassandra-base /mydata/jingsong-cass-s4/o180/src`. |
| 5 | B3g has no row for "per-stream peak bounded but N parallel streams sum past P" (the scope note). | Left for stage 3 | Avoided here by #1; a design that keeps parallel transfers would need that row. |
| 6 | B2f's pool tolerance (`P ± 128 KiB`) would hide the 8 KiB staging buffer; state it as `P + 8 KiB` exactly. | Left for stage 3 | Not needed for a valid run. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (EST evening; node clock MST) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, **x86_64**, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK 11.0.33 (2026-10-20) |
| Ant | 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` (cassandra-5.0.9 built copy from repo `systems/cassandra/source/`; md5 of `AsyncChannelOutputPlus.java`/`AsyncStreamingOutputPlus.java` equal to the repo at `bd3b62711`) → `/mydata/jingsong-cass-s4/o180/src` |
| Case-file commit / harness commit | `fbf13e8c0` (+ uncommitted amendments in case-amended.md) / harness not committed |
| Storage for node data | `/mydata` (local LVM, 753 GB, 657 GB free) |
| Full logs | `pc82:/mydata/jingsong-cass-s4/o180/logs/` (unit, unit2, cluster/<knob>/) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | 1, unit | B2e step 3 | `TEST-…S4WaterMarkCapTest.xml` has no system-out in this build; the test's stdout goes, one printf fragment per log line, into the cumulative `build/test/logs/_jdk11/TEST-org.apache.cassandra.net.S4WaterMarkCapTest.log`. | Collect from that log (copied per repeat, parsed by `parse-unit.py`, which rejoins the fragments; the log is cumulative so run k is lines 7k−6..7k). Dated amendment in B2e step 3. B2f/B2g unchanged. | Unit tier restarted from its beginning, 2026-11-29 (all 3 repeats re-run; the first attempt's 3 repeats also passed all asserts and are runs 1–3 of the cumulative log). | not committed (case-amended.md) |
| 2 | 1, cluster | B3e step 5 → the second run's step 3 | The second `nodetool rebuild -ks s4 datacenter1` (run K1 of the first attempt) aborted at once: "Discovered existing bootstrap data and cassandra.reset_bootstrap_progress is not configured; aborting bootstrap" (`RangeStreamer.java:738-749`), because the first rebuild recorded its ranges as available. Evidence: `run1/cluster/aborted/attempt1-K1-rebuild.out`. | Pass `-Dcassandra.reset_bootstrap_progress=true` with the B3b properties to both nodes in every run (`RangeStreamer.java:707-711` then clears the recorded ranges and streams all again). Dated amendment after B3e step 5. B3f/B3g unchanged. | Cluster tier restarted from its beginning, 2026-11-29: both nodes' data and logs wiped, data reloaded in the new K0 (the first attempt's K0 readings, `run1/cluster/attempt1-K0/`, are not used; they were the same: max `peakInFlight` 65809, rise 0.13 MiB). | not committed (case-amended.md) |

Not runbook defects (harness only, no step of the runbook changed): in the restarted chain the K1 start check found JMX ports 7199/7299 still listening 0 s after K0's stop, because the harness's stop loop matched the daemon in a truncated `ps` line and returned before the JVMs had exited; K1 aborted before any node started (`run1/cluster/aborted/restart-K1-portcheck-run.log`). The stop routine was changed to wait on the PIDs and on the ports, and K1, K2, C, K0b were run in order.

## 4. Run 1

**Scope:** unit tier W1–W6 + C, three repeats (after the §3 #1 restart); cluster tier K0, K1, K2, C, K0b (after the §3 #2 restart). **Command logs:** `run1/unit/run-unit.log`, `run1/cluster/<knob>/run-log-noxtrace.txt` (full xtrace logs on the node, `logs/cluster/<knob>/run.log`).

### 4.1 Readings

**Unit tier** (bytes; identical in all three repeats; `run1/unit/unit-results.txt`, lines rebuilt from the test log by `parse-unit.py`; JUnit 7/7 passed each repeat, `run1/unit/testsome-summary.txt`)

| Row | low / high / b | Predicted P | `peakInflight` | `peakPoolDelta` | Writer parked at plateau | Writes done |
|---|---|---|---|---|---|---|
| W1 | 8 KiB / 16 KiB / 64 KiB | 65 536 | 65 536 | 73 728 (= P + 8 KiB) | yes | 1 |
| W2 (default) | 32 KiB / 64 KiB / 64 KiB | 65 536 | 65 536 | 73 728 | yes | 1 |
| W3 | 256 KiB / 512 KiB / 64 KiB | 524 288 | 524 288 | 532 480 | yes | 8 |
| W4 | 1 MiB / 2 MiB / 64 KiB | 2 097 152 | 2 097 152 | 2 105 344 | yes | 32 |
| W5 | 4 MiB / 16 MiB / 64 KiB | 16 777 216 | 16 777 216 | 16 785 408 | yes | 256 |
| W6 | 96 KiB / 104 KiB / 16 KiB | 114 688 (112 KiB) | 114 688 | 122 880 | yes | 7 |
| C | 0 / 2^31−1 / 64 KiB | — (≥ 63 MiB) | 67 108 864 (64 MiB) | 67 117 056 | never (`everParked=false`), finished 1024/1024 | 1024 |

**Cluster tier** (node 1 = sender; `run1/cluster/summary.txt` from `analyze-knob.py` over each knob's `markers.txt`, `sampler.txt`, `s4-lines.txt`; thread state from `threads-t4-excerpt.txt`; baseline `UsedSize` = 0 in every run)

| Knob | low / high | Max `peakInFlight` (S4 line) | `UsedSize` max in stall [stop, cont] = rise | `OverflowSize` max | Writer at t = 4 s | Predicted (B3f) |
|---|---|---|---|---|---|---|
| K0 | 32 768 / 65 536 (unset) | 65 809 (64.3 KiB) | 139 264 (0.13 MiB) | 0 | `WAITING` in `parkUntilFlushed` | 64 KiB (≤ 72 KiB); rise < 4 MiB; parked |
| K1 | 1 MiB / 4 MiB | 4 145 967 (3.95 MiB) | 2 629 632 (2.51 MiB); 4 136 960 at the peak (S4 `poolUsedAtPeak`) | 0 | parked | ≤ 4 MiB (+ 8 KiB); rise ≤ 8 MiB |
| K2 | 8 MiB / 32 MiB | 33 496 781 (31.95 MiB) | 33 431 552 (31.88 MiB) | 0 | parked | ≤ 32 MiB (+ 8 KiB); rise 28–40 MiB; parked |
| C | 0 / 2^31−1 | 142 410 676 (135.8 MiB) | 133 585 645 (127.4 MiB) | 67 188 949 (64.1 MiB, > 0) | `TIMED_WAITING` in `StreamManager$StreamRateLimiter.acquire`, not parked | ≥ 100 MiB (~134–144); rise ≥ 100 MiB; Overflow > 0 likely; not parked |
| K0b | as K0 | 65 809 | 139 264 (0.13 MiB) | 0 | parked | repeats K0 |

Exact-P check with the observed chunk size: the stress table is uncompressed (`compression = {'enabled': 'false'}`, `run1/cluster/K0/schema.txt`), so the sender is `CassandraStreamWriter` + `StreamCompressionSerializer` (frame in every thread dump) and each chunk is b = 65 809 B (a 64 KiB block after LZ4 stream framing), not 65 536. B1's formula with b = 65 809 gives K0 `65 809`, K1 `63 × 65 809 = 4 145 967`, K2 `509 × 65 809 = 33 496 781` — equal to the readings to the byte.

### 4.2 Conclusion and logic

1. **Validity.** Unit: limit reached and passed — 64 MiB offered per row, each finite row parked at its plateau with no progress for 500 ms [observed: `unit-results.txt`, `writerParked yes`, writes = P/b]; the stall was effective (C put all 64 MiB in flight) [observed: same, C row]. Cluster: the patch was live (S4 lines carry the `-D` marks: `low=1048576 high=4194304` etc.) [observed: `s4-lines.txt`]; one transfer at a time and the reset flag on both nodes [observed: `run-log-noxtrace.txt`, `2 parallelTransfers=1`, `2 reset_bootstrap_progress=true`]; streaming was under way at the stall (16–33 MB sent at detection, file 2 of 3 in progress) [observed: `run-log-noxtrace.txt`, `netstats-before-stall.txt`]; the stall took hold (C grew to 135.8 MiB) [observed: C `s4-lines.txt`, `sampler.txt`]; every rebuild exited 0 [observed: run logs]. Held fixed: same build, data, yaml in every run; producer rate 24 MiB/s (the C writer waits in the rate limiter) [observed: C thread dump]. **Valid.**
2. **Readings.** (a) K1's `UsedSize` during the stall (2.51 MiB) sits below its operand peak (3.95 MiB; pool 3.95 MiB at that moment). [inferred: after the writer parked at ~4 MiB the kernel kept accepting bytes (node 2's socket still receives while the process is stopped; the sender's send buffer autotunes to 4 MiB, `ss-t4.txt` `tb4194304`), so in-flight fell to ~2.5 MiB, still above `low` = 1 MiB, so the writer was not signalled (`AsyncChannelOutputPlus.java:189-191`) — the low/high hysteresis.] (b) After C's stall `UsedSize` and `OverflowSize` go negative (−808 418 / −882 146) and one S4 line has `poolUsedAtPeak=-742370` [observed: C `sampler.txt`, `s4-lines.txt`]. Cause from source: for an overflow (unpooled) buffer, `LocalPool.putUnusedPortion` subtracts the unused tail from the overflow counter without shrinking the buffer, and `put` later subtracts the full capacity again (`BufferPool.java:877-886`, `:810-818`) — a metric accounting drift, not memory; it does not touch the K readings (no overflow there). (c) Unit pool delta is exactly P + 8 192: the 8 KiB staging buffer allocated in the constructor after the baseline [inferred: `AsyncStreamingOutputPlus.java:69,72-76`].
3. **Matched row.** B2g row 1: "W1–W6 plateau at P (≤ P + 8 KiB) with the writer parked, the pool delta ≈ P, and C reaches ≈ 64 MiB" — every W row equals P exactly, parked, pool = P + 8 KiB, C = 64 MiB unparked [observed: `unit-results.txt`]. B3g row 1: "Peaks match P for K0/K1/K2, the `UsedSize` rise tracks P, C rises ≥ 100 MiB, and the writer is parked under the K values" — peaks equal P to the byte, rises 0.13 / 2.51 / 31.88 MiB ordered with P and inside each B3f range, C 127.4 MiB, parked in K0/K1/K2/K0b [observed: `summary.txt`, thread excerpts].
4. **Excluded rows.** B2g "claim wrong" (peak > max(high, low+b) + 8 KiB or → 64 MiB): no W row exceeds P. "Pool ≫ P": pool − P = 8 KiB in every row. "W3, W4, W5 same plateau": 0.5 / 2 / 16 MiB. "C stays small or parks": C = 64 MiB, never parked. "W6 at 96 KiB": W6 = 112 KiB. B3g "claim wrong" (K0/K2 near C): K0 64.3 KiB, K2 31.95 MiB vs C 135.8 MiB. "Operand bounded but K0 rise ≥ 20 MiB": K0 rise 0.13 MiB (twice). "C ≤ 20 MiB": 127.4 MiB. "No S4 lines": 3–6 per run.
5. **Observed vs. inferred.** The verdicts rest on observed readings only. Inferred: 2(a) (why K1's stall-window `UsedSize` is below its peak — not needed, since B3f's K1 bound is "rise ≤ 8 MiB", met either way); 2(c) (the 8 KiB origin — inside B2f's ±128 KiB either way); the chunk size 65 809 as the stream-framed block (supported by the exact P match).
6. **Deviations and gaps.** (i) Amendments 1–4 (audit) and the two runbook-defect fixes (§3). (ii) Stress made an uncompressed table, so the writer was `CassandraStreamWriter` (64 KiB blocks LZ4-framed to 65 809 B), not `CassandraCompressedStreamWriter` as B3a expected; both call `writeToChannel`, and the B3f bounds hold for b = 65 809. (iii) `UsedSize` sampled at 500 ms by a JMX client instead of `nodetool sjk` at 1 s. (iv) Kernel socket buffers not measured beyond one `ss -tmi` per run (≈4 MiB `notsent` on the sender in K0). (v) One host, loopback; node-wide totals with parallel transfers (40 by default) were deliberately not tested — the per-stream bound is what was verified; the node-wide figure is N × P (scope note).
7. **Core question.** Yes, usage follows the constraint and the constraint caps it. In the unit tier the in-flight bytes and the networking-pool memory they pin stop at exactly P for six mark settings (64 KiB → 16 MiB), with the writer parked in `parkUntilFlushed`, while the same stall with no bound pins all 64 MiB (parts 1, 3). On a real two-node cluster the per-stream peak equals P to the byte for the default and two patched marks, the node's pool rise follows (0.13 → 2.5 → 31.9 MiB), and the unbounded control reaches 127 MiB and spills past the 128 MiB pool (parts 1, 3, 4).

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run-log-noxtrace.txt` of K1/K2/C (flags present twice, rebuild exit 0), `markers.txt` (stop→cont 6.0 s in every run), C `s4-lines.txt` (142 410 676). |
| 2. Readings | yes | K1 `sampler.txt` re-read: 2 629 632 constant from stop+0.7 s to cont, falls after cont; `s4-lines.txt` peak line `poolUsedAtPeak=4136960`. Negative overflow re-checked in C `sampler.txt` and `BufferPool.java:810-818,877-886`. |
| 3. Matched row | yes | Unit lines re-read from `unit-results.txt` (21 lines, runs 4–6), all W rows `peakInflight == predictedP`, pool = P + 8192, `yes`. Cluster maxima re-derived from `s4-lines.txt` and the K2/C samplers; P recomputed with b = 65 809 (K1 4 145 967, K2 33 496 781). |
| 4. Excluded rows | yes | Each excluded row's threshold compared with the figures above; W3/W4/W5 distinct; K0b equals K0. |
| 5. Observed vs. inferred | yes | Both verdicts stand on observed lines; the inferred items change no row. |
| 6. Deviations and gaps | yes | Schema re-read (`compression = {'enabled': 'false'}`); thread excerpts show `StreamCompressionSerializer` frames. The writer swap does not change B3f's bounds. |
| 7. Core question | yes | Ceiling follows the knob in both tiers, and the disallow branch is directly evidenced (writer parked in `parkUntilFlushed` at each finite plateau; not parked in C). |

### 5.2 Run 2?

**No** — 2026-11-29. Every part of §5.1 holds from run 1's raw files; the conclusion rests on observed readings (exact byte equality with the predicted P in both tiers); the result confirms the case rather than refuting it or confirming a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (estimate positive; both tiers Confirmed, effect `caps`).

**Claim tested (B1):** for one `AsyncChannelOutputPlus` writer sending equal chunks of b bytes to a peer that has stopped reading, the in-flight byte count and the networking-pool off-heap memory it pins stop growing at P = b·(⌊max(low, high − b)/b⌋ + 1) (≤ max(high, low + b), plus at most one 8 KiB staging buffer); the plateau scales with `high`/`low`, not with the offered volume.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (all six mark settings plateau at exactly P with the writer parked; pool = P + 8 KiB; control pins all 64 MiB) | caps | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** — B3g row 1 (per-stream peak = P to the byte for K0/K1/K2; pool rise 0.13 / 2.51 / 31.88 MiB; C 127.4 MiB with overflow; writer parked under K) | caps (per stream; node-wide = streams × P, not tested) | run 1 + self-check | 2026-11-29 |

**Feedback filed:** the amended case file `~/writeup-ext/out/o180/case-amended.md` carries the six dated amendments (B2a, B2e step 3, B3b, B3d ×2, B3e step 5) and section D. sha256 of the final file: `9a392ac8f6b70d276d38f4dac6a7b9381dfa0ed365217d46ccd09d0c61491e21`. Not committed; `_INDEX.md` and HANDOFF rows are for the caller to update.

**Side finding (for an owner call):** `BufferPool` overflow accounting drifts negative — `LocalPool.putUnusedPortion` on an unpooled overflow buffer subtracts the unused tail from `overflowMemoryUsage` and `put` later subtracts the full capacity again (`BufferPool.java:810-818,877-886`), so `OverflowSize`/`UsedSize` read −0.88 MiB / −0.81 MiB after the C run's spill (`run1/cluster/C/sampler.txt`). Metric-only; it under-reports networking-pool usage after any overflow.
