# sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous — stage-4 results

> **Case:** `cassandra/stage3-ai-deep-read/cases/sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous.md` (extension set order 205)
>
> **Status:** verdict filed (run 1 + self-check; run 2 of 2026-12-03 agrees — §6)
>
> **Outcome class:** **true positive** — string TP, frozen TP, vector TP (caps with the recorded overwrite bypass); both tiers agree
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit) and B3f/B3g (cluster); runbook = B2a–B2e / B3a–B3e; feedback field = section D.
>
> Fresh rerun (2026-12-02, ms0604). The stopped 2026-11-29 attempt on pc82 was not read or used.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repo commit `fbf13e8c0` holds the filed case file (sha256 `b425498c6c56f3e9479e4453627c580c735abe8c7f818c5b43b4c62444e7cfec`, repo HEAD `1d9e5bd59`). After the audit's amendments (2026-12-02, outside the repo): `~/writeup-ext/out/o205/case-amended.md`, sha256 **`5e3ca94620cb62db263020a3a2293af2133b668a7418acf5bab02a10a7fec3c2`**, frozen 2026-12-02 16:42 EST before any reading (`harness/FROZEN.sha256`). |
| **Harness** | `~/writeup-ext/out/o205/harness/` (not committed; the repo is not edited by this session): `TermSizeCapProbeTest.java` (sha256 `bf42799647e47bae041707182062b72ca9e3a1bc47712f79784d4086299c6341`), `unit.sh`, `cluster.sh`. |
| **Tiers and values** | Unit: string 8/16/32 KiB (sweep) and 8↔16 KiB (flip arms); frozen 8↔16 KiB; vector 8/16/32 KiB. Cluster: string and frozen 8 KiB (C1) / 16 KiB (C2) with run-time flips (C3, C4); vector 8 KiB (C5, insert + overwrite) / 32 KiB (C6). |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

