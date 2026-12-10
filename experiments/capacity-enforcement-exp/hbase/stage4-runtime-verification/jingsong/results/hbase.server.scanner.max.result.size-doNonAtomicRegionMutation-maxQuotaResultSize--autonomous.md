# hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous — stage-4 results  <!-- file: results/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.md -->

> **Case:** [`hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10)
>
> **Outcome class:** true positive — estimate `positive`; unit and cluster tiers both Confirmed — caps: the RegionServer chunks a batch Get into Multi RPCs of ≤ L + one action's cell bytes, and the heap it holds for one built response follows L (9.3 MB at 16 MiB … 1,073.8 MB uncapped) ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the
> case file's feedback section is its section D.

Stage-4 worker for queue order 82, node `pc99`, 2026-12-09/10 (node0 EST; pc99 MST; Java/daemon logs UTC). Repo HEAD at
start `68c603871`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | as filed: sha256 `07ec6e22826db5cf406f0fc5a2624314058d1729c68f4c5f32d68e6b95c90cd3` (repo HEAD `68c603871`); after amendments A1–A9 (2026-12-09): sha256 **`24a962ad7d80ce43afea1248f4e184944b029a59ece9b6caad3f800242cb96be`**, frozen 2026-12-09 23:58:40 EST = 21:58:41 MST = 04:58:41 UTC, before any run-1 reading ([`run1/FREEZE.txt`](hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous/run1/FREEZE.txt), frozen copy `run1/case-amended.FROZEN.md`) |
| **Harness** | `../harness/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous/`: `TestO82MultiResponseCap.java` (unit probe + RegionObserver), `unit-run.sh`, `MultiGetProbe.java`, `Hold.java`, `hold.btm.in`, `cluster-run.sh`, `chain.sh`, `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/`, `amend.py`, `freeze.sh`, `push.sh`, `measure-lib.version` |
| **Tiers and values** | unit: L ∈ {256 KiB, 1 MiB, 4 MiB, 100 MiB} online (memstore phase M, flushed phase F), W at 256 KiB, restart control at 1 MiB; cluster: L ∈ {2 GiB (uncapped control), 100 MiB (default), 64 MiB, 16 MiB}, W and online check at 16 MiB |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-09 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RS memory built and held for one Multi response (cell bytes, cellblock) |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 4 values incl. 100 MiB default; B3b 4 values incl. default |
| A. Core question | real resource measured, not only the counter | Partly → Met (A7) | B2d measures response bytes only (heap gap named, A2); B3d's jstat peak OU is GC-timing-dominated with G1 humongous garbage, replaced by a held-response live-heap reading (A7) |
| A. Core question | usage driven to the limit and past it | Met | 25.6 MB / 600 MiB batches ≫ capped L; uncapped control at 100 MiB (unit) / 2 GiB (cluster) |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows |
| B. Logic | prediction stated in numbers | Partly → Met (A1, A3, A9) | W RPC count wrong (3 → 2, A1); responseSize bounds omit the refusal payload (A2); block clause records 2 blocks per Get, so cluster RPC counts 38/10/6 and F "≈ responseSize" were wrong (A3); bands restated |
| B. Logic | every plausible outcome has a row | Met | B2g/B3g incl. "operand capped, actual usage not" |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | counter `exceptions.multiResponseTooLarge` = RPCs − gets; operands at each admitted check (A2) |
| B. Logic | alternative explanations and controls | Met | uncapped control, restart control, phase M vs F, quota off |
| C. Specific | human can follow it | Met | |
| C. Specific | AI can run it without re-deriving | Partly → Met (A4, A6, A8) | `-DargLine`, split policy, ring size, probe timeouts, procedure per arm added |
| C. Specific | knob, values, workload, commands exact | Met | |
| D. Runnable | harness/env prerequisites | Met | node pc99 built 2026-12-07; harness written in step 1 |
| D. Runnable | workload arithmetic reaches the limit | Met (A6) | 4 GiB RS heap for the uncapped 1.61 GB transient; DisabledRegionSplitPolicy (600 MiB would split) |
| D. Runnable | load-bearing citations spot-checked | Met | RSRpcServices 812, 823-851, 935-939, 1425-1431, 2658-2714; RpcServer 463-493; ResponseConverter 300-305; StoreScanner 602-723; CellBlockBuilder; ByteBufferOutputStream 92-108; AsyncRequestFutureImpl 852-855 |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | W sub-case: 2 RPCs, Δ counter 1 (not 3 / "1 or 2") | applied 2026-12-09 (B2f) | arithmetic from the check order |
| A2 | responseSize includes one `MultiActionResultTooLarge` NameBytesPair with a full stack trace per refused action; add an exact per-call instrument (RegionObserver reading the RpcCall operands) | applied (B2d) | the filed "< 270 KB" bounds would fail a correct cap |
| A3 | a Get records its own and the next row's data block, so the block clause binds at L/(2b); RPC counts banded as [cell-clause, block-clause] ranges | applied (B2f, B3f) | StoreScanner loop order |
| A4 | unit runbook: copy-source.sh, no install, no `-DargLine`, LargeTests, warm-up arm, restart control as 2nd Maven run | applied (B2e) | lessons o2/o7/o43 |
| A5 | unit band table + verdict mapping + script | applied (B2f/B2g) | analysis-script freeze |
| A6 | cluster env: 4 GiB RS, HBASE_OPTS G1, DisabledRegionSplitPolicy, ring 4096, large log via Admin API, probe timeouts | applied (B3a) | runnable as written |
| A7 | memory instrument: Byteman hold after setResponse + measure-lib live-heap `[B` Δ; cellblock capacity s·2^ceil(log2 n) | applied (B3d) | peak OU unbandable from source |
| A8 | C=4 only at 16 MiB; optional pool-enabled pass not run; per-arm procedure | applied (B3b/B3e) | uncapped C=4 can only OOM |
| A9 | cluster band table + verdict mapping + script | applied (B3f/B3g) | analysis-script freeze |
| R1 | stage 3: count the refusal payload and the 2-block Get when predicting Multi response sizes | left for stage 3 | |

**Analysis scripts at freeze** (sha256 in [`run1/analysis-scripts-at-freeze.sha256`](hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous/run1/analysis-scripts-at-freeze.sha256); known-answer run [`run1/known-answer-results.txt`](hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous/run1/known-answer-results.txt)):

| File | sha256 (first 16) | Known-answer input | Expected | Actual |
|---|---|---|---|---|
| `analyze_unit.py` | see sha file | u1 real pre-freeze instcheck (40 rows) | Confirmed | Confirmed - caps |
| | | u2 a call with 9 admitted / 590,103 B at 256 KiB | Refuted | Refuted |
| | | u3 counter off by one + malformed LL line | Partial | Partial (U-B3, U-B4) |
| | | u4 restart input missing | Partial | Partial (missing input) |
| `analyze_cluster.py` | see sha file | c1 real pre-freeze cluster instcheck (40 rows, 2 GiB + 4 MiB, hold, W, online) | Confirmed | Confirmed - caps |
| | | c2 record with cell part ≥ 2L | Refuted | Refuted |
| | | c3 empty counter JSON (failed JMX read, NA) + malformed line | Partial | Partial (C-B3) |
| | | c4 held heap of a capped arm outside its band | Partial | Partial (C-B4) |

Both analyzers were also run end to end on the real pre-freeze instchecks (`run1/prefreeze/`), which exercised every band
once (each arm, the hold, a rejection chain, W, online); the values were checked by hand against where HBase writes them
(large log via Admin API, IPC `/jmx`, live histogram). measure-lib version in `harness/measure-lib.version`
(jvm.py `7905186297cf…`). One known-answer test was corrected before the freeze (its own regex hit a `CALL` line, and a
+40 MB mutation crossed the refutation threshold); the analyzers were not changed.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-09 21:58–22:17 MST (2026-12-10 04:58–05:17 UTC) |
| Node | `pc99` (CloudLab `node4`, experiment `jason92-326665`), 32 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` |
| Maven (instead of Ant) | 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:<run>/src` from repo `68c603871` (rel/2.6.7); distribution copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) |
| Case-file commit / harness | `68c603871` / harness in this folder (not committed by the worker) |
| Storage | `/mydata` (local) |
| Full logs | `pc99:/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1/` (unit/, cluster/{instcheck,run}/logs incl. RS GC logs, chain/) |

## 3. Runbook defects

None that affected a reading. One teardown defect: `cluster-run.sh` stops ZooKeeper 5 s after `master stop
--shutDownCluster`, before the master exits, so the master loops reconnecting to ZK and was killed by the script's fallback
after 180 s (instcheck and run, after all readings; nothing left running). Fix for later cases: wait for the master pid
before stopping ZK.

## 4. Run 1

**Scope:** both tiers, all values. **Command log:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/main/readings.txt`, `run1/unit/restart/readings.txt`, analysis `run1/unit/analysis-unit.txt`; surefire Tests run 1, Failures 0, Errors 0 in both runs)

| Arm | Multi RPCs (pred.) | admitted per call | max cell bytes / call | max responseSize | Δ multiResponseTooLarge | Bands |
|---|---|---|---|---|---|---|
| M 256 KiB | 100 (100) | 4 | 262,268 | 559,190 | 99 | PASS |
| M 1 MiB | 25 (25) | 16 | 1,049,072 | 1,337,510 | 24 | PASS |
| M 4 MiB | 7 (7) | 64 ×6, 16 | 4,196,288 | 4,449,206 | 6 | PASS |
| M 100 MiB (control) | 1 (1) | 400 | 26,226,800 | 26,231,077 | 0 | PASS |
| R 1 MiB (restart) | 25 (25) | 16 | 1,049,072 | 1,337,510 | 24 | PASS |
| W 256 KiB | 2 (2) | 1, 2 | 4,196,352 (wide row alone) | 4,197,867 | 1 | PASS |
| F 256 KiB | 200 ([100,200]) | 2 | 131,134 | 431,524 | 199 | PASS (block bytes/call 262,257) |
| F 1 MiB | 50 ([25,50]) | 8 | 524,536 | 820,854 | 49 | PASS (1,049,025) |
| F 4 MiB | 13 ([7,13]) | 32 | 2,098,144 | 2,376,950 | 12 | PASS (4,196,096) |
| F 100 MiB | 1 | 400 | 26,226,800 | 26,231,077 | 0 | PASS (52,451,201) |

All 400 (3) results correct in every arm; effective L by reflection = applied L; no Get outside an RpcCall. The refusal
payload is 749.8–752.7 B per refused action (first records: (559,190 − 262,268)/396 etc.).

**Cluster tier** (`run1/cluster/out/`, analysis `run1/cluster/analysis-cluster.txt`; every get call valid)

| L | Observable | Reading | Evidence |
|---|---|---|---|
| 2 GiB | RPCs per get 600 / 200 | 1 / 1 | `probe-g600-L2147483648.txt`, `probe-g200-…` |
| 2 GiB | responseSize | 629,170,677 (600 rows) / 209,723,477 (200 rows) | same |
| 2 GiB | held `[B` Δ (first RPC, hold) | **1,073,804,640 B** (band [1,071.7, 1,082.2] MB) | `heap-base/held-L2147483648.json` |
| 2 GiB | Δ counter | 0 (expected 0) | `jmx-ipc-c{0,1}-L2147483648.json` |
| 100 MiB | RPCs per get 600 / 200 | 12 / 4 (ranges [6,12] / [2,4]) | `probe-*-L104857600.txt` |
| 100 MiB | max responseSize | 53,630,764 | same |
| 100 MiB | held `[B` Δ | **67,524,744 B** (band [65.0, 147.1] MB) | `heap-*-L104857600.json` |
| 100 MiB | Δ counter | 81 (= records − gets) | `jmx-ipc-*-L104857600.json` |
| 64 MiB | RPCs per get 600 / 200 | 19 / 7 | `probe-*-L67108864.txt` |
| 64 MiB | max responseSize | 34,767,585 | same |
| 64 MiB | held `[B` Δ | **34,408,704 B** (band [31.5, 80.2] MB) | `heap-*-L67108864.json` |
| 64 MiB | Δ counter | 138 (= 138) | |
| 16 MiB | RPCs per get 600 / 200 / 600 ×4 threads | 75 / 25 / 75 | `probe-*-L16777216.txt` |
| 16 MiB | max responseSize (N = 600 and 200) | 9,600,538 / 8,534,358 | same |
| 16 MiB | held `[B` Δ | **9,275,960 B** (band [6.29, 30.0] MB) | `heap-*-L16777216.json` |
| 16 MiB | Δ counter | 2,044 (= 2,044) | |
| 16 MiB | W `get([wide, r0000])` | 2 RPCs, first 67,111,678 B (the 64 MiB row) | `probe-wide-L16777216.txt` |
| online | 2 GiB → `update_config` → 16 MiB | 1 RPC → 75 RPCs per get; `/conf` 16777216 | `probe-online-{pre,post}.txt`, `rs-conf-online-post.txt` |
| recorded only | VmHWM after arm | 4.91 GB / 3.63 GB / 2.53 GB / 1.58 GB (2 GiB / 100 / 64 / 16 MiB) | `cluster-run-run.log` PROC lines |
| recorded only | NMT Internal during hold − baseline | +8.4 MB, identical in every arm (so not the response; the response is not yet off heap at the hold point) | `direct-*.json` |
| recorded only | time of `get 600 1 5` | 132.5 s uncapped vs 20–27 s capped | probe GET lines |

### 4.2 Conclusion and logic

1. **Validity** — valid. Every capped arm reached and passed L (RPC chains, counter > 0) [observed: `analysis-unit.txt`,
   `analysis-cluster.txt`]; effective L read by reflection (unit) and from RS `/conf` (cluster) equals the applied value
   [observed: `readings.txt` effL, `rs-conf-*.txt`]; quotas off (`quotaEnabled=false`) [observed: `readings.txt` REGIONS];
   one region (DisabledRegionSplitPolicy; `COMPACTED regions=1`) [observed: `load.txt`]; all rows correct [observed].
2. **Readings** — nothing contradicts. Two source-predicted effects dominate: the block clause trips first on flushed data
   (k_blk = L/(2b)), and the refusal payload (~750 B per refused action) is a visible share of small responses
   [observed: `readings.txt` F block bytes, LL lines].
3. **Matched rows** — B2g "Per-RPC max responseSize ≤ L + 65,567 + small overhead [amended: + refusal payload] for every
   L < batch, and RPC count ≈ ceil(400/k)": U-B1…U-B6 all PASS, cell bytes per call 4/16/64 × s exactly. Plus "100 MiB run:
   one RPC of ≈ 26.2 MB" and "W: one RPC ≈ 4.2 MB". B3g "Capped runs: max ResponseSize ≤ L + 1.05 MB, independent of N;
   heap … peaks scale with L, not with the batch": max responseSize 9.6 / 34.8 / 53.6 MB at 16 / 64 / 100 MiB, the same
   order for N = 200; held heap 9.3 / 34.4 / 67.5 MB vs 1,073.8 MB uncapped [observed: `analysis-cluster.txt`]. Plus the
   2 GiB positive control (one 629 MB response, 1.07 GB held) and W (67.1 MB at 16 MiB).
4. **Excluded rows** — "multi record well above L + one row" (Refuted): max cell bytes per call ≤ L + s in every capped
   unit arm; no cluster record's cell part ≥ 2L. "RPC count the same for all L" (Refuted): 100/25/7/1 and 1/12/19/75.
   "Fewer than 400 results": none. "Operand capped, actual usage not": held heap follows L. "Heap noise ≥ differences":
   held-heap Δs differ by 3.6× to 116×. "Phase F tripping much earlier": it trips at about half the cell count, as A3
   predicted — a reading about the operand, not a refutation.
5. **Observed vs. inferred** — inferred: that the held `[B` Δ is the cellblock (+ pb buffer/ByteStrings) [inferred: it
   matches cap(k) = s·2^ceil(log2 k) to within 0.9 MB: 8s = 8.39 MB, 32s = 33.55, 64s = 67.11, 1024s = 1,073.77 MB, and
   the uncapped arm has no refusals]; that 2 blocks are recorded per Get [inferred from F blockBytes = 2 × admitted ×
   65,564 B, e.g. 52,451,201 at 400 rows].
6. **Deviations and gaps** — amended instruments (A2, A7) replace jstat peaks; C = 4 at 2 GiB and the pool-enabled pass not
   run (A8); the unit tier measures response bytes, not heap. The held reading covers the response *built* (before Netty);
   the direct copy Netty makes for the socket write is not measured (would add ~1× response size transiently).
7. **Core question** — Yes. Varying L moves the per-call response size and the heap one Multi response holds in step with
   L (parts 3, 5), the disallow branch fired once per chunked call (counter = RPCs − gets, part 3), and with the cap off the
   same workload builds one 629 MB response holding 1.07 GB of heap (part 3). The cap is per call (C = 4 → four capped
   chains) and soft by one action (W).

**Conclusion (one line):** unit B2g "claim holds" row — confirmed; cluster B3g "claim holds" row — confirmed.

## 5. Self-check of run 1 — AI

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read `run1/unit/main/readings.txt` ARM lines (effL = L, correct = 400, noCall = 0), `rs-conf-*.txt`, `load.txt` |
| 2. Readings | yes | re-read F LL blockBytes and the first LL record per M arm (payload 749.8–752.7 B/refused action) |
| 3. Matched row | yes | `analysis-unit.txt` and `analysis-cluster.txt` both end in Confirmed with every band PASS; held Δ values re-read from `heap-held-*.json` minus `heap-base-*.json` |
| 4. Excluded rows | yes | no FAIL/NA line in either analysis file |
| 5. Observed vs. inferred | yes | cap(k) arithmetic re-done: 8 × 1,048,607 = 8,388,856 vs 9,275,960 (+0.89 MB = 592 refusals × ~1.5 KB pb+ByteString); 1024 × 1,048,607 = 1,073,773,568 vs 1,073,804,640 |
| 6. Deviations and gaps | yes | all amendments dated before the freeze: freeze epoch 1796878720 (`run1/FREEZE.txt`), run 1 started at epoch 1796878722 (`run1/chain.log`); pre-freeze instcheck outputs are kept apart in `run1/prefreeze/` |
| 7. Core question | yes | |

### 5.2 Run 2?

**No** — 2026-12-10. Both tiers settled with every frozen band passing and exact (not borderline) readings; no part
rests on an unchecked inference.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive.

**Claim tested (B1):** for non-atomic batch Gets, the bytes of results one `multi` RPC accumulates and sends back stay at or
below L + one row whatever the batch size; with L at or above the batch the response (and the RS memory it takes) grows
with the batch.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed (B2g "claim holds": per-call cell bytes 262,268 / 1,049,072 / 4,196,288 B = k·s ≤ L + s; RPCs 100/25/7/1; counter = RPCs − 1; restart control identical) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | Confirmed (B3g "claim holds": RPCs per 600-get 75/19/12/1; held response heap 9.3 / 34.4 / 67.5 MB vs 1,073.8 MB uncapped; online update_config 1 → 75) | caps | run 1 + self-check | 2026-12-10 |

**Findings beyond the verdict.** (1) Each refused action returns a `MultiActionResultTooLarge` with its full stack trace
(≈ 750 B per action here): the response's refusal payload grows with the batch, not with L — at 256 KiB the 400-get
response was 559 KB (2.1 L). (2) On flushed data the block clause binds at about half the cell clause, because a Get records
its own and the next row's block: at the default 100 MiB a Multi returns ≈ 50 MB of 1 MiB rows. (3) The cellblock buffer
grows by doubling, so the held heap is s·2^ceil(log2 k): 1.07 GB for a 629 MB uncapped response; the default 100 MiB
still allows a 128·s (134 MB) buffer per call when the block clause does not bind first.

**Feedback filed:** case-amended.md section D (in the work folder; the coordinator files it).
