# Order 205, stage-4 run 2: agreement criteria (written 2026-12-03 before any run-2 reading, and before reading run 1's results)

Case version followed: the filed case file, sections A–C (lines 1–483), i.e. run 1's frozen version
(sha256 5e3ca94620cb…c3c2, as listed in harness/FROZEN.sha256) plus its two dated runbook-defect fixes D1 (unit: println, grep the
tee log) and D2 (cluster: COPY MAXBATCHSIZE=1, 2000-row check). sha256 of lines 1–483 of the filed file: see run2-conclusion.md.
Section D (stage-4 feedback) not read. Harness: TermSizeCapProbeTest.java sha256 a6294648…b9da (after D1).

"Exact" = identical value. "Zero/non-zero" = both runs on the same side of the case's refused/admitted bound
(≤ 64 KiB or = 0 vs. ≥ the case's admitted bound). Tolerances are relative to run 1's value.

## Unit tier (TermSizeCapProbeTest, fixed seed 42/43)

| Observable | Criterion |
|---|---|
| boundary admitted for 8191/8192/8193 | exact (true/true/false or whatever run 1 got) |
| memIndexBytes / memInsert / memAfter — refused vs admitted | exact zero/non-zero pattern per test |
| memIndexBytes / memInsert / memAfter — non-zero value | ±5 % (deterministic workload; allocator-growth granularity) |
| hitsMem / hitsFlush / hitsRebuilt / sweep probe hits / annRows | exact |
| diskFlush / diskRebuilt — refused vs admitted | exact side of the bound |
| diskFlush / diskRebuilt — non-zero value | ±5 % |
| liveDiskSpaceUsed | ±5 % |
| sweep ordering (8 < 16 < 32 for memIndexBytes and diskFlush) | exact |
| refusal log line present | in shape (present in both / absent in both; counts not compared, NoSpamLogger) |
| 3 repeats inside run 2 | must agree among themselves under the same criteria, else the instrument is flagged |
| test pass/fail count | exact |

## Cluster tier (C1–C6, single node, ms0604)

| Observable | Criterion |
|---|---|
| MemtableIndexBytes (idx_big, idx_small, idx_frz, idx_vec) — zero vs non-zero | exact |
| MemtableIndexBytes — non-zero value | ±10 % |
| MemtableOnHeapDataSize per table | ±10 % |
| heap `[B` live total, and C2−C1 delta | in shape: same sign and same side of the case bound (+40 MB); delta within ±25 % |
| vector memtable real heap (`[F` live bytes / heap used after GC, C5 vec1 → vec2, C6 vec1) | in shape: grows by ≈ the admitted vector bytes or not; delta ±25 % if run 1 has it, else run-2-only (no comparison) |
| SAI disk per index (du / per_column_disk_size) — refused vs admitted | exact side of the bound (≤ 64 KiB vs ≥ 22 MB / ≥ 4.0 MB) |
| SAI disk — non-zero value | ±5 % |
| Data.db per table | ±5 % |
| probe query rows, ANN rows, table counts | exact |
| refusal log lines | in shape (≥ 1 vs 0) |
| no Data.db before the manual flush (validity) | exact (must hold in both) |

## Conclusions

| Item | Criterion |
|---|---|
| Matched B2g / B3g row per constraint (string, frozen, vector) per tier | exact |
| Vector overwrite bypass (b): confirmed / refuted / not confirmed per tier | exact |
| Final verdict per constraint per tier | exact |
