# Order 205, stage-4 run 2 — conclusion (written before reading run 1's results, run1/ or case section D)

Session: fresh agent (claude-opus-5-5), as Jingsong, 2026-12-03. Node **ms0604** (Utah m400, aarch64, 8 cores, 62 GiB,
/mydata 39 G local LVM; JDK 11.0.33) — same node type and storage as run 1. NODE-LOCK held 10:20–11:24 MST, released.
Case followed: filed case file sections A–C (lines 1–483, sha256 034d4f91…f7b7) = run 1's frozen version (5e3ca946…c3c2)
plus dated runbook-defect fixes D1/D2 of 2026-12-02. Section D not read. Harness: TermSizeCapProbeTest.java a6294648…b9da (same
file as harness/); my own step scripts `unit-r2.sh`, `cl.sh` (one stage per call), `rep.sh` (repeats), copied here. Run 1's
`unit.sh`/`cluster.sh` were read but not run. Agreement criteria: agreement-criteria.md, sha256 87b7b08f…11e2c3 (written first).
Raw files: `unit/` (probe-1..3.txt, unit-r2.log), `cluster/` (cl-<run>.log, histo-vector-top.txt); full logs on ms0604
`/mydata/jingsong-cass-s4/o205-run2/logs/` (gzipped; bulk data deleted).

## Validity
- Unit: `ant build-test` OK; 3 × `testsome`, 14/14 tests pass each time; all PROBE values identical across the 3 reps except
  `liveDiskSpaceUsed` (±0.01 %, sstable metadata). Refusal-log lines 2851 per rep.
- Cluster: every node started with -Xms/-Xmx 3G, `swap.max=0` in its scope, AllowAllAuthenticator, heap_buffers,
  memtable_heap_space 1024MiB; `getguardrailsconfig` showed the intended values in every run; each table counted 2000 (t_vec
  500) rows; `ndatadb=0` (no Data.db) before every manual flush; COPY with MAXBATCHSIZE=1 (D2), no batch rejections. C1, C2, C5
  run 3× (B3e step 9), C6 once. Repeats agree to the byte for MemtableIndexBytes / disk / probes, `[B` within 1.4 %.
- Real heap for the vector memtable index: `jcmd GC.class_histogram` (full GC, live objects) `[F` bytes (OnHeapGraph keeps a
  `float[]` per vector; the base memtable stores vectors as `byte[]`), plus `MemtableOnHeapDataSize`.

## Readings — unit tier (unit/probe-1.txt; reps 2,3 identical)
| Test | Reading |
|---|---|
| boundary 8191/8192/8193 | true / true / false |
| stringBelowKnob (8KiB) | mem 0, hitsMem 0, diskFlush 24 B, hitsFlush 0 → flip 16KiB + rebuild: 12,333,402 B, hit 1; liveDisk 6,205,425 |
| stringAboveKnob (16KiB) | mem 7,062,336, hit 1, diskFlush 12,333,402, hit 1 → flip 8KiB + rebuild: 24 B, hit 0; liveDisk 18,539,031 |
| stringControlSmall | mem 630,656; disk 1,430,174 / 1,430,174; hits 1/1/1 |
| frozenBelowKnob | mem 0, hit 0, disk 24 → 12,345,826, hit 1; liveDisk 6,212,730 |
| frozenAboveKnob | mem 7,078,368, hit 1, disk 12,345,826 → 24, hit 0; liveDisk 18,558,893 |
| frozenControlSmall | mem 486,592; disk 1,034,459 / 1,034,459; hits 1/1/1 |
| sweep 8 / 16 / 32 KiB | mem 716,560 / 2,836,992 / 7,062,416; disk 1,245,064 / 4,948,652 / 12,340,451; hits (4k,12k,24k) 1,0,0 / 1,1,0 / 1,1,1 (memtable and flush); liveDisk 7.45 / 11.15 / 18.54 MB |
| vectorRefused (8KiB) | memInsert 0, memAfter 0, ann 0, disk 24 / 24 |
| vectorAdmitted (32KiB) | 3,400,200 / 3,400,200, ann 5, disk 3,309,218 / 3,341,978 |
| vectorAtBoundary (16KiB, 16,384 B) | 3,400,200 / 3,400,200, ann 5, disk 3,309,218 / 3,341,978 |
| vectorOverwriteBypass (8KiB) | memInsert 0, **memAfter 0**, **ann 5**, **diskFlush 3,309,218** (= admitted), diskRebuilt 24 |