Later versions of `case-amended.md` (all in `harness/FROZEN.sha256`; B2f/B2g/B3f/B3g unchanged by each): after D1 `622c475e…1637` (unit tier restarted), after D2 `88e89fa4…05c4` (cluster tier restarted), with section D `3188ec1d…40c2`.

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: SAI memtable-index heap bytes and SAI on-disk component bytes, per term. |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (unit) | B2b/B3b used two values per knob. A3 adds a 3-value string sweep (8 default/16/32 KiB) and a third vector value (16 KiB). Frozen and the cluster tier stay at two values, each run in both directions (fresh value + run-time flip + rebuild), which is four knob states on the same data. |
| A. Core question | real resource measured, not only the counter | Partly | Unit: `estimatedMemIndexMemoryUsed` is the check's own byte accounting (gap named in B2d); disk is the real component size. Cluster adds `jmap -histo:live` `[B` total and `MemtableOnHeapDataSize` (B3d). |
| A. Core question | usage driven to the limit and past it | Met | Terms are placed on both sides of each threshold (B2c, B3c); boundary test 8191/8192/8193. |
| B. Logic | each step says what it establishes | Met | B2h/B3h: flip-and-rebuild isolates line 207; overwrite isolates `update`. |
| B. Logic | prediction in numbers or a clear relation | Met | B2f/B3f numeric bounds. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met | B2g/B3g lacked a frozen row, a "bound missed but pattern holds" row and an automatic-flush validity row; added (A2, A3, A5). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Refusal log line "too large and cannot be indexed", `validateTermSize` returns, probe-query misses. |
| B. Logic | alternative explanations and controls | Met | Small-term control, admitted runs, base-data (`liveDiskSpaceUsed`, Data.db) comparison (B2h/B3h). |
| C. Specific | a human can follow it | Met | B1 and the tables. |
| C. Specific | an AI can run it without re-deriving the path | Met | Complete test source and commands. |
| C. Specific | values, workload, commands, observables exact | Partly → Met | Frozen arm was "optional" with no numbers (A2); cluster memtable sizing too tight once frozen is added (A4). |
| D. Runnable | prerequisites exist or are listed | Met | JDK 11.0.33, Ant 1.10.12, built `/mydata/s4/cassandra-base` on ms0604 (with `src/`, `test/`). |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 6.2 MB of terms per arm under `-Xmx1024m`; cluster ≈ 51 MB of terms per run, 3 GB heap, 1024 MiB memtable space (A4); disk < 1 GB of ≈ 30 GB free. Cluster repeats dropped for time (A6). |
| D. Runnable | load-bearing citations spot-checked | Met | Checked at 5.0.9: `TrieMemoryIndex.java:220` (`validateTermSize` gate), `VectorMemoryIndex.java:90` (add gate) and `:107-142` (`update` adds with no check), `SSTableIndexWriter.java:207`, `StorageAttachedIndex.java:815-834`, `MemtableIndexManager.update` (vector → `target.update`, non-vector → `index`), `estimatedMemIndexMemoryUsed` (MemtableIndexManager:156), `diskUsage()` (StorageAttachedIndex:742), `MemtableIndexBytes` gauge (IndexMetrics:58), `per_column_disk_size` view column, `TrieMemtable.BUFFER_TYPE` from `memtable_allocation_type` (`heap_buffers` in both yamls). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | Unit: copy the pre-built base and `ant build-test`, not `realclean` | applied 2026-12-02 (case-amended.md B2a) | node set-up; same unmodified 5.0.9 |
| A2 | Frozen unit arm made mandatory, with numbers | applied 2026-12-02 (B2f/B2g) | per-constraint verdict for `sai_frozen_term_size_fail_threshold` |
| A3 | Three knob values incl. default (string sweep; vector 16 KiB) | applied 2026-12-02 (B2f/B2g) | audit group A |
| A4 | Cluster: copy base, 3 GB heap, 1024 MiB memtable space, swap off, no-auto-flush validity check | applied 2026-12-02 (B3a) | a premature flush would empty the memtable readings |
| A5 | Cluster: frozen table t_frz in C1–C4 | applied 2026-12-02 (B3c/B3f/B3g) | per-constraint cluster verdict |
| A6 | Cluster: step-9 repeats dropped in run 1 | applied 2026-12-02 (B3e) | 3-hour cap; deterministic admission |
| R1 | Stage 3: state that the 1×–3× trie-size factor is an estimate, and give each tier ≥ 3 knob values | left for stage 3 | design quality |
| R2 | Stage 3: the vector overwrite path is only reachable when the base row is still in the memtable; name this in B1(b) | left for stage 3 | clarity |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-02 |
| Node | `ms0604` (CloudLab Utah m400), **aarch64**, 8 cores, 62 GiB, 8 GiB swap (node process run with `MemorySwapMax=0`) |
| OS and kernel | Ubuntu 22.04.1 / `5.15.0-191-generic` (`run1/unit-driver.log`) |
| JDK | OpenJDK 11.0.33 |
| Ant | 1.10.12 |
| Local source copy | `/mydata/s4/cassandra-base` (unmodified `cassandra-5.0.9`, pre-built), copied with `cp -a` to `/mydata/jingsong-cass-s4/o205-r2/c509-unit` and `.../c509` |
| Case-file commit / harness | `fbf13e8c0` + amendments (sha256 above) / harness outside the repo (sha256 above) |
| Storage for node data | `/mydata` (local LVM, 39 GB, ≈ 30 GB free at start) |
| Full logs | `ms0604:/mydata/jingsong-cass-s4/o205-r2/{unit-logs,cluster-logs}/`; excerpts in `~/writeup-ext/out/o205/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| D1 | 1, unit | B2e step 3 | The test JVM routes `System.out` through a logger (`SubstituteLogger`), one log event per write call: `printf` split each PROBE line over ~20 log lines and nothing reached the XML `<system-out>`, so step 3 found no line (`unit-logs-defective-D1/` on the node). | `out()` prints one `String.format(...)` with `println`; step 3 greps `PROBE arm=` in the `ant testsome` log. B2f/B2g unchanged. | Unit tier stopped during rep 2 and restarted from its beginning (build + 3 reps), 2026-12-02 | case-amended.md sha256 `622c475e…1637` (harness `a6294648…b9da`) |
| D2 | 1, cluster | B3c load (`COPY … MAXBATCHSIZE=5`) | Each COPY batch was 5 × 12 KiB = 60.3 KiB, above `batch_size_fail_threshold` 50 KiB: 3,966 `ERROR … Batch for [ks.t_big] is of size 60.342KiB, exceeding specified threshold of 50.000KiB`; t_big and t_frz counted 0 rows, so the first C1/C4 attempt was invalid (`cluster-logs-defective-D2/` on the node). Harness side issue in the same attempt: the driver waited on `pending tasks: 0`, but 5.0's `compactionstats` prints `pending tasks   0`. | `MAXBATCHSIZE=1` for every COPY; stop unless each table counts 2000 rows; driver grep fixed. B3f/B3g unchanged. | Cluster tier restarted from its beginning, 2026-12-02 15:10 MST | case-amended.md sha256 `88e89fa4…05c4` |

## 4. Run 1

**Scope:** unit tier, all 14 tests × 3 reps (after D1); cluster tier C1–C6 (single pass, A6). **Command logs:** node
`/mydata/jingsong-cass-s4/o205-r2/unit-logs-r2/unit-driver.log` (+ `testsome-rep{1,2,3}.log`), `cluster-logs/cluster-<run>.log`;
excerpts in `run1/`.

### 4.1 Readings

**Unit tier** (`run1/unit-probes.txt`; reps 1–3 identical in every field except `liveDiskSpaceUsed`, which varies by < 0.01 %;
refusal-log counts per table in `run1/unit-refusal-counts-rep1.txt`, same in reps 2 and 3: 2851 lines each)

| Test | Prediction (B2f) | Reading (rep 1 = rep 2 = rep 3) | Held? |
|---|---|---|---|
| boundary (8KiB) | 8191 T, 8192 T, 8193 F | true, true, false | yes |
| stringBelowKnob (8KiB, 12 KiB × 500) | mem 0; hitsMem 0; diskFlush ≤ 64 KiB; hitsFlush 0; rebuild@16KiB ≥ 5.5 MB, hit 1 | mem 0; 0; diskFlush 24 B; 0; diskRebuilt 12,333,402; 1. Refusal log: 500 lines (thread `main`, memtable path) | yes |
| stringAboveKnob (16KiB) | 6.1 ≤ mem ≤ 18.4 MB; hit 1; diskFlush ≥ 5.5 MB; hit 1; rebuild@8KiB ≤ 64 KiB, hit 0 | 7,062,336; 1; 12,333,402; 1; 24 B; 0. Refusal log: 500 lines (thread `SecondaryIndexExecutor`, rebuild = line 207) | yes |
| stringControlSmall (1 KiB × 500) | mem ≥ 512,000; hits 1; disk ≥ 460,800 | 630,656; 1/1/1; 1,430,174 / 1,430,174; 0 refusal lines | yes |
| liveDiskSpaceUsed below vs above | within ±10 % | 6,205,431 vs 18,539,037 | **no** (instrument: the metric includes the SAI components written at flush; base = live − diskFlush = 6,205,407 vs 6,205,635, equal within 0.004 %) |
| stringSweep8 (A = 614,400) | A ≤ mem ≤ 3A; 0.9A ≤ disk ≤ 3A + 64 KiB; hits 4k/12k/24k = 1/0/0 | 716,560; 1,245,064; 1/0/0 (mem and flush); 300 refusal lines | yes |
| stringSweep16 (A = 2,457,600) | same; hits 1/1/0 | 2,836,992; 4,948,652; 1/1/0; 150 refusal lines | yes |
| stringSweep32 (A = 6,144,000) | same; hits 1/1/1 | 7,062,416; 12,340,451; 1/1/1; 0 refusal lines | yes |
| sweep ordering | mem and disk strictly increasing 8 < 16 < 32 | 0.72 < 2.84 < 7.06 MB; 1.25 < 4.95 < 12.34 MB | yes |
| sweep liveDiskSpaceUsed | ±10 % across the three | 7,448,021 / 11,151,507 / 18,543,309 | **no** (same instrument issue; base = live − diskFlush = 6,202,957 / 6,202,855 / 6,202,858) |
| frozenBelowKnob (8KiB, 12,304 B × 500) | mem 0; hit 0; disk ≤ 64 KiB; rebuild@16KiB ≥ 5.5 MB, hit 1 | 0; 0; 24 B; 0; 12,345,826; 1. Refusal log 500 lines, "term size: 12.016KiB" | yes |
| frozenAboveKnob (16KiB) | 6.15 ≤ mem ≤ 18.5 MB; hit 1; disk ≥ 5.5 MB; rebuild@8KiB ≤ 64 KiB, hit 0 | 7,078,368; 1; 12,345,826; 1; 24 B; 0; 500 refusal lines | yes |
| frozenControlSmall (784 B) | mem ≥ 392,000; hits 1; disk ≥ 352,800 | 486,592; 1/1/1; 1,034,459 / 1,034,459 | yes |
| frozen liveDiskSpaceUsed | ±10 % | 6,212,732 vs 18,558,895 | **no** (same; base 6,212,708 vs 6,213,069) |
| vectorRefused (8KiB, 16,384 B × 200) | memInsert = memAfter = 0; ANN 0; disk ≤ 64 KiB | 0; 0; 0; 24 B; 200 refusal lines | yes |
| vectorAdmitted (32KiB) | memInsert ≥ 3.27 MB; ANN 5; disk ≥ 3.0 MB | 3,400,200; 5; 3,309,218 | yes |
| vectorAtBoundary (16KiB) | memInsert ≥ 3.27 MB; ANN 5; disk ≥ 3.0 MB | 3,400,200; 5; 3,309,218 | yes |
| vectorOverwriteBypass (8KiB) | memInsert 0; **memAfter ≥ 3.27 MB**; ANN 5; diskFlush ≥ 3.0 MB; diskRebuilt ≤ 64 KiB | memInsert 0; **memAfter 0**; ANN 5; diskFlush 3,309,218 (= the admitted arm, byte for byte); diskRebuilt 24 B. Refusal log: 200 lines (the 200 first inserts); none for the 200 overwrites | **partly**: every reading but `memAfter` |

**Cluster tier** (`run1/cluster-C1C4-readings.txt`, `run1/cluster-C2C3-C5-C6-readings.txt`; settings and refusal-log threads in
`run1/cluster-selfcheck-excerpts.txt`; node `ms0604`, heap `-Xms3G -Xmx3G`, `MemorySwapMax=0`; every run loaded 2000/2000/2000
rows and had **0** `ks` Data.db files before `nodetool flush`, so no automatic flush)

| Knob value | Run | Observable | Prediction (B3f) | Reading | Held? |
|---|---|---|---|---|---|
| string+frozen 8KiB | C1 load | `MemtableIndexBytes` idx_big / idx_frz / idx_small | 0 / 0 / ≥ 2.0 MB | 0 / 0 / 2,509,760 | yes |
| | C1 load | probe big / frz; refusal lines | 0 / 0 rows; ≥ 1 | 0 / 0; 4,000 (on `MutationStage`/`Native-Transport-Requests` threads = write path) | yes |
| | C1 load | `MemtableOnHeapDataSize` t_big / t_frz; `[B` live | (reference for C2 − C1) | 25,586,000 / 25,618,000; 74,761,720 | — |
| | C1 flush | idx_big / idx_frz disk | ≤ 64 KiB | 24 B / 24 B | yes |
| | C1 flush | Data.db t_big / t_frz | (reference) | 24,732,748 / 24,762,526 | — |
| raised to 16KiB at run time | C4 rebuild | idx_big / idx_frz disk; probes | ≥ 22 MB; 1 row | 49,251,334 / 49,315,694; 1 / 1 | yes |
| string+frozen 16KiB | C2 load | `MemtableIndexBytes` idx_big / idx_frz | 24.6–73.7 / 24.6–73.8 MB | 28,236,736 / 28,302,496; refusal lines 0 | yes |
| | C2 load | probes | 1 row | 1 / 1 | yes |
| | C2 − C1 | `MemtableOnHeapDataSize` t_big / t_frz | ≥ +24 MB each | +28,234,736 / +28,300,496 | yes |
| | C2 − C1 | `[B` live total | ≥ +40 MB (A5; filed +20 MB) | +66,593,520 (141,355,240 − 74,761,720) | yes |
| | C2 flush | idx_big / idx_frz disk; probes | ≥ 22 MB; 1 row | 49,251,334 / 49,315,694; 1 / 1 | yes |
| | C1 vs C2 | Data.db t_big / t_frz | ±5 % | 24,732,748 vs 24,732,477 / 24,762,526 vs 24,762,606 (≤ 0.001 %) | yes |
| lowered to 8KiB at run time | C3 rebuild | idx_big / idx_frz disk; probes; Data.db | ≤ 64 KiB; 0 rows; unchanged | 24 B / 24 B; 0 / 0; unchanged; 4,000 refusal lines, all on `SecondaryIndexExecutor` (rebuild = line 207) | yes |
| vector 8KiB, 9,216 B × 500 | C5 after vec1 | `MemtableIndexBytes` idx_vec; ANN | 0; 0 rows | 0; 0; 500 refusal lines (`MutationStage`) | yes |
| | C5 after vec2 (overwrite) | `MemtableIndexBytes` idx_vec | **≥ 4.6 MB** | **0** | **no** (the gauge does not count `update`, see 4.2) |
| | C5 after vec2 | ANN | 5 rows | 5 rows | yes |
| | C5 after vec2 | `MemtableOnHeapDataSize` t_vec (not in B3f) | — | 4,860,000 → 14,456,500 (+9,596,500) | — |
| | C5 flush | idx_vec disk | ≥ 4.0 MB | 4,688,418 (= C6's flush, byte for byte) | yes |
| | C5 rebuild | idx_vec disk | ≤ 64 KiB | 24 B; ANN 0 rows; +500 refusal lines on `SecondaryIndexExecutor` | yes |
| vector 32KiB (default) | C6 after vec1 | `MemtableIndexBytes`; ANN | ≥ 4.6 MB; 5 rows | 4,988,500; 5; 0 refusal lines; `MemtableOnHeapDataSize` 9,848,500 | yes |
| | C6 flush | idx_vec disk | (control) | 4,688,418 | — |

### 4.2 Conclusion and logic

1. **Validity.** Unit: all 14 tests passed in 3 reps with identical readings [observed: `run1/unit-probes.txt`]; the small-term
   controls moved every observable (string 630,656 B mem / 1,430,174 B disk, frozen 486,592 / 1,034,459) [observed: same]. Cluster:
   each table held 2000 rows, no `ks` SSTable existed before `nodetool flush`, `getguardrailsconfig` showed the intended values in
   each run, heap 3 GB [observed: `run1/cluster-*-readings.txt`, `run1/cluster-selfcheck-excerpts.txt`]; t_small (2.5 MB) and C2/C6
   moved the instruments. The limit was crossed in both directions for every knob. **Valid**, after D1 and D2.
2. **Readings.** (a) Unit `liveDiskSpaceUsed` did not stay within ±10 % across knob values (6.2 vs 18.5 MB). It moves by exactly
   the SAI disk written at flush: live − diskFlush = 6,205,407 vs 6,205,635 (string), 6,212,708 vs 6,213,069 (frozen),
   6,202,957 / 6,202,855 / 6,202,858 (sweep) [observed: `run1/unit-probes.txt`; inferred: the metric counts the SSTable's SAI
   components as they were at flush and is not updated by a rebuild — fits every pair to < 0.01 %]. The base-data control itself
   is met directly at the cluster tier (`-Data.db` bytes equal to 0.001 %). (b) The overwrite counter: unit `memAfter` = 0 and
   cluster C5 `MemtableIndexBytes` = 0 after the overwrite, while ANN returned 5 rows and the flush wrote the same index bytes as
   the admitted arm (3,309,218 unit; 4,688,418 cluster) [observed]. Source: `MemtableIndex.index` adds to `estimatedMemoryUsed`
   (MemtableIndex.java:97), `MemtableIndex.update` returns the graph's bytes without adding them (lines 101-103); those bytes go
   only to the memtable's on-heap count (`StorageAttachedIndex.java:999-1007`) [inferred: from the source; consistent with C5's
   `MemtableOnHeapDataSize` rising 9.60 MB on the overwrite, ≈ 4.86 MB of new base values + ≈ 4.74 MB of graph, close to C6's
   4,988,500 B index charge]. (c) The `[B` histogram does not see vector graphs (`float[]`): C5-vec1 21.6 MB ≈ C6-vec1 21.6 MB
   though C6 holds a 5 MB index [observed]; B3f makes no `[B` prediction for vectors, so nothing depends on it.
   (d) NoSpamLogger drops a message identical to one logged in the last minute, so "no refusal line for the overwrites" is
   **not** used as evidence [inferred: StorageAttachedIndex.java:145-147, vec2 began within a minute of vec1's same-key lines].
3. **Matched row.** B2g "Predictions above hold → claim (a) and bypass (b) confirmed at unit level" and B3g "C1 ≈ 0 and C2 ≥ N·S
   for memtable bytes, heap and disk → claim (a) confirmed with the actual resource", for every string, frozen and vector
   refusal/admission prediction (tables above, all *yes*), plus the A3 sweep rows (mem and disk follow the knob 8 < 16 < 32 KiB,
   each probe hit as predicted). The bypass (b) holds on its index evidence: oversized vectors that the insert path refused (500
   / 200 refusal lines, ANN 0) were in the graph after the overwrite (ANN 5 rows), were flushed to disk (C5 4,688,418 B = C6), and
   were dropped again by rebuild (24 B, 500 refusal lines on the rebuild thread). Two filed predictions missed, each on an
   instrument and not on the claim: `memAfter`/C5 `MemtableIndexBytes` ≥ the vector bytes (gauge blind to `update`), and unit
   `liveDiskSpaceUsed` ±10 % (metric includes index components). B2g/B3g have no row for "the check's counter stays flat while
   the index itself grows" — the README's *counter capped but the real resource grows* outcome — so this is a match **with a
   recorded gap**, not a clean match (feedback to stage 3, section D).
4. **Excluded rows.** "stringBelowKnob memIndexBytes ≥ N·S or hitsMem = 1" — 0 and 0. "stringAboveKnob diskRebuilt ≥ 0.9·N·S after
   flip to 8KiB" — 24 B. "vectorRefused memInsert > 0" — 0. "vectorOverwriteBypass memAfter = 0 **and** annRows = 0" (bypass
   refuted) — annRows = 5. "Boundary 8192 → false" — true. "Control = 0" — 630,656 / 486,592. "All admitted also 0" — 7.06 MB etc.
   Frozen and sweep refutation rows (A2/A3) — not met (readings above). Cluster: "C1 idx_big ≥ N·S or `[B` delta < 5 MB" — 0 and
   +66.6 MB; "C3 disk ≥ 22 MB" — 24 B; "C5 after overwrite stays 0 and ANN 0" — ANN 5; "C5 after vec1 > 0" — 0; "idx_small = 0 or C2
   0" — 2.5 MB, 28.2 MB; "Data.db differs > 20 %" — 0.001 %; frozen rows (A5) — 0 / 24 B; auto-flush row — 0 Data.db files.
5. **Observed vs. inferred** — the conclusion depends on: (i) the counter is blind to the vector `update` path (source,
   MemtableIndex.java:97 vs 101-103); (ii) the flushed vector index bytes come from what the memtable graph held (MemtableIndexWriter,
   no check on the flush path, case A3 step 2); (iii) unit `liveDiskSpaceUsed` includes SAI components. (i) and (ii) bear on the
   bypass only; claim (a) rests on observed readings alone.
6. **Deviations and gaps.** D1, D2 (section 3); cluster repeats dropped (A6, single readings); real heap of the vector graph not
   measured directly (`[B` cannot see `float[]`; `MemtableOnHeapDataSize` includes base values); the analyzer-mismatch and
   daemon-not-initialized side notes of A3 were not tested (not in B).
7. **Core question.** For all three knobs, the SAI index's memory and disk follow the threshold term by term: terms above the
   fail value add 0 B to the memtable index and 0 B (24 B empty component) to disk on flush and on rebuild, and terms at or below it
   add about 1.15–1.2× (memory) and ~2× (disk) their size, with the 3-value string sweep scaling 0.72 → 2.84 → 7.06 MB (parts 1, 3).
   The disallow branch fired visibly (refusal log on the write path and on the rebuild path, probe misses). Base data is unchanged
   (part 2a). For vectors the cap has the predicted bypass: an overwrite of a memtable row puts the oversized vector in the graph,
   where it stays until rebuild/compaction.

**Conclusion (one line):** claim (a) **confirmed** at both tiers for `sai_string_…`, `sai_frozen_…` and `sai_vector_…`; bypass (b)
**confirmed on the index itself** (ANN + flushed bytes + rebuild drop) with the filed counter prediction missed — bypass as recorded.

## 5. Self-check of run 1 — AI

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `cluster-C*.log` on the node: 2000 rows ×3 in C1C4 and C2C3, `sstables_Data.db=0` at every pre-flush reading, thresholds per run from `getguardrailsconfig` and the `Updated sai_…` lines; unit `Tests run: 14, Failures: 0` ×3. |
| 2. Readings | yes, after a fix | First draft cited "no refusal line for the overwrites" as evidence of the unchecked `update`; NoSpamLogger dedups identical lines within a minute, so that statement was removed from the argument (part 2d). |
| 3. Matched row | yes, with the recorded gap | Every *yes* row re-checked against `run1/unit-probes.txt` and the cluster readings; the two missed predictions are instrument misses whose cause is shown (unit live − diskFlush arithmetic; MemtableIndex.java:97/101-103 re-read). The bypass evidence (ANN 5, disk 3,309,218 / 4,688,418 equal to the admitted arms, rebuild 24 B) re-read. |
| 4. Excluded rows | yes | Each refutation row checked against a reading (part 4). |
| 5. Observed vs. inferred | yes | Claim (a) needs no inferred statement; the bypass needs (i)–(ii), both from source lines re-read and consistent with two independent readings (ANN, flush bytes). |
| 6. Deviations and gaps | yes | D1, D2, A6, heap gap for vectors. |
| 7. Core question | yes | The answer follows B1's logic: per-term admission on all three paths, knob moved both ways (fresh values, run-time flips, 3-value sweep). |

### 5.2 Run 2?

**Recommended, not done in this session** (2026-12-02): the result confirms a bypass and one filed prediction missed on the
counter. A run 2 should add a direct heap reading for the vector graph (for example `MemtableOnHeapDataSize` before/after the
overwrite with a base-only control, or a `jmap -histo` of `float[]`). The verdict below is on run 1 + self-check.

## 6. Run 2

**Done 2026-12-03 (owner ruling of 2026-12-03: a run 2, because run 1 confirmed a bypass on gauge-blind evidence).** A fresh
AI session on `ms0604` (same node type and storage as run 1) followed sections A–C of the filed case by hand (sha256
`034d4f91…f7b7` = run 1's frozen `5e3ca946…c3c2` plus its dated runbook fixes D1, D2) with the same probe
(`TermSizeCapProbeTest.java` `a6294648…b9da`) and its own step scripts. Agreement criteria were written before any reading
(sha256 `87b7b08f…11e2c3`) and its conclusion before it opened run 1's results (sha256 `537c98c9…a45031`). Files:
[`run2/`](sai_string_term_size_fail_threshold+sai_frozen_term_size_fail_threshold+sai_vector_term_size_fail_threshold-validateTermSize-term_remaining--autonomous/run2/)
(`agreement-criteria.md`, `run2-conclusion.md`, `comparison.md`, excerpts, step scripts).

| Constraint | Unit (run 2) | Cluster (run 2) |
|---|---|---|
| string | Confirmed — caps (0.72 / 2.84 / 7.06 MB memory, 1.25 / 4.95 / 12.34 MB disk; 8192 admitted, 8193 refused) | Confirmed — caps (index 0 vs 28.2 MB, disk 24 B vs 49.3 MB, `[B` +66.6 MB; both run-time flips as predicted) |
| frozen | Confirmed — caps | Confirmed — caps |
| vector | Confirmed — caps only on some paths (overwrite bypass: ANN 5 rows, flushed index 3,309,218 B, 24 B after rebuild) | Confirmed — caps only on some paths (ANN 5 rows, flush 4,688,418 B, 24 B after rebuild) |

**Real heap for the vector bypass (fills run 1's gap in §5):** at the 8 KiB threshold the overwrite put 4,729,416 B of `float[]`
on heap (`jcmd GC.class_histogram`), equal to the admitted 32 KiB insert (4,732,000 B), while `MemtableIndexBytes` read 0.

**Agreement:** every criterion agrees with run 1, almost all byte for byte; the two instrument misses repeat exactly (the
gauge never counts `MemtableIndex.update`, `MemtableIndex.java:101-104`; `liveDiskSpaceUsed` includes the SAI files). C6 was
re-run with the first vector load only to match run 1 (flush 4,688,418 B). **Verdict under "Compare and decide":** run 2
matches run 1's rows within tolerance → those rows stand; outcome class unchanged, **true positive**.

**Side findings:** the gauge under-counts every vector overwrite, not only the bypass (an admitted 32 KiB overwrite left it at
4.99 MB while `float[]` doubled to 9.47 MB) — an observability gap; 4–7.7 MB of `float[]` stays on heap after a flush,
unexplained and outside the claim.

## 8. Verdict — AI

**Stage-3 estimate:** positive, with one bypass (vector overwrite). **Outcome class:** **true positive** (both tiers: caps; the
vector knob caps with the recorded bypass).

**Claim tested:** B1 (a) for string/frozen and vector SAI indexes a term above the matching `sai_*_term_size_fail_threshold` adds
0 bytes to the SAI memtable index and on-disk components (flush and compaction/rebuild), a term at or below adds at least its size;
(b) vector overwrites of rows in the memtable index oversized vectors anyway until compaction/rebuild.

| Constraint | Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|---|
| `sai_string_term_size_fail_threshold` | Unit | Confirmed — "Predictions above hold" (+ A3 sweep) | caps | run 1 + self-check | 2026-12-02 |
| | Cluster | Confirmed — "C1 ≈ 0 and C2 ≥ N·S … heap and disk" | caps | run 1 + self-check | 2026-12-02 |
| `sai_frozen_term_size_fail_threshold` | Unit | Confirmed (A2 rows) | caps | run 1 + self-check | 2026-12-02 |
| | Cluster | Confirmed (A5 rows) | caps | run 1 + self-check | 2026-12-02 |
| `sai_vector_term_size_fail_threshold` | Unit | Confirmed with bypass — claim (a) rows hold; bypass (b) shown by ANN, flushed bytes and rebuild; `memAfter` prediction missed (gauge blind to `update`) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-02 |
| | Cluster | Confirmed with bypass — C5/C6 rows hold except C5 `MemtableIndexBytes` after overwrite (0, same cause) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-02 |

**Outcome class per constraint:** string TP, frozen TP, vector TP (caps, bypass recorded). One line: the estimate's direction and
its bypass both held at runtime.

**Feedback filed:** section D of `~/writeup-ext/out/o205/case-amended.md` (outside the repo; this session does not edit the repo).
