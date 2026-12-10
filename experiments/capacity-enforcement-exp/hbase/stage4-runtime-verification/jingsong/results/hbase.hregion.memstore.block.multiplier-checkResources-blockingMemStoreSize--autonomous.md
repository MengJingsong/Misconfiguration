# hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.md) (queue order 75)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** **true positive** — estimate positive, effect caps: unit Confirmed — caps (the region memstore stops at B + < one put, 1,136 B, for B = F × m = 1–8 MiB; accepted puts double with m; equal products are identical; m = 0 blocks every write); cluster Confirmed — caps (per-region memStoreHeapSize plateau at B + 592–992 B for B = 16/32/64 MiB, `Over memstore limit=16.0/32.0/64.0 M`, RegionServer live heap Δ 15.31/30.51/62.19 MiB, slope 0.979; product and no-stall controls as predicted). strict = lenient (no owner call).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `c694e0e4f` at the start of this session (the case file was last changed in `3c7f88964`), sha256 `c704872caa0b1cd84bdebc17a709aa6f6d10d36c1721c6cea31bddf4a246d6d5` (`case-as-filed.md` in the work folder). After the audit's amendments A1–A9 (all 2026-12-10, before any reading of run 1): **frozen sha256 `922716adfaa88dd2bcc902d3c4605ee33f8a220a0f9ee889ed0fbabdb4972469`** ([`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/case-amended.FROZEN.md)). Freeze at 2026-12-10 06:58:59 UTC (01:58:59 EST on node0, 23:58:59 MST on pc99); the first run-1 step started at 06:59:03 UTC ([`run1/FREEZE.txt`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/FREEZE.txt), [`run1/chain.log`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/chain.log)). |
| **Harness** | [`../harness/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/`](../harness/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/): `TestBlockingMemStoreSizeCap.java` (the B2e class with A1–A3 marked), `unit-run.sh`; `cluster-run.sh` (one fresh pseudo-distributed HBase per arm), `writer.rb` (the B3c writer, A5); `chain.sh` (runs the steps one after the other); `analyze_unit.py`, `analyze_cluster.py` (the frozen B5 bands), `known_answer.py` + `known-answer/` (pre-freeze checks); `amend.py` (writes A1–A9), `freeze.sh`, `push.sh`; `measure-lib.version`. Not committed by this worker (the coordinator files it). |
| **Tiers and values** | Unit (B2): `HRegion` without RegionServerServices, F = 1 MiB with m = 1, 2, 4, 8, 0, and F = 2 MiB with m = 4; plus 8 threads × 100-put batches at F = 1 MiB, m = 4. Cluster (B3): pseudo-distributed (ZooKeeper, HMaster, HRegionServer in separate JVMs; RS -Xms2g -Xmx2g G1), table `blk` with MEMSTORE_FLUSHSIZE 8 MiB and m = 2, 4, 8 (B = 16, 32, 64 MiB) with flushes stalled; product control MEMSTORE_FLUSHSIZE 4 MiB with m = 4 (B = 16 MiB); no-stall control m = 2 without the stall settings. The default (4) is in both sweeps. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the region's memstore heap accounting (bytes of RegionServer heap), compared in `checkResources` with `blockingMemStoreSize`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: m = 0, 1, 2, 4 (default), 8, and a same-product pair; B3b: m = 2, 4 (default), 8 plus the product control. |
| A. Core question | real resource measured, not only the counter (gap named) | Met (after A7/A8) | B3d: RegionServer live heap after a full GC at baseline and plateau. As filed it used `jcmd GC.run` + `jstat` (eden/TLAB residue, orders 16/26); A7 switches to the measure-lib histogram Total. The unit tier reads only the accounting (named in B2d). |
| A. Core question | usage driven to the limit and past it | Met | B2c: a loop of up to 200,000 puts against caps of at most 8 MiB; B3c: 300 s of writes against caps of at most 64 MiB (≈ 59,000 puts at ≈ 700–1,300 puts/s). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and the B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f give exact relations ((B, B + h], ratio 2.0, B + 2 KiB). The m = 0 row was wrong from source (A2), and the Δheap bands left out the chunk pool (A8). Both were corrected before any reading. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover never rejected, accepted while over, rejected writes reaching the memstore, no scaling, counter capped but heap not, and limit never reached. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | The ceiling is the per-region accounting and the live heap against m. The disallow evidence is the `RegionTooBusyException` text, rejected counts and ok staying flat. |
| B. Logic | alternative explanations and their controls | Met | B2h/B3h: no RS services (no flush), the product control, the no-stall control, the global limit checked by the absence of `Blocking updates`. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 and the B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The JRuby `org.jruby.Main` writer invocation, `start-hbase.sh` (ssh to localhost) and CMS + G1 together would not run as written on these nodes. Fixed by A4/A5. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Plateau reading times were given relative to `first_busy` but not instrumented. A5 adds the FIRSTBUSY line and A7 the timing. The bands are in B5 (A9). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | The node build and distribution exist (environment.md); measure-lib is used for heap, JMX and leftovers. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 64 MiB ≈ 59,000 puts at ≥ 700 puts/s (pre-freeze instcheck) < 300 s; RS heap 2 GiB, global limit ≈ 819 MiB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HRegion.java:929-943` (`setHTableSpecificConf`, `blockingMemStoreSize = memstoreFlushSize * mult`), `:5106-5131` (`checkResources`, strict `>`, message), `:8619-8622` (`requestFlush` no-op without rsServices), `:3294`/`:4592` (put / batch checks); `MemStoreFlusher.java:564-597, 680-692`; `HStore.java:2133-2135`; `AbstractMemStore.java:89-100`; `MutableSegment.java:44-50`; `ChunkCreator.java:360-399`; `StringUtils.humanSize`. |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Runbook of the unit build: no `mvn install` from the case copy; set capability-enforce off for the local-FS WAL | A1, 2026-12-10 (work folder; coordinator commits) | The filed `install` would overwrite the shared `~/.m2`. `createRegionAndWAL` fails on local FS without it (order 71). |
| 2 | Region accounting starts at h0 = `MutableSegment.DEEP_OVERHEAD`; correct the m = 0 row (0 puts accepted, block never lifts) and "hAfterFlush ≈ 0" (= h0) | A2, 2026-12-10 | Source (AbstractMemStore.resetActive). The filed m = 0 assertions would fail by construction. |
| 3 | Make the case list and thread count settable for a pre-freeze instcheck; print h0, flushRead | A3, 2026-12-10 | Instcheck and end-to-end analyzer check before the freeze. |
| 4 | Cluster runbook: copy the distribution, hbase-daemon.sh per daemon, `HBASE_OPTS=-XX:+UseG1GC` | A4, 2026-12-10 | ssh to localhost fails; CMS + G1 flags conflict on JDK 8. |
| 5 | Writer via `hbase shell -n`, FIRSTBUSY line | A5, 2026-12-10 | The readings are timed from the first rejection. |
| 6 | Discarded warm-up arm before the baseline; two baselines | A6, 2026-12-10 | Lesson of order 7 (first baseline in a fresh JVM inflated). |
| 7 | Live heap from measure-lib `live-heap`; reading schedule | A7, 2026-12-10 | Lessons of orders 16/26 (TLAB). |
| 8 | Δheap bands from every retained copy (MSLAB chunks, chunk pool, chunk tail), noise allowance; no-stall Δheap recorded only | A8, 2026-12-10 | The filed m = 4 lower bound was within 0.3 MiB of the source estimate. |
| 9 | Frozen bands and verdict mapping (B5) | A9, 2026-12-10 | Analysis-script freeze rule. |
| 10 | Stage 3: state the region accounting's start value (h0) in A3, and that a cap ≤ 0 blocks every write rather than all but the first | left for stage 3 (section D) | A2 corrects the prediction; the trace text in A3 step 6 still says "every write after the first is rejected". |

**Analysis scripts at freeze** (sha256 in [`run1/analysis-scripts-at-freeze.sha256`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/analysis-scripts-at-freeze.sha256); known-answer outputs in [`run1/known-answer-results.txt`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/known-answer-results.txt) and `harness/known-answer/*/analyzer-output.txt`). measure-lib: `jvm.py` `7905186297cf…`, `JmxAttach.java` `1a1f993cd366…`, `systems.json` `1c1b295a6963…` (`harness/measure-lib.version`).

| File | sha256 (first 12) | Known-answer inputs → expected / actual |
|---|---|---|
| `analyze_unit.py` | `728d42d98c2c` | real instcheck2 (cases 1:1, 1:2, 2:1, 1:0; 2 threads) → Confirmed / Confirmed; h not constant → Partial / Partial; hAfterRejects ≠ hFinal → Refuted / Refuted; `msg=null` (never rejected) → Refuted / Refuted; no CAPROW lines → Not confirmed / Not confirmed; malformed line + echoed source line → Not confirmed / Not confirmed |
| `analyze_cluster.py` | `4e0d3bf8dc2c` | real instcheck arms m2 + ns → Confirmed / Confirmed; Δheap out of band → Partial / Partial; plateau above B + 2 KiB → Refuted / Refuted; ok grows after FIRSTBUSY → Refuted / Refuted; /jmx read NA → Not confirmed / Not confirmed; heap read failed → Not confirmed / Not confirmed; no-stall blocked → Not confirmed / Not confirmed; FIRSTBUSY only as echoed source → Not confirmed / Not confirmed; five synthetic arms → Confirmed / Confirmed; Δheap flat across m → Refuted / Refuted |
| `known_answer.py` | `d0bfda604b4b` | builds the inputs above; `ALL KNOWN ANSWERS OK` |
| `TestBlockingMemStoreSizeCap.java`, `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `writer.rb`, `amend.py` | `294921a148f0`, `cc66bf6ba282`, `370816b41ef2`, `63aa8f06ce06`, `62219a56ff63`, `e93099485272` | run end to end before the freeze: unit instcheck (1:1, 1:0) and instcheck2, cluster instcheck arms m2 (150 s) and ns (150 s); every band was read from where HBase writes it. The known-answer run caught two defects before the freeze: the `Namespace_default_` prefix on the per-region /jmx key, and a `msg=null` line read as a rejection. |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (06:43–07:36:42 UTC, pre-freeze checks included) | not done |
| Node (CloudLab name and type) | `pc99` (`node4` of `jason92-326665`), 32 cores, 125 GiB RAM; session node node0 | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (online, `-Dhadoop.profile=3.0`) | |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh` from node0 at repo `c694e0e4f` (`rel/2.6.7`) into the run folder `src/` | |
| Case-file commit / harness commit | case file `3c7f88964`; harness not committed (work folder `~/writeup-hbase/s4/o75/harness/`) | |
| Storage for node data | local `/mydata` (753 GB, 688 GB free) | |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize-run1/` (`unit/main/`, `cluster/main/<arm>/`, `chain/chain.log`) | |

## 3. Runbook defects

None during run 1. The defects found in the audit and the pre-freeze checks (filed `mvn install`, local-FS WAL capability, `start-hbase.sh` over ssh, CMS + G1, the `org.jruby.Main` writer) were fixed by A1, A4 and A5 before the freeze.

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | none | — | — | — |

## 4. Run 1

**Scope:** both tiers as frozen: unit (6 single-writer cases + 8-thread concurrent case) at 06:59:03–06:59:25 UTC; cluster arms m2, m4, m8, pc, ns (300 s writer each) one after the other, 06:59:25–07:36:42 UTC. **Command log:** [`chain.log`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/chain.log); per step [`unit/unit-run-run.log`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/unit/unit-run-run.log) and `cluster/<arm>/cluster-run.log`.

### 4.1 Readings

**Unit tier** ([`unit/caprow-lines.txt`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/unit/caprow-lines.txt), analyzer output [`unit/analyze.txt`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/unit/analyze.txt); surefire [`unit/org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/unit/org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt): Tests run 2, Failures 0, Errors 0)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| h0 (accounting right after open) | 256 B in every case (one `MutableSegment.DEEP_OVERHEAD`, A2) | `unit/caprow-lines.txt` |
| per-put delta h (lastDelta) | 1,136 B in all five m > 0 cases (U2 pass) | same |
| F = 1 MiB, m = 1 (B = 1,048,576) | accepted 923; hFinal 1,048,784 (B + 208); msg `Over memstore limit=1.0 M`; rejected 100/100; hAfterRejects = hFinal; hAfterFlush 256; accepted after flush | same |
| F = 1 MiB, m = 2 (B = 2,097,152) | accepted 1,846; hFinal 2,097,312 (B + 160); `2.0 M`; 100/100; flush lifts | same |
| F = 1 MiB, m = 4 (B = 4,194,304) | accepted 3,692; hFinal 4,194,368 (B + 64); `4.0 M`; 100/100; flush lifts | same |
| F = 1 MiB, m = 8 (B = 8,388,608) | accepted 7,385; hFinal 8,389,616 (B + 1,008); `8.0 M`; 100/100; flush lifts | same |
| F = 2 MiB, m = 4 (B = 8,388,608) | accepted 7,385, hFinal 8,389,616: identical to (1 MiB, 8) (U4 pass) | same |
| accepted ratios m2/m1, m4/m2, m8/m4 | 2.0000, 2.0000, 2.0003 (U3 pass); every accepted = ⌊(B − 256)/1,136⌋ + 1 | same |
| F = 1 MiB, m = 0 (B = 0) | accepted **0**; hFinal 256 = h0; msg `Over memstore limit=0`; rejected 100/100; **not** accepted after flush (U6 pass, A2) | same |
| concurrent, 8 threads × 100-put batches, B = 4 MiB | busyThreads 8; hFinal 4,430,656 = B + 236,352 (208 puts) ≤ B + 8·100·h = 5,103,104 (U7 pass); 39 batches accepted | same |
| WARN `Region is too busy due to exceeding memstore size limit.` | 615 lines in the test output (one per rejection) | `unit/unit-run-run.log` |
| **Unit verdict (frozen analyzer)** | **Confirmed — caps** (U0–U7 all pass) | `unit/analyze.txt` |

**Cluster tier** (analyzer output [`cluster/analyze.txt`](hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous/run1/cluster/analyze.txt); per-arm files under `cluster/<arm>/`)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| m = 2, F = 8 MiB, B = 16 MiB | A (stalled) | validity | 2 store files after seeding; `too many store files(2); delaying flush up to 900000 ms` at 07:01:29 UTC; 0 `Blocking updates`; RS heap max 2 GiB, G1 | `cluster/m2/readings/storefiles-after-seed.txt`, `rs-key-lines.txt`, `rs-key-counts.txt`, `cluster-run.log` |
| m = 2 | A | writer | FIRSTBUSY at t = 21.6 s, ok = 14,769 (= ⌊(B − 256)/1,136⌋ + 1, recorded only), `Over memstore limit=16.0 M`; RESULT ok 14,769, busy 343, other 0 | `cluster/m2/writer-lines.txt` |
| m = 2 | A | region memStoreHeapSize at FIRSTBUSY + 70 s | 16,777,840 = B + 624 | `cluster/m2/readings/jmx-regions-plateau.json` |
| m = 2 | A | live heap (RS) | base1 32,656,736; base2 32,658,832; p1 (+30 s) 48,705,960; p2 (+60 s) 48,707,760 → Δheap 16,048,928 B = 15.31 MiB (band [8.20, 21.32]) | `cluster/m2/readings/heap-*.json` |
| m = 2 | A | recorded only | blockedRequestCount 1,021 at the end; 1,029 `Region is too busy` WARN lines; Server memStoreHeapSize 16,779,352 | `jmx-server-final.json`, `rs-key-counts.txt` |
| m = 4, B = 32 MiB | B (stalled) | writer / plateau / heap | FIRSTBUSY t = 38.1 s, ok = 29,538, `32.0 M`; RESULT ok 29,538, busy 323; region 33,555,424 = B + 992; Δheap 31,995,408 B = 30.51 MiB (band [23.40, 37.64]); stall line at 07:08:56 UTC; 0 `Blocking updates` | `cluster/m4/…` |
| m = 8, B = 64 MiB | C (stalled) | writer / plateau / heap | FIRSTBUSY t = 66.2 s, ok = 59,075, `64.0 M`; RESULT ok 59,075, busy 289; region 67,109,456 = B + 592; Δheap 65,206,616 B = 62.19 MiB (band [53.80, 70.28]); stall line at 07:16:23 UTC; 0 `Blocking updates` | `cluster/m8/…` |
| F = 4 MiB, m = 4, B = 16 MiB | product control | writer / plateau / heap | FIRSTBUSY ok = 14,769, `16.0 M`; RESULT ok 14,769, busy 345; region 16,777,840 = B + 624 (identical to m = 2); Δheap 16,042,008 B = 15.30 MiB, m2 − pc = 0.01 MiB (X2 pass) | `cluster/pc/…` |
| m = 2 without the stall | no-stall control | writer / memstore / flushes | 366,048 puts in 300 s, busy 0, no FIRSTBUSY, 0 `Region is too busy`; region memStoreHeapSize at START + 130 s 5,411,024 B (5.16 MiB); 49 flushes of `blk` > 1 MB; Δheap 11.24 MiB (recorded only, chunk pool) | `cluster/ns/…` |
| m = 2, 4, 8 | dose-response | Δheap vs B | slope 0.979 (band 0.85–1.2); Δ(m8) − Δ(m2) = 46.88 MiB (band 40–56); Δheap/B = 0.957, 0.953, 0.972 | `cluster/analyze.txt` |
| all arms | — | leftovers | `clean: true` after every arm | `cluster/<arm>/readings/leftovers.json` |
| **Cluster verdict (frozen analyzer)** | | | **Confirmed — caps** (C0–C4 for m2, m4, m8, pc; X1, X2; N1–N3 all pass) | `cluster/analyze.txt` |

### 4.2 Conclusion and logic

1. **Validity.** The unit run is valid: two tests ran, there are seven CAPROW lines, and flushRead = F in every case [observed: `unit/analyze.txt`, `unit/caprow-lines.txt`]. The region had no RegionServerServices, so no flush could lower usage (the test's `assertNull`, which passed) [observed: `unit/org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt`]. The cluster runs are valid. Each stalled arm had 2 store files and the flusher logged `too many store files(2); delaying flush` [observed: `cluster/<arm>/readings/storefiles-after-seed.txt`, `rs-key-lines.txt`]. The global limit never bound (0 `Blocking updates`) [observed: `rs-key-counts.txt`]. The RS heap was 2 GiB under G1 [observed: `cluster/m8/readings/jmx-agent-start.json`, `cluster-run.log`]. The limit was reached in every stalled arm (FIRSTBUSY) [observed: `writer-lines.txt`].
2. **Readings.** Nothing unusual. The two baselines of each arm differ by ≤ 2.5 KB [observed: `heap-base1/2.json`], so the warm-up arm removed the first-baseline inflation. p1 and p2 agree within 5 KB [observed: `heap-p1/2.json`]. Every FIRSTBUSY ok equals ⌊(B − 256)/1,136⌋ + 1 exactly, with the unit tier's h0 and h [observed: `writer-lines.txt`, `unit/caprow-lines.txt`].
3. **Matched rows.** Unit, B2g row 1, "hFinal in (B, B+h], all 100 extra puts rejected, accepted count ∝ m → Claim confirmed at the operand level". hFinal − B = 208/160/64/1,008 B < h = 1,136, 100/100 rejected, and the ratios are 2.0000/2.0000/2.0003 [observed: `unit/caprow-lines.txt`]. B2g row 2, "(2 MiB, 4) row equals (1 MiB, 8) row": identical accepted count and hFinal [observed: same]. Cluster, B3g row 1, "Plateau at B + ≤ one put, message shows B, Δheap tracks B with slope ≈ 1". The plateau is B + 624/992/592 B, the messages are 16.0/32.0/64.0 M, and the slope is 0.979 [observed: `cluster/analyze.txt`]. B3g row 2, "Product-control run matches m=2 run": identical plateau, Δheap within 0.01 MiB [observed: same]. B3g row 3, "No-stall control never blocks and stays near F": busy 0, 5.16 MiB, 49 flushes [observed: `cluster/ns/…`].
4. **Excluded rows.** Unit: "no RegionTooBusyException within 200000 puts": every m > 0 case was rejected. "hFinal − lastDelta > B": hFinal − 1,136 < B in every case. "hFinal grows during the 100 extra puts": hAfterRejects = hFinal. "accepted count does not scale with m": the ratios are 2.0. "Concurrent overshoot > 8 × 100 × h": 236,352 < 908,800. "m=0 row accepts more than 1 put" (read per A2 as more than 0): it accepted 0 [observed: `unit/caprow-lines.txt`]. Cluster: "region memstore rises well above B with no rejection": ≤ B + 992 B, with rejections. "Rejection message shows a value ≠ F × m": all equal humanSize(F × m). "Plateau same for all m": 16/32/64 MiB. "Region metric near B but Δheap does not scale with B": slope 0.979. "No first_busy …": FIRSTBUSY in every stalled arm [observed: `cluster/analyze.txt`, `writer-lines.txt`].
5. **Observed vs. inferred.** (a) That the 256 B start value is `MutableSegment.DEEP_OVERHEAD` [inferred: AbstractMemStore.resetActive, MutableSegment.java:44-50; consistent with h0 = hAfterFlush = 256 in every case]. (b) That Δheap is the memstore's cells and MSLAB chunks rather than other objects [inferred: the only workload between baseline and p2 is the writer's puts to `blk`; Δheap/B = 0.95–0.97 matches the A8 accounting (pool reuse − 2 MiB, real/accounted per cell < 1); the product control with the same B but a different F gives the same Δheap]. (c) That the rejections come from `checkResources` and not from another limiter [observed: the exception text `Over memstore limit=` is built only in `HRegion.checkResources` (HRegion.java:5125-5129); 0 `Blocking updates`].
6. **Deviations and gaps.** The runbook was followed as amended (A1–A9); there was no deviation during run 1. Gaps: the unit tier reads only the accounting (B2d says so), and the split of Δheap between cell bytes, chunk slack and the reused pool chunk is not observed directly (B3d says so). The concurrent overshoot was tested in the unit tier only, as filed. The Server-level metrics, blockedRequestCount and the no-stall Δheap are recorded only.
7. **Core question.** Usage follows the constraint, and the constraint caps it. The region's memstore accounting stops at B + less than one put. B = F × m tracks the multiplier exactly (ratios 2.0, same-product pairs identical, B = 0 blocks everything) (parts 3, 4). On a real RegionServer the live heap at the cap grows with B at slope 0.98 (15.3 / 30.5 / 62.2 MiB for 16 / 32 / 64 MiB). Every write after the first rejection is refused (ok flat, busy growing) until a flush. With flushes running, the same workload never reaches the cap (parts 1, 3).

**Conclusion (one line):** unit B2g rows 1–2 and cluster B3g rows 1–3 — **confirmed** (both tiers Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt` (Tests run: 2, Failures: 0, Errors: 0). For each arm, re-read `storefiles-after-seed.txt` (`FILES … 2`), the `too many store files(2)` line in `rs-key-lines.txt`, `rs-key-counts.txt` (`Blocking updates: 0`) and `jmx-agent-start.json` (max 2,147,483,648). The freeze (06:58:59 UTC, `FREEZE.txt`) is before the first step (06:59:03 UTC, `chain.log`, epoch 1796885943). |
| 2. Readings | yes | Re-read `heap-base1/2/p1/p2.json` for all five arms (the live_bytes values in §4.1) and `writer-lines.txt` (FIRSTBUSY and RESULT ok identical in every stalled arm). |
| 3. Matched row | yes | Re-read `caprow-lines.txt` (hFinal − B = 208/160/64/1,008/1,008; accepted 923/1,846/3,692/7,385/7,385) and `jmx-regions-plateau.json` for m2/m4/m8/pc (16,777,840 / 33,555,424 / 67,109,456 / 16,777,840). Recomputed the slope by hand from (16, 15.31), (32, 30.51), (64, 62.19): 0.979. |
| 4. Excluded rows | yes | Every Refuted row of B2g/B3g is addressed in part 4 with the reading that rules it out. |
| 5. Observed vs. inferred | yes | (a) Checked against the pinned source (AbstractMemStore.java:89-100, MutableSegment.java:44-50) and the identical h0 = hAfterFlush = 256 B. (b) Held by the product control (same B, F halved → Δheap 15.30 vs 15.31 MiB) and by the no-stall arm, where the same writer for 300 s never reached the cap. (c) Checked: `RegionTooBusyException("Over memstore limit=…")` is built only at HRegion.java:5125-5129. |
| 6. Deviations and gaps | yes | `chain.log`: every step rc = 0; no amendment after the freeze; the frozen analyzers ran unchanged (hashes in `analysis-scripts-at-freeze.sha256`). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | The ceiling follows the knob (unit ratios, cluster plateau and Δheap slope) and the disallow branch fired (exception text, rejected/busy counts, ok flat), as group B requires. |

### 5.2 Run 2?

**No** — decided 2026-12-10. The conclusion rests on observed readings. The inferred parts are backed by controls (product, no-stall). Both tiers agree, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers Confirmed — caps under the frozen design and the frozen analyzers. strict_class = lenient_class = true positive, with no owner call.

**Claim tested:** "For a user-table region, the memstore heap+off-heap accounting, and the RegionServer heap it represents, does not exceed `blockingMemStoreSize = flushSize × hbase.hregion.memstore.block.multiplier` by more than the writes in flight at the moment of crossing. At that point further writes are rejected with `RegionTooBusyException("Over memstore limit=…")` until a flush reduces usage. The plateau scales linearly with the multiplier at fixed flush size, and depends only on the product." (B1)

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps**: B2g rows 1–2. hFinal ∈ (B, B + h] for B = 1, 2, 4, 8 MiB; accepted count doubles with m (2.0000/2.0000/2.0003); (2 MiB, 4) ≡ (1 MiB, 8); 100/100 rejected after the cap; a flush lifts it; m = 0 blocks every write (A2); 8 concurrent batch writers overshoot by 236 KB ≤ 8·100·h | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps**: B3g rows 1–3. Region memstore plateau B + 624/992/592 B at B = 16/32/64 MiB, messages 16.0/32.0/64.0 M, no write accepted after the first rejection; RS live heap Δ 15.31/30.51/62.19 MiB (slope 0.979); product control identical to m = 2; no-stall control never blocks (5.16 MiB, 49 flushes) | caps | run 1 + self-check | 2026-12-10 |

**Positive control:** not required (positive estimate). The no-stall arm is the reference for usage when the cap does not bind.

**Feedback filed:** the case file's section D is written in `case-amended.md` in the work folder, and the amendments A1–A9 are next to the text they change. Applying them to the case file (and the `_INDEX.md` sha256 `922716adfaa8…`) is for the coordinator. Recommendation 10 (the "every write after the first" wording in A3 step 6) is left for stage 3.

