# replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous — stage-4 results  <!-- file: results/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md -->

> **Case:** [`replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10)
>
> **Outcome class:** true positive (lenient; strict class undetermined) — stage-3 estimate `positive`; the cluster tier is Confirmed — caps (counter, held WAL entries and live heap plateau at L + < 3 entries for L = 8/32/64 MiB, CTRL at the structural 9 × 16 MiB); the unit tier's counter follows L in every case but the frozen script reads Not confirmed because a WARN band for L16M was wrong from source (owner call 1).
>
> **Agent:** autonomous. "§9a" means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the case file's feedback section is section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/`](replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/) (paths below written `run1/...`). Full raw logs: `pc75:/mydata/jingsong-s4-hbase/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit-run1/` (`logs/`, `unit/`, `cluster/`; 4.7 MB after trimming).
Node `pc75`, Ubuntu 22.04.2, kernel 5.15.0-203-generic, OpenJDK 1.8.0_514, Maven 3.6.3, repo HEAD `f05724543`.
As-filed sha256 `e3bd675c191620e4f22ee1b933617b80e111f8ae227032aab4ed3ba71afe1692`; frozen sha256 `c23d7a162187208a5f080e03164c4ed46ff00b1a1ad0c803eade8e5a179bf803`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Case file as filed at repository commit `463ee7d55` (sha256 `e3bd675c191620e4f22ee1b933617b80e111f8ae227032aab4ed3ba71afe1692`; repo HEAD at the run `f05724543`). Amended A1–A7 (2026-12-10, before any frozen-design reading was inspected); **frozen sha256 `c23d7a162187208a5f080e03164c4ed46ff00b1a1ad0c803eade8e5a179bf803`** ([`run1/case-amended.FROZEN.md`](replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/freeze.txt)) |
| **Harness** | [`../harness/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/`](../harness/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/): `TestTotalBufferQuotaCap.java` (B2e as amended A2), `run-unit.sh`, `check-unit.py`, `run-cluster.sh`, `check-cluster.py`, `chain.sh`, `measure-lib.version`, `known-answer/` (not yet committed; the coordinator files it) |
| **Tiers and values** | Unit (B2): L = 1 MiB, 4 MiB, 16 MiB, control 1 GiB (above the structural 24 MiB), overshoot BIG (L = 1 MiB, 2 MiB entries); three repetitions. Cluster (B3): L = 8 MiB, 32 MiB, 64 MiB, control CTRL = key absent (256 MiB default, above the structural 144 MiB); B0 as the peers-disabled phase of every arm (A6); C2 not run |
| **Audit bottom line** | **Ready after amendments** — 2026-12-10 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RS heap held by read-but-unshipped WAL entries (estimate `heapSize`) |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 1/4/16 MiB + 1 GiB; B3b: 8/32/64 MiB + default 256 MiB (CTRL) |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B3d: live histogram Total and `WAL$Entry` count; unit tier counter only (gap named in B2d) |
| A. Core question | usage driven to the limit and past it | Partly → Met after A6 | B3c/B3e: with the peers enabled during the load, readers tailing the WAL cut batches when they catch up (`ReplicationSourceWALReader.java:262-270`), so the limit and CTRL might not be reached; A6 writes first, enables after |
| B. Logic | each step says what it establishes | Met | B2g/B3g tables, B2h/B3h |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A3/A7 | B2f/B3f ranges; heap and WARN bands made exact (A3, A7); L8 heap "within noise" made recorded-only |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g include refuted, flat, counter-capped-heap-grows, not reached, control failed |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | WARN lines of `checkBufferQuota`; three L values plus control |
| B. Logic | alternative explanations and their controls | Met | CTRL (structural bound), B0, flush, two histograms |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f, B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | paths, `mvn install`, JMX grep (A1, A4, A7) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | plateau definition and sampling made exact (A3, A7) |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | test code given; distribution on the node |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met after A6 | 270 MB backlog ≥ 144 MiB; RS 3 GiB |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ReplicationSourceManager.java:224-225, 990-1033`; `ReplicationSourceWALReader.java:100-110, 136-228, 277-284`; `WALEntryBatch.java:179-183`; `HBaseInterClusterReplicationEndpoint.java:214-228, 504-516`; `ReplicationSourceShipper.java:100-106` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Run from a `copy-source.sh` copy, no `mvn install`, exact surefire command, 3 reps (A1) | A1, 2026-12-10 | environment rules |
| 2 | `stubOnly` mocks, labelled peer ids, drain-then-release, extra RESULT fields, instcheck cases (A2) | A2, 2026-12-10 | harness defects; the drain order could make `drainedBytes` exceed `plateau2` for a harness reason |
| 3 | Exact unit bands and row mapping (A3) | A3, 2026-12-10 | B2f gave ranges, not a pass/fail rule |
| 4 | Paths, distribution copy, `HBASE_OPTS` set (G1 vs. CMS conflict) (A4) | A4, 2026-12-10 | runnable as written |
| 5 | MSLAB off on the source RS, one region, compaction quiet before baseline (A5) | A5, 2026-12-10 | chunk pool keeps freed chunks live (`MemStoreLAB.java:64`) |
| 6 | Write with peers disabled, enable afterwards; B0 = pre-enable phase of every arm (A6) | A6, 2026-12-10 | batch cut on catch-up would keep the limit from being reached |
| 7 | Exact cluster instruments and bands; JMX grep pattern corrected (A7) | A7, 2026-12-10 | B3d's pattern never matches the servlet's JSON (found by the pre-freeze instcheck) |
| 8 | B2f predicts the WARN line for L16M ("same"); in source a reader that closes its batch at the quota and finds its queue full blocks in `put` and never reaches `checkBufferQuota` (`ReplicationSourceWALReader.java:183`, `:149`) | **Not seen at audit**; found by run 1 (§4.2) | left for stage 3 / owner call |

**Pre-freeze instrument checks** (not frozen arms): unit `ICQ`/`ICC` all bands PASS; cluster instcheck #1 found the JMX
grep defect (A7), instcheck #2 (L = 8 MiB, 4 × 1,000 rows) read plateau 8,401,164 B, 419 WARN lines, ΔEntries 998,
8,418 B/entry, Δheap/counter 1.128. **Deviation before the freeze:** the first unit instcheck launch ran the five
frozen-design cases by mistake (`CAPPROBE_MODE` not exported); its output was moved unread to
`$R/unit/prefreeze-accidental/` with a SHA256SUMS file (only the surefire summary and an aggregate WARN count were seen)
and every case was run again after the freeze.

**Analysis scripts at freeze** (sha256; [`run1/freeze.txt`](replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/freeze.txt)):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `check-unit.py` | `5076878e4581387bcaa9f54605551fa3e3b9ebd2b1bf57efa60c5af0fe000d91` | pass → confirmed / confirmed; refuted (L4M at CTRL, malformed line) → refuted-quota / refuted-quota; not reached + missing case → not confirmed / incomplete; real unit instcheck → confirmed / confirmed |
| `check-cluster.py` | `e39a92fdc705afb6506ec55419d279b8d9f77e059ec5a1dad0751292692e803d` | pass-L64 (NA sample) and pass-CTRL → confirmed / confirmed; refuted-L64 → refuted / refuted; notreached-L32 → not-reached / not-reached; heap-L64 → refuted-heap / refuted-heap; missing histogram → incomplete / incomplete; summary in/out of order → confirmed / relations-failed; real cluster instcheck #2 → all bands read the right values (flat band FAIL only from the instcheck's 60 s window) |
| `run-unit.sh` | `0eac499cd4ffb6b061d2e5546c314c020dc62143b42c8af23cd5dff7bdac1f56` | — |
| `run-cluster.sh` | `079cc99cb1fd06c4c5e1a24984e1e2b240ba93af1c6eec624038fad090b38e84` | — |
| `TestTotalBufferQuotaCap.java` | `9fbfbc0e0a37d3e12e1482ffc6ae80e8e947251b930a60789f8ab880df7bae7b` | — |
| measure-lib | `jvm.py` `7905186297cf…`, `JmxAttach.java` `1a1f993cd366…`, `systems.json` `1c1b295a6963…` | library's own validation |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (node shells MST; session node EST; HBase logs UTC) |
| Node | `pc75` (CloudLab `node3` of `jason92-326665`, 40 cores, 125 GiB) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Apache Maven 3.6.3 (unit tier); no build for the cluster tier (distribution copy) |
| Local source copy | `copy-source.sh pc75:$R/src` from `systems/hbase/source/` (rel/2.6.7) at repository commit `f05724543` |
| Case-file commit / harness | `463ee7d55` / harness in this folder (uncommitted at run time) |
| Storage | `/mydata` on pc75 (local); `$R` = `/mydata/jingsong-s4-hbase/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit-run1` |
| Full logs | `pc75:$R/logs/`, `pc75:$R/unit/`, `pc75:$R/cluster/` |
| Heap | unit: surefire `-Xmx3g` (`-Dsurefire.Xmx=3g`), Parallel GC; cluster source RS `-Xms3g -Xmx3g -XX:+UseG1GC`, masters `-Xmx1g`, ZK `-Xmx512m`, sink RS `-Xmx1g` (set explicitly, not the 30 GiB default) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| 1 | pre-freeze instcheck | B3d counter | the filed grep `'"source.walReaderEditsBufferUsage" : [0-9]*'` never matches (`"name": value`) | pattern `' *: *'` | before the freeze, 2026-12-10 | A7 |

None during run 1.

## 4. Run 1

**Scope:** unit tier, all five cases, three repetitions (rep1–rep3, 03:30–03:38 EST); cluster tier, arms L8, L32, L64,
CTRL in one chain (`harness/chain.sh`, from 01:35 MST). **Command logs:**
[`run1/unit/rep1/run-unit-run-rep1.out`](replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/unit/rep1/run-unit-run-rep1.out),
[`run1/cluster/run-cluster-run.out`](replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous/run1/cluster/run-cluster-run.out).

### 4.1 Readings

**Unit tier** (identical in all three repetitions except `released`/`afterRelease`, which depend on reader 0's first
batch; s = 8,387 B for V = 8,192, 2,097,347 B for BIG; surefire `Tests run: 7, Failures: 0, Errors: 0, Skipped: 2` in each
repetition — the two skipped are the instcheck cases)

| Case | Reading (rep1; rep2, rep3 equal unless noted) | Frozen band (A3) | Result | Evidence |
|---|---|---|---|---|
| L1M (L = 1,048,576) | plateau = max = plateau2 = max2 = 1,073,536 (L + 24,960 = L + 2.98 s); drained 1,073,536 B in 5 batches, 128 entries; finalUsed 0; released 335,480 (318,706; 419,350) | [L, L + 3s] = [1,048,576, 1,073,737] | PASS | `run1/unit/rep*/check-unit.out`, `result-lines.txt` |
| L1M | WARN lines `peer=L1M-p<k>` 1,140 (570/285/285), usage printed 1,073,536 B > limit 1,048,576 B | > 0 | PASS | `run1/unit/rep1/warn-count-by-peer.txt` |
| L4M (L = 4,194,304) | plateau = plateau2 = 4,218,661 (L + 24,357); drained = plateau2; finalUsed 0; WARN 1,164 | [4,194,304, 4,219,465]; WARN > 0 | PASS | same |
| L16M (L = 16,777,216) | plateau = max = 16,799,161 (L + 21,945); plateau2 = max2 = 16,782,387 (L + 5,171); drained 16,782,387 B, 6 batches, 2,001 entries, largest batch 501 entries; finalUsed 0 | [16,777,216, 16,802,377] | PASS | same |
| L16M | **WARN lines with `peer=L16M-p<k>`: 0** (all three repetitions) | > 0 | **FAIL** | `run1/unit/rep*/warn-count-by-peer.txt` (no L16M row) |
| CTRL (L = 1 GiB) | plateau = plateau2 = 25,211,322 (6·cap + 45,498 = 6·cap + 5.4 s); 6 batches, 3,006 entries (501 each); WARN 0 | [25,165,824, 25,216,146]; batches 6; WARN 0 | PASS | same |
| BIG (L = 1 MiB, s = 2,097,347) | plateau = max = 6,292,041 = 3 s; plateau2 = 4,194,694 = 2 s; 1 entry per batch; drained = plateau2; WARN 1,716 | k·s, k ∈ {1,2,3}; 1 entry/batch | PASS | same |
| all | plateau L1M < L4M < L16M < CTRL: 1,073,536 < 4,218,661 < 16,799,161 < 25,211,322 | monotone | PASS | same |
| frozen script | `BANDS failed=1`, `ROW not-reached` (each repetition) | — | — | `run1/unit/rep*/check-unit.out` |

**Cluster tier** (one run per arm; source RS 3 GiB G1; 3 peers to a sink cluster whose RS is stopped
(`/hbase-sink/rs` = `[]`); 4 × 8,000 PE rows of 8,192 B written with the peers disabled, ≈ 266 MB of WAL in
`WALs/` at the end of every arm; then the peers enabled and observed 120 s)

| Capacity value | Run | Observable | Reading | Frozen band (A7) | Evidence |
|---|---|---|---|---|---|
| all arms | B0 (peers disabled, after flush) | counter samples before enable | 0 in all 22 samples of each arm | = 0 | `run1/cluster/<arm>/used.csv`, `check-cluster.out` |
| all arms | B0 | WAL$Entry live instances | 0 | ≤ 10 | `hist-b0-a.json` |
| L8 (8,388,608) | A | counter plateau (median of last 12; all 12 equal) | **8,401,164** (L + 12,556) | [8,388,608, 8,414,708] PASS | `L8/check-cluster.out` |
| L8 | A | ΔWAL$Entry; counter/ΔEntries | 998; 8,418.0 B | [8,200, 8,700] PASS | same |
| L8 | A | Δheap (histogram Total) / counter | 10,235,344 B; 1.218 | recorded only | same |
| L8 | A | WARN lines (`peer=1/2/3`) | 600 (200 each), usage 8,392,746–8,401,164 B | > 0 PASS | `L8/warn-summary.txt` |
| L32 (33,554,432) | A | counter plateau | **33,562,566** (L + 8,134) | [33,554,432, 33,580,532] PASS | `L32/check-cluster.out` |
| L32 | A | ΔEntries; counter/ΔEntries | 3,987; 8,418.0 B | PASS | same |
| L32 | A | Δheap / counter | 36,838,080 B; **1.098** | [0.75, 1.25] PASS | same |
| L32 | A | WARN lines | 601 | > 0 PASS | `L32/warn-summary.txt` |
| L64 (67,108,864) | A | counter plateau | **67,133,550** (L + 24,686) | [67,108,864, 67,134,964] PASS | `L64/check-cluster.out` |
| L64 | A | ΔEntries; counter/ΔEntries | 7,975; 8,418.0 B | PASS | same |
| L64 | A | Δheap / counter | 72,708,272 B; **1.083** | [0.75, 1.25] PASS | same |
| L64 | A | WARN lines | 597 | > 0 PASS | `L64/warn-summary.txt` |
| CTRL (key absent, 256 MiB) | control | counter plateau | **151,069,428** (9 × 16 MiB + 74,484) | [150,994,944, 151,073,244] PASS | `CTRL/check-cluster.out` |
| CTRL | control | ΔEntries; counter/ΔEntries; WALEntryBatch live | 17,946; 8,418.0 B; 10 (1 at baseline: 9 held = 3 per peer) | PASS | same |
| CTRL | control | Δheap / counter | 161,857,392 B; **1.071** | [0.75, 1.25] PASS | same |
| CTRL | control | WARN lines | 0 | = 0 PASS | `CTRL/warn-summary.txt` |
| all | relations | plateau; ΔEntries | 8.40 M < 33.6 M < 67.1 M < 151.1 M; 998 < 3,987 < 7,975 < 17,946 | monotone PASS | `run1/cluster/summary.out` |
| all | recorded | histogram noise (b0-b − b0-a; b − a) | −2.4 to −2.7 KB; −2.1 to −3.9 KB | — | `check-cluster.out` |
| all | recorded | Δ`[B` bytes | 8.46 M, 33.4 M, 66.8 M, 150.1 M (0.99–1.01 × counter) | — | `hist-*.json` |

Frozen script: every arm `BANDS failed=0`, `ROW confirmed`; summary `ROW confirmed`.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity.** Valid: every case reached its limit or its structural bound (plateaus at or above L; CTRL at 6·cap)
   [observed: `run1/unit/rep*/check-unit.out`]; `nb.batches` 1, `size.capacity` 4 MiB, `sleepforretries` 10 ms as set in
   the class [observed: `harness/TestTotalBufferQuotaCap.java`, RESULT `cap=4194304`]; surefire 7 run, 0 failures, 0
   errors, 2 skipped (instcheck cases) in each repetition [observed: `run1/unit/rep*/…TestTotalBufferQuotaCap.txt`].
2. **Readings.** All bands but one pass in all three repetitions; the counter readings are identical across
   repetitions. The one miss: **no WARN line for L16M** in any repetition [observed: `run1/unit/rep*/warn-count-by-peer.txt`].
   Its cause is in the source, not the instrument: at L16M every reader has its first 4 MiB batch in its queue
   (capacity 1) when the shared counter crosses L; `acquireBufferQuota` returns `newBufferUsed >= L`
   (`ReplicationSourceManager.java:995`), the second batch closes early, and the reader blocks in
   `entryBatchQueue.put` (`ReplicationSourceWALReader.java:183`) — it never loops back to `checkBufferQuota` (`:149`),
   where the WARN is printed. After the release cycle reader 0 does pass the check with usage below L and stops again
   at the acquire side. [inferred: source trace + `drainedEntries` 2,001 vs CTRL's 3,006 and `plateau` 16,799,161 vs
   CTRL 25,211,322: the second batches closed before 4 MiB, which only the quota return does.] The WARN band for L16M
   was therefore wrong at the audit (B2f said "same" for L16M); see owner call 1.
3. **Matched row (frozen mapping, strict).** `check-unit.py` gives `ROW not-reached` (A3: "no WARN → limit not reached
   (Not confirmed)") in all three repetitions → **Not confirmed**. Read against B2g's table itself, every row's
   condition is that of the first row ("each quota case plateaus in [L, L + R·s], CTRL at ≈ 24 MiB, drainedBytes ==
   plateau2 — claim confirmed at the mechanism level") [observed: §4.1], which is the lenient reading.
4. **Excluded rows.** Refuted (quota plateau well above L + R·s): max ≤ L + 3s in every quota case. Limit not reached
   (plateau below L): every plateau ≥ L. CTRL failed: 25,211,322 in band, 6 batches. Accounting mismatch: drained =
   plateau2, finalUsed 0 everywhere. BIG > 3s: 3s at most, 1 entry per batch. Release broken: plateau2/max2 in band
   after each release, released > 0 [observed: `check-unit.out`].
5. **Observed vs. inferred.** Inferred: why L16M logs no WARN (source trace in part 2).
6. **Deviations and gaps.** Counter only (no heap) by design (B2d). The pre-freeze accidental execution of the five
   cases (§1) was not read before the freeze; its post-freeze reading agrees with run 1 (BIG ended at k = 2 there, 3
   here; both in band) [observed: `run1/prefreeze/accidental-result-lines.txt`].
7. **Core question.** The counter follows L (1.07 M, 4.22 M, 16.8 M against L = 1, 4, 16 MiB) and is set by
   `size.capacity` when L is above the structural bound (25.2 M at L = 1 GiB); the quota caps buffered usage at
   L + ≤ 3 entries, and the overshoot is one entry per reader (BIG: up to 3 × 2 MiB at L = 1 MiB).

**Conclusion (one line):** B2g row 1 conditions all hold, but the frozen A3 WARN band for L16M fails → **Not confirmed
(strict, frozen script)**; **Confirmed — caps** under owner call 1 (lenient).

**Cluster tier**

1. **Validity.** Valid: the source RS ran with the arm's L (`conf-src-hbase-site.xml` of each arm), `size.capacity`
   16 MiB, MSLAB off; three sources started and were disabled before the load [observed: `run1/cluster/<arm>/
   disable-peers.txt`, `rs-replication-lines.txt`]; the sink had no RS (`sink-rs-znode.txt` = `[]`); PE wrote 32,000
   rows (`pe.log`); the WAL backlog was ≈ 266 MB in every arm (`du.txt`); every limit was reached (plateau ≥ L, WARN
   lines in every quota arm).
2. **Readings.** Nothing unusual. The counter per held entry is the same 8,418 B in all arms; histogram noise is
   ≈ 3 KB. Heap per held entry is 9.0–10.3 KB (1.07–1.22 × the counter); the extra is the object overhead the counter
   omits (≈ 0.6 KB/entry: `WALKeyImpl`, two `TreeMap`s, `ArrayList`s, `Pair`, `Long`) plus ≈ 1.1 MB that does not grow
   with L [inferred: linear fit of L32..CTRL Δheap against ΔEntries].
3. **Matched row.** B3g row 1: "Plateau within [L, L + 3s] for L8/L32/L64, CTRL ≈ 144 MiB, WAL$Entry and heap delta
   track the counter — claim confirmed" — plateaus L + 12.6 KB, + 8.1 KB, + 24.7 KB; CTRL 144 MiB + 74 KB; ΔEntries ×
   8,418 B = counter; Δheap/counter 1.10, 1.08, 1.07 [observed: §4.1].
4. **Excluded rows.** Not enforced: L64 plateau 67.1 M vs CTRL 151.1 M, and every quota arm's plateau stayed flat
   (max − min 0 over the last 60 s) while 266 MB of WAL remained unread. Counter capped but heap not: Δheap/counter
   ≤ 1.22, bytes per entry 8,418. Limit never reached: plateaus ≥ L. CTRL failed: in band. C2 (release): not run (A6).
5. **Observed vs. inferred.** The split of Δheap into per-entry and fixed parts (part 2) is inferred; no band uses it.
6. **Deviations and gaps.** B0 is a phase of each arm instead of a separate run, and the peers were enabled after the
   load (A6, before the freeze). C2 not run. One run per arm.
7. **Core question.** On a real RS with a stuck peer, the buffered counter and the live heap of held WAL entries stop
   at L plus less than three entries for L = 8, 32 and 64 MiB, while the 266 MB backlog stays on disk; with L above
   the structural bound, the plateau is set by `size.capacity` (9 batches) instead. The quota caps the RS heap held by
   replication readers.

**Conclusion (one line):** B3g row 1 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read `run1/unit/rep1/result-lines.txt` (cap, N, V), surefire summaries; `run1/cluster/*/conf-src-hbase-site.xml` (quota values, key absent in CTRL), `sink-rs-znode.txt`, `disable-peers.txt` |
| 2. Readings | yes | `warn-count-by-peer.txt` of rep1–3 have no L16M row; L16M RESULT lines show 2,001 entries, plateau 16,799,161; source `ReplicationSourceWALReader.java:136-195` re-read for the put-then-check order |
| 3. Matched row | yes (strict: Not confirmed by the frozen mapping; lenient: B2g row 1) | `check-unit.out` ROW not-reached ×3; cluster `check-cluster.out` ROW confirmed ×4, `summary.out` |
| 4. Excluded rows | yes | each excluded row checked against `check-unit.out` / `check-cluster.out` values |
| 5. Observed vs. inferred | yes | the L16M explanation is inferred from source and supported by entry counts; it does not change any reading |
| 6. Deviations and gaps | yes | A6 recorded before the freeze; accidental pre-freeze run quarantined (SHA256SUMS in `run1/prefreeze/`) |
| 7. Core question | yes | cluster: counter, entry count and heap all follow L; unit: counter follows L in all cases |

### 5.2 Run 2?

**No** — 2026-12-10. The readings are deterministic across three unit repetitions and every cluster band passed; the
only open point (the L16M WARN band) is a design question that a rerun cannot change.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (lenient = outcome class); strict class
**undetermined** (unit tier Not confirmed by the frozen script because of the L16M WARN band, so the unit tier does not
settle; tier rule 2026-12-07).

**Claim tested (B1):** on a RegionServer whose replication peers cannot take edits, `totalBufferUsed` and the heap
retained by buffered WAL entries stop growing at `L` plus at most one WAL entry per reader thread, whatever the WAL
backlog; when L is above the structural per-reader bound, that bound sets the plateau.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | strict: **Not confirmed** (frozen A3 band "WARN lines > 0" for L16M missed in 3/3 repetitions; all other bands pass). Lenient (owner call 1): **Confirmed — caps** (B2g row 1) | caps (lenient) / undetermined (strict) | run 1 (3 repetitions) + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps** (B3g row 1) | caps | run 1 + self-check | 2026-12-10 |

**Owner calls:**
1. Unit L16M WARN band. Frozen: "WARN lines > 0" for L16M → 0 lines in 3/3 repetitions → strict unit Not confirmed →
   strict class undetermined. Proposed: drop that band (B2f's "same" for L16M was wrong from source: readers that close
   a batch at the quota with a full queue block in `put` and never reach `checkBufferQuota`; the plateau 16,799,161 in
   [L, L + 3s] and 2,001 vs 3,006 entries show the acquire-side disallow fired) → unit Confirmed — caps → true positive.
2. Note: the first unit instcheck launch ran the five frozen cases before the freeze (harness did not export the mode
   variable); output quarantined unread until after the freeze, run 1 repeated all cases. Accept as harmless?

**Feedback filed:** case file section D (in `case-amended.md`, for the coordinator to file).

## Strict / lenient (owner rule 2026-12-09, not ruled individually)

- **Strict** (literal result of the frozen design): undetermined
- **Lenient** (with the correction the owner call proposes): true positive
- **Design changed after readings:** no

Owner calls (not ruled, phase 1 frozen): (1) the frozen unit band 'WARN lines with label L16M > 0' read 0 in 3/3 repetitions; the source shows why (a reader whose batch closes at the quota while its queue is full blocks in entryBatchQueue.put, ReplicationSourceWALReader.java:183, and never reaches checkBufferQuota, :149, which prints the WARN). Strict: unit Not confirmed, class undetermined; lenient (band dropped): unit Confirmed — caps, class true positive. The cluster tier is Confirmed — caps under the frozen bands. (2) The first unit instcheck ran the five frozen cases before the freeze by mistake; its output was quarantined unread until after the freeze and every case was rerun after it.

## Owner ruling (2026-12-10)

The owner accepted both calls: (1) the frozen unit band "WARN lines with label L16M > 0" is dropped as contradicted by
the source (the reader blocks in `entryBatchQueue.put` and never reaches `checkBufferQuota`), so the unit tier reads
Confirmed — caps and the case is a **true positive**; (2) the pre-freeze run of the five frozen cases (output quarantined
unread, every case re-run after the freeze) is harmless. The strict count keeps the literal frozen result
(undetermined), as for order 58; the lenient (ruled) count is true positive. No re-run.
