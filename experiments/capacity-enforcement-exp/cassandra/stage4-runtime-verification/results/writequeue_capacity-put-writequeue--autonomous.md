# writequeue_capacity-put-writequeue--autonomous — stage-4 results  <!-- file: results/writequeue_capacity-put-writequeue--autonomous.md -->

> **Case:** [`writequeue_capacity-put-writequeue--autonomous`](../../stage3-ai-deep-read/cases/writequeue_capacity-put-writequeue--autonomous.md) (extension set, order 64)
>
> **Status:** self-checked; verdict filed in this results file and in `case-amended.md` section D (outside the repo, not committed; the repository was not edited). Audit and freeze 22:22 UTC; unit run 22:37–22:42 UTC (after defect D1); B3 runs 22:42–23:04 UTC; node lock released 23:05 UTC.
>
> **Outcome class:** **weak true positive**: estimate `positive`; unit **Refuted (incomplete) — caps** (B2g row 4: the hand-off stopped intake at two buffers, but retained heap carries a fixed ≈ 6 MiB, so the frozen proportionality failed); B3 **Not confirmed** (effect observed as caps, frozen numbers missed), so the class comes from the unit tier (rule of 2026-10-29). If the row-4 match is read as not settled, the class is undetermined (§8).
>
> **Agent:** autonomous. "§9a" means B2f/B2g (unit) and B3f/B3g (the B3 whole-process tier, which stands in for the
> cluster tier); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D. Run by a fresh stage-4 agent
> working as Jingsong on 2026-11-25 from 15:18 MST (22:18 UTC) on `ms0640`. Earlier attempts (2026-11-24, deferred
> 2026-11-25) returned no result and left nothing usable; none of their material is used. Everything lives outside the
> repository in `~/writeup-ext/out/o64/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed in the repository at `cassandra/stage3-ai-deep-read/cases/` (last changed in `bef6bc8a6`; HEAD `4619e4a1c`), sha256 `b78f83021916550ac1b35ccfc82139cee8e980770bbf23a7a6cb6036875e532c` (`case-original.md`). Audit amendments S4-A1 to S4-A7 (2026-11-25, before any reading) are in `case-amended.md` (made by `harness/amend.py`). **Frozen version: sha256 `3b77f5502549c721fb8bfd9015619e6fa95506e42f3bea5440a84eb7d9e47368`** (2026-11-25 22:22:33 UTC). Frozen prediction and conclusions tables (B2f–B2g, B3f–B3g up to B2h/B3h, plus every S4-A block; extracted by `harness/freeze.sh` into `harness/freeze-pred.txt`): sha256 **`38dbd239848a0b15bfcba4d780cdefb2fd9e87891a6829582f98f4626bdbaac9`**. Both hashes were written here before any reading. |
| **Harness** | `~/writeup-ext/out/o64/harness/` (outside the repo; not committed): `amend.py`, `freeze.sh`, `freeze-pred.txt`, `frozen-sha256.txt`, and the run scripts listed in §2. Node copy: `/mydata/jingsong-cass-s4/o64/harness/`. |
| **Tiers and values** | Unit (B2): `QueueProbe`, S = `maxSSTableSizeInMiB` ∈ {4, 16, 64} × {stall, free} on the stock build, plus S = 16 × {stall, free} on the unbounded-queue build (ablation). B3 (whole-process tier in place of a cluster, which B3 declares n/a): `compaction-stress write`, runs 1–6 of the B3e matrix (stock S 16/64/128 at T=1, G=2; S 64 T 2; S 64 throttled; unbounded S 64 throttled). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 (S4-A1 to S4-A7). |

### 1.1 Design audit

Done 2026-11-25 22:00–22:22 UTC against the case file and the pinned source (`systems/cassandra/source/`, `cassandra-5.0.9`).

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A1/A2: a count of buffers (capacity 0 of `writeQueue`) with a byte size per buffer (`maxSSTableSizeInMiB` serialized × k), resource = client JVM heap. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | The capacity is a hard-coded constant (A1: no yaml, `-D`, JMX or builder knob), so B2/B3 use two arms that differ only in line 68 (stock 0 vs unbounded `LinkedBlockingQueue`) plus a stall/free condition and an S sweep (3 values; B3 includes the 128 MiB default). The README's "other approach" route, with the reason stated. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Heap after full GC (probe `heapDeltaMiB`, `gc.log`, `jcmd GC.class_histogram` Total), live `$Buffer` instances; B2d names the unobserved `k` and failed-`offer` count. |
| A. Core question | usage driven to the limit and past it | Met | B2c: 8·S MiB offered against a 2-buffer bound (≈ 2·S MiB); B3c: 2 GiB against ≤ 2·128 MiB. |
| B. Logic | each step says what it establishes | Met | B2h/B3h name each control's role (free vs stall, ablation, S sweep, T=2, throttle). |
| B. Logic | prediction stated in numbers or a clear relation | Met (after S4-A3, S4-A6) | B2f: exact `accepted`, `currentSize`, Buffer count and ratio ranges; B3f: ranges. S4-A3 says where free-mode heap-after-GC is read; S4-A6 makes "flat" and "∝ S" checkable for a sawtooth heap. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly (Met after S4-A4) | B2g/B3g cover over-limit, flat, not reached, ablation failure; missing was "everything holds but `k` outside [1.2, 3.0]" (A2's unmeasured factor, not part of B1): added by S4-A4 (and S4-A6 (ii) for B3). Free-mode "producer outruns writer" is covered only loosely; left for stage 3 (R-a). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling follows S (ratios); disallow evidence = producer parked in `put` with `accepted` constant (B2d 1, 3) and `jstack` `put` frames (B3d). |
| B. Logic | alternative explanations and their controls | Met | B2h/B3h: free vs stall (CPU/GC), unbounded ablation (instrument sensitivity), S sweep (fixed overhead), run 5 vs 2 (disk speed). |
| C. Specific | a human can follow it from the intro and B1 | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run B2a–B2e / B3a–B3e without re-deriving the code path | Partly (Met after S4-A5, S4-A7) | The probe source and every command are given; two commands fail as written (Byteman path; `jmap` on the `timeout` PID), fixed before any reading. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after S4-A1, S4-A2) | Node and paths; JIT liveness of B1 pinned down (S4-A2). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `ms0640`: JDK 11.0.33, Ant 1.10.12, `jmap`/`jcmd`/`jstack`; `/mydata/s4/cassandra-base` is a full built tree (469 MB, `src/` present, `build/apache-cassandra-5.0.9-SNAPSHOT.jar`, `build/classes/stress`, Byteman 4.0.20 in `build/lib/jars/`). Two `cp -a` copies made 22:20 UTC; md5 of `src/java`, `tools/stress/src`, `tools/bin`, `conf` equal to the repo except `conf/hotspot_compiler` (build-generated) (`md5-diff.txt`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 0.7 GiB disk per run, 2 GiB heap; B3 ≤ 2 GiB data + commit log per run, 4 GiB heap; 17 GB free on `/mydata`, 62 GiB RAM; 3 GiB disk guard. Producer speed on the m400 vs the 3 s throttle is unknown; B3g row 3's 10 s contingency covers it. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `SSTableSimpleUnsortedWriter.java:68` (`newBlockingQueue(0)`), `:110` (`currentSize > max` → `sync`), `:153-161` (`put` then new buffer), `:163-178` (`offer(buffer, 1, SECONDS)` loop), `:216-225` (`take`, loop, `finish`, `notifySSTableProduced`); `BlockingQueues.java:43-46` (0 → `SynchronousQueue`); `AbstractSSTableSimpleWriter.java:102-108` (listener called synchronously, also with an empty collection); `CQLSSTableWriter.java:140` (field `writer`), `:537`, `:679`, `:740`; `DatabaseDescriptor.clientInitialization(boolean, Supplier<Config>)` `:340`; `CassandraRelevantProperties.FORCE_LOAD_LOCAL_KEYSPACES` `:242`; `Keyspace.setInitialized` `:126`; `File.tryCreateDirectories` `:391`; `CompactionStress.java` options `-d -p -g -t -c -b`; `StressCQLSSTableWriter.java:590`; `tools/bin/cassandra.in.sh` appends to an inherited `JVM_OPTS` (`:127-130`) and puts `build/apache-cassandra*.jar` on the classpath. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| S4-A1 | Node `ms0640`, `WORK` on `/mydata`, copies by `cp -a` of the built base, `ps`/`awk` leftover checks, 3 GiB guard | applied (2026-11-25, before any reading) | needed to run; node rules |
| S4-A2 | Keep `DiskWriter.run` interpreted in the unit tier (`-XX:CompileCommand=exclude,…`) | applied | B2f's "3 live Buffers" otherwise depends on JIT liveness of a dead local, not on the hand-off; measuring the worst case the claim bounds |
| S4-A3 | Free-mode heap-after-GC from `gc.log` Full-GC after-values | applied | B2f's free row names an observable the probe does not print |
| S4-A4 | B2g row for `k` outside [1.2, 3.0]; "∝ S" = both ratios in [3.2, 4.8] | applied | an outcome without a row; `k` is not part of B1 |
| S4-A5 | Byteman path `build/lib/jars/`; PID lookup by `ps`/`awk`; 10 s rule file for the contingency | applied | B3a's `ls` finds nothing as written |
| S4-A6 | B3 reading rules: trend-based "flat", operational "∝ S", the `inPut` fraction | applied | B3f's "flat ±10 %" is not checkable on a sawtooth heap as written |
| S4-A7 | `jmap` gets the JVM PID from `out.txt`, not `$!` (the `timeout` PID) | applied | B2e's free-mode histogram would stay empty as written |
| R-a | Add a B2g/B3g row for free mode where the producer outruns the writer in the stock build (≤ 3 Buffers but heap near 2·S·k) | left for stage 3 | already inside row 1's bound; no reading depends on it |
| R-b | B3 could also sample with the DiskWriter JIT pinned, to tell "1 vs 2 buffers retained" apart in the shipped tool | left for stage 3 | B3 deliberately runs the shipped tool unmodified |

**Agreement criteria** — run 2 not chosen yet (§5.2).

### 1.2 Harness (written 2026-11-25 22:25–22:45 UTC, before any reading)

| File | What it does |
|---|---|
| `QueueProbe.java`, `s3probe.yaml`, `slow-diskwriter.btm` | extracted verbatim from `case-amended.md` (B2a, B3a); `slow-diskwriter-10s.btm` = the same rule with `10000L` (S4-A5) |
| `build.sh` | B2a/B3a builds (`ant jar` ×2, `stress-build build-test`, `stress-build`), the ablation check (`grep` and `javap` of line 68 in classes and jar), probe compile, Byteman `TestScript` check of both rules |
| `run-unit.sh` | B2e for the 8 unit runs in B2e's order, with S4-A1, S4-A2, S4-A7; adds one `jstack` at `HOLD t=5s` in stall runs (extra evidence for B2g row 5, read-only) |
| `run-b3.sh` | one B3e run per call (`<n> <build> <S> <T> <G> <throttle>`), with S4-A5; disk guard in the sampler |
| `analyze-unit.py`, `analyze-b3.py` | readings and B2f/B3f relations (S4-A3, S4-A4, S4-A6) from the copied logs |

**Harness rule for B3g row 3 (set before any reading):** if run 5's `inPut` fraction (S4-A6 (iii)) is below 50 %, run 5
is repeated with the 10 s rule and run 6 uses the same delay as the run 5 that is judged; both run-5 readings are reported.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, from 22:18 UTC (15:18 MST) |
| Node (CloudLab name and type) | `ms0640` (Utah m400), **aarch64**, 8 cores, 62 GiB |
| OS and kernel (`uname -r`) | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK (`java -version`) | OpenJDK 11.0.33 (2026-10-20) |
| Ant (`ant -version`) | 1.10.12 |
| Local source copies | `/mydata/jingsong-cass-s4/o64/work/c509` and `…/c509-unbounded`, `cp -a` of `/mydata/s4/cassandra-base` (22:20 UTC); `src/java`, `tools/stress/src`, `tools/bin`, `conf` md5-equal to the repo at `4619e4a1c` except `conf/hotspot_compiler` (`md5-diff.txt`); `git describe` = `cassandra-5.0.9`. Builds (`run1/build/build.log`): `ant jar` 34 s / 38 s, `stress-build build-test` 36 s, `stress-build`, all `BUILD SUCCESSFUL`. Ablation checked: `javap` shows `newBlockingQueue:(I)` with `iconst_0` in the stock class and jar, `newBlockingQueue:()` in the unbounded class and jar. Byteman `TestScript`: both rules parsed and type-checked, no errors. |
| Case-file commit / harness commit | filed file at `bef6bc8a6` (HEAD `4619e4a1c`) + `case-amended.md`; harness not committed (outside the repo by instruction) |
| Storage for node data | `/mydata` (`/dev/mapper/emulab-node1--bs`, 39 GB, 16 GB free after the builds), local |
| Full logs (path, outside the repo) | `~/writeup-ext/out/o64/run1/` (copied from `/mydata/jingsong-cass-s4/o64/run1/`) |
| Node lock | `/mydata/s4/NODE-LOCK` taken 15:18:26 MST (`jingsong-c64-stage4`), released at the end |

## 3. Runbook defects and deviations

| # | Run | Step | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1, unit | B2a probe / B2e | All 8 probe JVMs (22:26 UTC) died in `Keyspace.setInitialized()` with `ExceptionInInitializerError` ← NPE at `DataRange.allData` (`PaxosUncommittedIndex.<clinit>`): the probe never sets a partitioner after client initialization (`CQLSSTableWriterClientTest.java:44` does). No reading was produced (each JVM died before `BASE`; `run1/unit-defect-D1/*/out.txt`). The first version of `run-unit.sh` did not stop at the failed run and ran the other 7 the same way; it now stops at the first non-zero exit. | S4-D1: `DatabaseDescriptor.setPartitionerUnsafe(Murmur3Partitioner.instance)` before `Keyspace.setInitialized()`; B2f–B2g unchanged (table hash re-extracted at 22:36:39 UTC: `38dbd239…`, identical). Unit tier restarted from its beginning. | 2026-11-25 22:36 UTC | `case-amended.md` (not committed); file sha256 after S4-D1: `9926239c970a4b1f5a877898c27141eba7ea664461a4eca5300526fde6680ef3` |

**Deviations (dated):**
- **DV-1, harness:** the first `run-unit.sh` did not stop at D1's failed JVM (fixed before the restart; no reading lost or
  used).
- **DV-2, harness (B3 run 1, 2026-11-25 22:43–22:54 UTC):** `run-b3.sh` used a bare `wait`, which in bash 5.1 also waits
  for the `tee` process substitution, so the script hung after the JVM had exited normally at 22:43:27 UTC (`Finished
  writing 2.11GB`; samplers had ended). The script was killed at 22:54 UTC and run 1's remaining post-run steps (Data.db
  sizes, `du`, delete data, leftover check, copy logs) were done by hand with the script's own commands
  (`run1/b3-driver.out`, `run1/b3/command.log`); runs 2–6 used the fixed script (`wait $TPID; wait $S1 $S2`). Run 1 was not
  repeated; its readings are those of the one run. Not a runbook change.

## 4. Run 1

**Scope:** unit tier, all 8 B2e runs (22:36:57–22:41:55 UTC, after D1); B3 tier, the B3e matrix (from 22:42 UTC).
**Command logs:** `run1/unit-driver.out`, `run1/unit/command.log`, `run1/b3-driver.out`, `run1/b3/command.log`; builds
`run1/build/build.log`. Readings: `run1/unit/readings.txt` (`harness/analyze-unit.py`), `run1/b3/readings.txt`
(`harness/analyze-b3.py`).

### 4.1 Readings

**Unit tier** (each JVM `exit=0`, `clean`, 9 Data.db after close; `run1/unit/<run>/out.txt`, `histo.txt`, `gc.log`,
`datadb-count.txt`, `jstack-hold.txt`)

| Test or assertion | Prediction (B2f) | Result | Evidence (file) |
|---|---|---|---|
| stock S=4 stall: state, `accepted`, `currentSize`, Buffers | `blocked-in-put`, `inPut=true` all HOLD, 6,452–8,066 constant, (4,194,304, 4,195,604], 3 | `blocked-in-put`; `inPut=true` in all 7 HOLD lines; `accepted` **7,929** in all 7; `currentSize` **4,194,970**; live `$Buffer` **3** | `unit/c509-S4-stall/out.txt`, `histo.txt` |
| stock S=16 stall | same; 25,808–32,264; (16,777,216, 16,778,516]; 3 | `blocked-in-put`; all `inPut=true`; **31,715** constant; **16,777,764**; **3** | `unit/c509-S16-stall/…` |
| stock S=64 stall | same; 103,232–129,056; (67,108,864, 67,110,164]; 3 | `blocked-in-put`; all `inPut=true`; **126,859** constant; **67,108,940**; **3** | `unit/c509-S64-stall/…` |
| stock stall `heapDeltaMiB` over the hold (t = 0, 5 … 30 s) | ≈ 2·S·k, flat ±5 % | S=4: 19.3, 17.3, 17.3, 18.3, 17.3, 17.3, 18.3 (mean 17.87; t=0 is +8 %); S=16: 55.0, then 51.9 ×6 (mean 52.34; t=0 +5.1 %); S=64: 195.6, then 190.6 ×6 (mean 191.31; t=0 +2.2 %). From t=5 s on, every run is within ±3 % | same `out.txt` (HOLD lines) |
| `produced` during the hold | 1 throughout | **0 at t=0** in all three stock runs, 1 from t=5 s on. The `jstack` at `HOLD t=5s` shows the `DiskWriter` (`Thread-2`) parked in `CountDownLatch.await` ← `QueueProbe` listener ← `notifySSTableProduced` (:107) ← `DiskWriter.run` (:225), and `probe-producer` in `SynchronousQueue.offer` ← `put` (:170) | `out.txt`; `unit/c509-S16-stall/jstack-hold.txt` |
| ratio `heapDelta(64)/heapDelta(16)` | [3.2, 4.8] | **3.655** | `unit/readings.txt` |
| ratio `heapDelta(16)/heapDelta(4)` | [3.2, 4.8] | **2.929** (outside) | `unit/readings.txt` |
| `k = heapDelta/(2S)` | roughly equal, in [1.2, 3.0] | 2.234 (S=4), 1.636 (S=16), 1.495 (S=64): in range, falling with S. A line through S=16 and S=64 gives `heapDelta ≈ 6.0 MiB + 2.895·S MiB` (per-buffer `k` 1.45), which predicts 17.6 MiB at S=4 (read 17.87) | `unit/readings.txt` (arithmetic from it) |
| stock free S ∈ {4, 16, 64}: `accepted` end, Buffers per sample, Data.db | 8·S·1024; ≤ 3; 9–11 | `RESULT accepted` 32,768 / 131,072 / 524,288; Buffers `[3,3]`, `[3,3,3]`, `[2,3,3,3,3,3,3]`; 9 each. The producer was in `put` in 2/5, 3/8, 6/20 FREE samples (the disk writer was the slower side here too) | `unit/c509-S*-free/out.txt`, `histo.txt` |
| stock free peak heap-after-GC − BASE (S4-A3) | ≤ 2·S·k + 10 % (19.7 / 57.6 / 210.4 MiB) | **16.5 / 51.5 / 190.5 MiB** (max Full-GC after-values 30 / 65 / 204 MiB, BASE 13.5); 4, 5 and 9 Full GCs sampled in runs of 4–9 s | `gc.log`; `unit/readings.txt` |
| unbounded S=16 stall | `producer-finished`, `accepted` 131,072, Buffers 10–12, heap ≈ k·(130–163) MiB and ≥ 4× stock S=16 | `producer-finished`; 131,072 accepted while `produced`=1; `inPut=false`; live `$Buffer` **10**; `heapDeltaMiB` **196.7** flat over the hold; ratio to stock S=16 = **3.758** (below 4) | `unit/c509-unbounded-S16-stall/…`; `unit/readings.txt` |
| unbounded S=16 free | not blocked; Buffers ≤ 3 most of the time (more if the producer outruns the writer); heap similar to stock free | never in `put` (0/5); Buffers `[2, 7, 5]`; peak heap-after-GC − BASE **134.5 MiB** (stock S=16 free: 51.5) | `unit/c509-unbounded-S16-free/…` |

**B3 tier** (whole-process `compaction-stress write`, 4 GiB heap; each run `exit=0`, `clean`, no `OutOfMemoryError`,
no `ABORT-DISK`; samples every ≈ 11 s (10 s + `jcmd` time); `run1/b3/<tag>/histo.txt`, `inPut.txt`, `gc.log`,
`datadb-sizes.txt`, `out.txt`; summary `run1/b3/readings.txt`)

| Run | Build, S, T, G, throttle | Observable | Reading | Prediction (B3f, S4-A6) |
|---|---|---|---|---|
| 1 | stock 16, 1, 2, none | `$Buffer` per sample; `Total` (MiB) per sample; P | `[0,3,3,3,3,2,2]`; 12, 66, 71, 61, 66, 53, 57; **P = 70.6 MiB**; trend (i) 0.94; 132 Data.db, all 15.99 MiB; wrote 2.11 GB in 67–80 s; `inPut` ≥ 1 in 8/43 | ≤ 3 ✓; flat ✓ |
| 2 | stock 64, 1, 2, none | same | `[0,3,3,2,3,3]`; 12, 130, 132, 109, 142, 177; **P = 177.2 MiB**; trend (i): first-half max 138,338,440 B, second-half max 185,787,952 B → **1.343** (fails ≤ 1.10); 35 Data.db, 34 at 63.94 MiB; `inPut` 3/38 | ≤ 3 ✓; flat ✗ by (i) |
| 3 | stock 128, 1, 2, none | same | `[0,2,3,3,2,2,3]`; 21, 124, 306, 300, 145, 195, 266; **P = 306.0 MiB**; trend 0.87; 17 Data.db, 16 at 127.88 MiB; `inPut` 1/42 | ≤ 3 ✓; flat ✓ |
| 1–3 | — | S sweep | P(64)−P(16) = **106.6 MiB** (pred 115–290); P(128)−P(16) = **235.4 MiB** (pred 270–670); ratio **2.208** (S4-A6 (ii): [1.75, 2.92] ✓); increasing ✓; implied k ≈ 1.05–1.11 (below B3f's [1.2, 3.0]) | S4-A6 (ii) applies: ∝ S holds, k recorded |
| 4 | stock 64, 2, 2, none | `$Buffer`; P − P0 | `[0,3,5,3,3]` (max **5** = 2T+1); `Total` 12, 168, 227, 219, 223 MiB; P − P0 = **215.3 MiB** vs 2 × (P − P0)(run 2) = 330.0 → ratio **1.305** | ≤ 5 ✓; ≈ 2× ±25 % ✗ |
| 5 | stock 64, 1, 1, Byteman 3 s | `inPut`; `$Buffer`; P | `inPut` ≥ 1 in **30/52 = 57.7 %**; `$Buffer` **2** in all 8 later samples; `Total` 12, 70, 129, 129, 129, 97, 129, 105, 37; **P = 129.4 MiB**; P(5)/P(2) = **0.730**; 17 Data.db at 63.94 MiB; 1.09 GB in 106 s | ≥ 50 % ✓ (no 10 s rerun needed); ≤ 3 ✓; within 15 % of P(2) ✗ (lower) |
| 6 | unbounded 64, 1, 1, Byteman 3 s | `inPut`; `$Buffer`; `Total` | `inPut` **0/109**; `$Buffer` 0, 2, 6, 10, 14, 17, 21, **25**, 24 … 4 (rises by 3–4 per sample while the producer runs, then drains); `Total` 12, 72, 464, 788, 1178, 1501, 1846, **2157** MiB, then down to 131 as the throttled writer drains; P = **2,261,405,712 B** = **16.7 × P(5)**; 2.50 GB written (overshoot past `-g 1` by the backlog) | `inPut` = 0 ✓; Buffers ≫ 3 ✓; grows ~linearly and ≥ 2 × P(5) ✓ |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Every stock stall run parked the producer in `put` with `accepted` constant over the hold
   [observed: `unit/c509-S*-stall/out.txt`], so the limit was reached and held; the `DiskWriter` was parked in the
   listener [observed: `jstack-hold.txt`]. Hold-fixed settings: `-Xms2g -Xmx2g`, the same probe, seed and row size in
   all runs; `BASE heapMiB` 13.5 in all 8 [observed]; S4-A2's `CompileCommand: exclude` line in all 8 `out.txt`
   [observed]; the ablation build differs only in line 68 [observed: `build/build.log`, `javap`].
2. **Readings** — (a) the t=0 HOLD sample was taken while the `DiskWriter` was still writing B1 (`produced`=0), with
   heap 2–8 % above the later steady value [observed]; from t=5 s on `produced`=1 and the heap is constant. (b) Retained
   heap is affine, not proportional, in S: ≈ 6.0 MiB + 2.895·S MiB (from S=16 and S=64), which fits S=4 (17.6 vs 17.87)
   [inferred: arithmetic on observed values]. (c) The free runs are short (4–9 s), so only 2–7 `jmap` samples each
   [observed].
3. **Matched row** — **B2g row 4**: "Stock stall: … does not scale with S (ratio outside [3.2, 4.8]) → Claim wrong or
   incomplete: something other than the two buffers holds the heap (look at A4 items)". `heapDelta(16)/heapDelta(4)` =
   **2.929** [observed: `unit/readings.txt`]. Of "wrong or incomplete", the readings support **incomplete**: the
   capacity-0 hand-off bounded intake exactly as traced (`accepted` 7,929 / 31,715 / 126,859, each inside B2f's range;
   `currentSize` just over S·2^20; live `$Buffer` 3; heap constant over the hold) [observed], and the extra is an
   S-independent ≈ 6 MiB [inferred from (b)], i.e. one of A4's other consumers (most likely B1's `SSTableTxnWriter`, still
   open inside the try-with-resources at :220-226 while the listener blocks — not measured).
4. **Excluded rows** — row 1 (confirmed): its "∝ S" (S4-A4: both ratios in [3.2, 4.8]) fails at 2.929; B2f's "flat
   ±5 %" fails at t=0 for S=4 (+8 %) and S=16 (+5.1 %); "`produced` = 1 throughout" fails at t=0 [observed]. Row 2
   (`accepted` rises while `produced`=1): constant in every hold [observed]. Row 3 (`$Buffer` > 3): 3 in stall, ≤ 3 in
   every free sample [observed]. Row 4's other clause (heap grows during the hold): it falls slightly, then is constant
   [observed]. Row 5 (`STATE timeout`): `blocked-in-put` in all three [observed]. Positive-control row ("Unbounded stall:
   producer finishes, `Buffer` 10–12, heap ≥ 4× stock"): producer finished, `Buffer` 10, but heap **3.758×** — not met as
   written (the stock value carries the same ≈ 6 MiB); its opposite ("unbounded behaves like stock") is excluded: no
   block, 10 Buffers, 196.7 vs 52.3 MiB [observed]. `currentSize ≤ S·2^20` row: all above [observed]. S4-A4's k row:
   k (2.23, 1.64, 1.49) is inside [1.2, 3.0], so it does not apply.
5. **Observed vs. inferred** — inferred: the affine fit and the ≈ 6 MiB constant; what holds the constant. The matched
   row rests on the observed ratio; the "incomplete, not wrong" reading rests on observed intake and Buffer counts.
6. **Deviations and gaps** — D1 (fixed, tier restarted), DV-1. Only one `jmap` histogram per stall run (B2e); a full
   class histogram was not kept, so the ≈ 6 MiB holder is not identified.
7. **Core question** — the hand-off capped intake: with the disk writer held, the producer stopped at two buffers and
   stayed there (Buffers 3 incl. SENTINEL, `accepted` constant), while the unbounded build took all 131,072 rows into 10
   buffers and 3.76× the heap (parts 1, 3, 4). Heap followed S (64/16 ratio 3.66) but with a fixed ≈ 6 MiB on top, so
   B1's proportional-scaling prediction does not hold at small S. The constraint caps the buffers; the claim's heap
   accounting is incomplete.

**Conclusion (unit, one line):** B2g row 4 — **refuted as incomplete** (the cap on buffers in flight held exactly;
retained heap = two buffers + ≈ 6 MiB fixed, so the 16/4 ratio is 2.93 < 3.2).

**B3 tier**

1. **Validity** — valid. Each run wrote its `-g` volume (2.11–2.19 GB; 1.09 GB for run 5; 2.50 GB for run 6) with exit 0
   [observed: `out.txt`]; Data.db sizes equal S (15.99 / 63.94 / 127.88 MiB) except the last per writer [observed:
   `datadb-sizes.txt`], so the buffer size followed `-b`; the throttle took effect (run 5: 106 s for 1.09 GB vs 84 s for
   2.18 GB in run 2) and the hand-off bound (`inPut` 57.7 %) [observed]; the ablation removed the block (`inPut` 0)
   [observed].
2. **Readings** — (a) run 2's trend rule fails (1.343) on 4 post-start samples; its highest sample (177 MiB) is its last
   [observed]. (b) In run 5 the stock build held only `$Buffer` = 2 (SENTINEL + one) in every sample, while the writer
   slept with B1 [observed]; so P(5) (129 MiB) is below P(2) (177 MiB) [observed], consistent with a JIT-compiled
   `DiskWriter.run` dropping the dead local `b` during the Byteman sleep, as S4-A2 anticipated [inferred]. (c) Implied k
   ≈ 1.05–1.11 from the S sweep, below the unit tier's 1.45 [observed/arithmetic]; the samples catch the buffers at a
   random fill level, which lowers P [inferred]. (d) Run 4 (T=2) raised P − P0 by 1.30×, not 2× [observed].
3. **Matched row** — literally, **B3g row 2** ("P grows with GB written in a stock run → Claim **wrong**"), through
   S4-A6 (i) on run 2. Row 1 is not met: run 2's trend and P(5) ≈ P(2) (0.73, outside 15 %) fail [observed]. Row 6
   (positive control passed) is met: run 6 `inPut` 0, Buffers to 25, heap to 2.16 GiB = 16.7 × P(5) [observed]. The
   "Run 4 not ≈ 2×" row is met (1.30×; note: two writers did not double the sampled peak) [observed]. **But row 2's
   meaning does not hold** (self-check §5.1, part 3): in run 2 every sample has `$Buffer` ≤ 3 [observed], the last sample
   (177 MiB) is inside the two-buffer envelope from the unit tier (≈ 12 + 2·64·1.45 ≈ 198 MiB) [inferred], runs 1 and 3
   with 132 and 17 buffers' worth of data show no upward trend (0.94, 0.87) [observed], and the trend rule compares the
   maxima of two samples per half. The literal match is therefore not taken as "claim wrong"; the tier is **Not
   confirmed**.
4. **Excluded rows** — "`$Buffer` > 2T+1": max 3 (T=1) and 5 (T=2) [observed]. "Run 5 `inPut` ≈ 0": 57.7 % [observed].
   "`P` does not change with S": 70.6 / 177.2 / 306.0 MiB [observed]. "Run 6 looks like run 5": 2157 vs 129 MiB
   [observed].
5. **Observed vs. inferred** — inferred: the two-buffer envelope for run 2 (uses the unit tier's k); the cause of
   Buffers = 2 in run 5 (JIT liveness). The downgrade from row 2 to Not confirmed rests on the observed Buffer counts and
   the observed flat trends of runs 1 and 3.
6. **Deviations and gaps** — DV-2 (harness hang after run 1; post-run steps by hand). Sampling every ≈ 11 s gives 5–9
   samples per stock run, too few for B3f's "flat" and "max" readings to be stable; no 10 s rerun was needed.
7. **Core question** — in the shipped tool the hand-off bounded the writer: `$Buffer` never exceeded 2T+1 in any stock
   sample, heap rose with S (71 → 177 → 306 MiB) and not with the 2 GB written, and the same throttled workload without
   the cap built a 25-buffer, 2.16 GiB backlog. But two frozen predictions failed (run 2's trend rule, P(5) ≈ P(2)), and
   the literal row-2 match is not supported, so the tier does not settle the effect.

**Conclusion (B3, one line):** **Not confirmed** — literal B3g row 2 (run 2's trend rule, 1.34) contradicted by the
Buffer counts and the flat runs 1 and 3; row 1 fails on run 2's trend and P(5)/P(2) = 0.73; positive control (row 6)
passed; run 4 1.30× (noted).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Done 2026-11-25 23:05–23:20 UTC by re-opening the raw files copied to `~/writeup-ext/out/o64/run1/`.

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `unit/*/out.txt`: `CompileCommand: exclude …DiskWriter.run` ×8, `BASE heapMiB=13.5` ×8, `exit=0` ×8; `build/build.log`: `javap` `newBlockingQueue:(I)` + `iconst_0` (stock) vs `newBlockingQueue:()` (unbounded). `b3/*/out.txt`: `Finished writing` 2.11/2.18/2.16/2.19/1.09/2.50 GB, no `OutOfMemory`. |
| 2. Readings | yes | HOLD lines re-read (t=0 `produced=0`, heap 19.3/55.0/195.6 then 17.3–18.3/51.9/190.6); `b3/r2-*/histo.txt` `Total` 136,781,408; 138,338,440; 114,580,728; 148,400,680; 185,787,952 with Buffers 3,3,2,3,3; `b3/r5-*/inPut.txt` 30 of 52 lines ≥ 1. |
| 3. Matched row | unit yes; B3 **no as literal → fixed** | Unit: ratio 2.929 from HOLD means 52.34/17.87 (`unit/readings.txt`); B2g row 4 is the only row that fits. B3: the literal match to row 2 does not hold in meaning (Buffer ≤ 3 in every run-2 sample; runs 1/3 trends 0.94/0.87; two samples per half), so the B3 conclusion is downgraded to Not confirmed, as the protocol requires; no row was changed. |
| 4. Excluded rows | yes | Each excluded unit and B3 row checked against `unit/readings.txt` and `b3/readings.txt`; the unit positive-control row is recorded as not met (3.758 < 4), not as passed. |
| 5. Observed vs. inferred | yes | The inferred statements (affine fit, the ≈ 6 MiB holder, the run-2 envelope, run 5's JIT liveness) are marked; the unit verdict rests on the observed ratio, the B3 downgrade on observed counts and trends. |
| 6. Deviations and gaps | yes | D1, DV-1, DV-2 recorded. Frozen hashes: `freeze-pred.txt` re-extracted from `case-amended.md` after S4-D1 (22:36:39 UTC) and again after section D (§8) — identical `38dbd239…`; first reading 22:37 UTC, after the freeze at 22:22:33 UTC. |
| 7. Core question | yes | Both tiers observe the cap on buffers in flight (≤ 2T+1, intake stops at two buffers, the unbounded build grows 3.8× (unit) and 16.7× (B3)); neither tier's frozen numbers fit its confirming row, so neither is Confirmed. |

### 5.2 Run 2?

**No** (decided 2026-11-25 23:20 UTC): the unit verdict rests on observed values; the B3 verdict is already the cautious
one. A useful run 2 (fresh session) would sample the B3 heap every 1–2 s (e.g. `jcmd GC.heap_info` after `GC.run`)
so that "flat" and P are stable, and keep a full class histogram in the unit stall runs to name the ≈ 6 MiB holder.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** — unit tier refuted only as *incomplete*
(B2g row 4) with the effect **caps** observed directly; B3 tier Not confirmed, so the class comes from the unit tier
(rule of 2026-10-29). The B3 tier does not disagree on the effect (Buffers ≤ 2T+1 throughout; the uncapped build grew
16.7×). *Alternative reading for an override:* if a row-4 match is taken as "not settled" rather than Refuted, both tiers
are Not confirmed and the class is **undetermined**.

**Claim tested (B1):** for one unsorted `CQLSSTableWriter`, the producer blocks at `SSTableSimpleUnsortedWriter.java:170`
whenever the disk writer is busy, so at most 2 row buffers are live; the writer's retained heap scales with
`maxSSTableSizeInMiB` and stays flat whatever the rows offered or the disk speed; with the capacity unbounded, retained
heap grows with the rows offered.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Refuted (incomplete)** — B2g row 4: intake stopped at two buffers exactly as traced (`accepted` 7,929 / 31,715 / 126,859 constant; `$Buffer` 3), but retained heap ≈ 6 MiB + 2·S·1.45 MiB, so `heapDelta(16)/heapDelta(4)` = 2.93 (< 3.2); unbounded 10 Buffers, 3.76× heap | **caps** | run 1 + self-check | 2026-11-25 |
| B3 (whole process, in place of the n/a cluster tier) | **Not confirmed** — literal B3g row 2 (run 2 trend 1.34) not supported by Buffer ≤ 3 and the flat runs 1 and 3; row 1 fails (run 2 trend; P(5)/P(2) = 0.73); row 6 positive control passed (2.16 GiB, 25 Buffers, `inPut` 0); run 4 1.30× | undetermined (observed: caps) | run 1 + self-check | 2026-11-25 |

**Deciding numbers:** unit stall `heapDeltaMiB` 17.87 / 52.34 / 191.31 for S = 4 / 16 / 64 (ratios 2.93, 3.66), live
`$Buffer` 3, unbounded 196.7 MiB with 10 Buffers; B3 P = 70.6 / 177.2 / 306.0 MiB for S = 16 / 64 / 128, `$Buffer` ≤ 3
(T=1) and ≤ 5 (T=2), throttled stock P 129 MiB with the producer in `put` 57.7 % of the time vs unbounded 2,157 MiB.

**Findings worth carrying forward**
- **The cap works on buffers, not bytes of heap:** per writer, the heap is two buffers × k plus a fixed ≈ 6 MiB
  (unit, k ≈ 1.45 heap bytes per serialized byte; B3 sampled k ≈ 1.05–1.11). With the 128 MiB default that is ≈ 370
  MiB per writer at worst — the builder Javadoc's "reasonable for a 1 GiB heap" leaves little room for `-t N` writers.
- **Memory holder worth an OOM look:** the unbounded ablation shows the queue is the only thing between a fast producer
  and the heap: with capacity 0 removed, a 3 s-per-sstable writer let 25 buffers (2.16 GiB) pile up in 70 s. Any user
  of `newBlockingQueue()` without a bound in a producer/writer pair has the same shape. In the stock build, the heap per
  writer instance multiplies with `compaction-stress -t N` / parallel `CQLSSTableWriter`s (A3 bypass; run 4 sampled
  1.30×, Buffers 5).
- **No bypass of the hand-off** was seen: no stock sample exceeded 2T+1 Buffers.
- **Dead-local liveness matters for the bound:** with `DiskWriter.run` interpreted, the written-but-not-released buffer
  stays reachable (unit, Buffers 3); in the shipped tool under the Byteman sleep only one buffer stayed (B3 run 5,
  Buffers 2), so the true worst case is JIT-dependent.

**Feedback filed:** `~/writeup-ext/out/o64/case-amended.md` section D (not committed, by instruction). B2f–B2g and
B3f–B3g are unchanged (table hash re-extracted after section D at 23:06:57 UTC: `38dbd239…`, identical); file sha256 after section D: `9247bc9f5c87bbe962ebb4e446d174b46c3492cc0d81e2268180c78e891b51eb`. Nothing in the repository was
changed.

**Left on `ms0640`:** `/mydata/jingsong-cass-s4/o64/` (828 KB): `run1/` (unit, unit-defect-D1, b3, build logs) and
`harness/`. Both source copies and all run data (`work/`, 940 MB) deleted; no process of this run left and ports
7000/7199/9042/9091 free (checked 23:05 UTC); `/mydata/s4/NODE-LOCK` removed 23:05:12 UTC; no driver PID file was used
(all runs driven over foreground `ssh` from this machine).