## Readings — cluster tier (cluster/cl-*.log; medians of 3 where repeated, all three identical unless noted)
| Run / stage | Reading |
|---|---|
| C1 load (8KiB) | MemtableIndexBytes idx_big 0, idx_frz 0, idx_small 2,509,8xx; MemtableOnHeap t_big 25,584,000, t_frz 25,616,000; `[B` 74.77 MB (75.81/74.76/74.77); probes 0/0; refusal lines 4000 |
| C2 load (16KiB) | idx_big 28,236,7xx, idx_frz 28,302,3xx; MemtableOnHeap t_big 53,82x,xxx, t_frz 53,92x,xxx; `[B` 141.34 MB (all 3); probes 1/1; refusal 0 |
| C2 − C1 | `[B` +66.6 MB; MemtableOnHeap t_big +28.24 MB, t_frz +28.30 MB |
| C1 flush | du idx_big 24 B, idx_frz 24 B, idx_small 4,465,889; Data.db t_big 24,732,746–24,733,102, t_frz 24,762,459–24,763,549; probes 0/0 |
| C2 flush | idx_big 49,251,334, idx_frz 49,315,694 (du = sai_sstable_indexes view); Data.db t_big 24,732,360–24,733,202 (±0.004 % vs C1); probes 1/1 |
| C3 (C2 data → 8KiB, rebuild) | idx_big 24, idx_frz 24; probes 0/0; Data.db unchanged |
| C4 (C1 data → 16KiB, rebuild) | idx_big 49,251,334, idx_frz 49,315,694; probes 1/1 |
| C5 empty → vec1 (8KiB) | MemtableIndexBytes 0; MemtableOnHeap t_vec 4,860,000; `[F` 240 → 240 B; ANN 0 rows; refusal lines 500 |
| C5 vec2 overwrite | **MemtableIndexBytes 0**; MemtableOnHeap t_vec 14,456,500 (+9.60 MB); **`[F` 4,729,416 B (1007 arrays)**; **ANN 5 rows**; no new refusal lines |
| C5 flush / rebuild | idx_vec disk 4,688,418 B, ANN 5 → rebuild 24 B, ANN 0, refusal lines 1000 |
| C6 vec1 (32KiB) | MemtableIndexBytes 4,988,500; MemtableOnHeap 9,848,500; `[F` 4,732,000 (1007 arrays); ANN 5 |
| C6 vec2 (extra) | MemtableIndexBytes 4,988,500 (unchanged); MemtableOnHeap 19,433,000; `[F` 9,467,024 (2007 arrays); flush 9,372,418; rebuild 4,706,842; ANN 5 |

## Matched rows and verdicts
| Constraint | Unit tier | Cluster tier |
|---|---|---|
| `sai_string_term_size_fail_threshold` | **Confirmed** — B2g "predictions hold" (memtable, flush, rebuild both ways, strict `>`, 3-point sweep monotone). One deviation: liveDiskSpaceUsed ±10 % rows miss (instrument) | **Confirmed** — B3g row 1 (C1 ≈ 0, C2 ≥ N·S for gauge, heap, disk; C3/C4 isolate line 207) |
| `sai_frozen_term_size_fail_threshold` | **Confirmed** (same pattern; same liveDisk deviation) | **Confirmed** (A5 rows all hold) |
| `sai_vector_term_size_fail_threshold` — insert path (claim a) | **Confirmed** (8KiB refused; 16/32KiB admitted; strict `>`) | **Confirmed** (C5 vec1 0 / C6 vec1 4.99 MB, real heap `[F` 240 B vs 4.73 MB) |
| vector overwrite bypass (claim b) | **Bypass confirmed** — refutation row needs memAfter = 0 *and* ann 0; ann 5 and flushed index = admitted size; dropped at rebuild. Gauge-bound prediction (memAfter ≥ 3.27 MB) missed: instrument | **Bypass confirmed** — ANN 5, flushed 4.69 MB, rebuild 24 B, and **real heap `[F` +4.73 MB = the admitted C6 amount** while `MemtableIndexBytes` stays 0. Gauge-bound prediction (≥ 4.6 MB) missed: instrument |

Overall: claim (a) confirmed for all three constraints at both tiers; bypass (b) confirmed at both tiers. The case's
**`positive`, with one bypass** estimate holds. Vector heap does not follow `sai_vector_term_size_fail_threshold` under
overwrite in the memtable (observed on heap, not only inferred), until flush+rebuild/compaction.

## Observed vs inferred
- Observed: every reading above. Inferred (from source, checked): the gauge is blind to updates because
  `MemtableIndex.update` (MemtableIndex.java:101-104) returns the graph bytes without `estimatedMemoryUsed.add`, while `index`
  adds them (:95-97); the returned bytes are still charged to the memtable allocator, which is why MemtableOnHeapDataSize
  rises by ≈ base 4.86 MB + index ≈ 4.7 MB in C5 vec2.
- Inferred: the `[F` arrays are the OnHeapGraph's vector copies (count 1007 ≈ 500 vectors + graph arrays; equal in C5-vec2 and
  C6-vec1, double in C6-vec2).

## Deviations and gaps
1. liveDiskSpaceUsed (unit) includes the SAI components present when the sstable was added, so the "±10 % between below/above"
   and "equal across sweep" rows miss; base share (liveDisk − diskFlush) is equal within 0.01 % (6,205,425 vs 6,205,629;
   sweep 6,202,959 / 6,202,839 / 6,203,191). Cluster Data.db confirms base data does not follow the knob.
2. Gauge-based bypass bounds (unit memAfter, cluster C5 MemtableIndexBytes) miss: the gauge does not count vector updates
   (also in C6 vec2: gauge flat, `[F` doubles). Real heap measured instead → bypass confirmed on heap.
3. Refusal log is not 1/min: the message is formatted per key before NoSpamLogger (StorageAttachedIndex.java:825-829), so one
   line per refused term (4000 for 2 × 2000, 500 for vectors). Case text B3d/A3 says "at most once per minute"; harmless.
4. Not explained (outside the claim): after `nodetool flush`, `[F` live stays 3.99 MB (C5) / 7.65 MB (C6) — vectors of the
   flushed index held on heap by something other than the memtable graph.
5. Disk model: flushed SAI ≈ 2.0 × term bytes (49.25 MB for 24.58 MB) — within B3f bounds.
6. My cluster script checks the native port 9042 for start and uses a tolerant `pending tasks` regex with a timeout; C6 also ran
   vec2 (optional per B3e step 8).
