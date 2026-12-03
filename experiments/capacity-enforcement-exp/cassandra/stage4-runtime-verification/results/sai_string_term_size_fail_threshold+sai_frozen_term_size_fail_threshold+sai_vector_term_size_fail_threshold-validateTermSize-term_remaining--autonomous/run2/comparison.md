# Order 205 — run 1 vs run 2 comparison (README "Compare and decide")

Written 2026-12-03 after run2-conclusion.md (sha256 537c98c9…a45031) was finished; only then were run 1's results
(`cassandra/stage4-runtime-verification/results/<stem>.md`) and case section D read. Criteria: agreement-criteria.md
(sha256 87b7b08f…11e2c3, written before any run-2 reading). run1/ excerpts not needed (the results file quotes every value).

After reading run 1, one like-for-like re-run was added: run 2's C6 had also run the optional vec2 before flushing, so its C6
flush (9,372,418 B) was not comparable to run 1's vec1-only C6 flush. `C6vec1only` (fresh node, same ms0604, lock re-taken
11:13–11:19 MST; `cluster/cl-C6vec1only.log`) reproduced the vec1-only procedure. Correction to run2-conclusion.md's header:
the first lock was released ≈ 11:06 MST, not 11:24.

## Agreement per criterion

| Observable | Run 1 | Run 2 | Criterion | Agree? |
|---|---|---|---|---|
| Unit boundary 8191/8192/8193 | T/T/F | T/T/F | exact | yes |
| Unit refused/admitted pattern (14 tests) | as B2f | identical | exact | yes |
| Unit non-zero mem (7,062,336; 7,078,368; 630,656; 486,592; 716,560/2,836,992/7,062,416; 3,400,200) | values | byte-identical | ±5 % | yes |
| Unit vector overwrite memAfter | 0 | 0 | exact | yes |
| Unit hits / ANN rows | as table | identical | exact | yes |
| Unit diskFlush / diskRebuilt (12,333,402; 12,345,826; 3,309,218; 24 B …) | values | byte-identical | ±5 % / side | yes |
| Unit liveDiskSpaceUsed | 6,205,431 / 18,539,037 … | 6,205,425 / 18,539,031 … | ±5 % | yes (< 0.01 %) |
| Unit sweep ordering | 8 < 16 < 32 | same | exact | yes |
| Unit tests passed, reps | 14/14 × 3, identical | 14/14 × 3, identical | exact | yes |
| Unit refusal lines | 2851 / rep | 2851 / rep | in shape | yes |
| C1 MemtableIndexBytes idx_big / idx_frz / idx_small | 0 / 0 / 2,509,760 | 0 / 0 / 2,509,728–2,509,856 | exact zero; ±10 % | yes |
| C2 MemtableIndexBytes idx_big / idx_frz | 28,236,736 / 28,302,496 | 28,236,640–800 / 28,302,304–368 | ±10 % | yes |
| MemtableOnHeapDataSize t_big C1 / C2 | 25,586,000 / ≈ 53.82 M | 25,584,000 / 53,820,768–53,822,640 | ±10 % | yes |
| `[B` live C2 − C1 | +66,593,520 | +66.57 MB (medians 141.34 M − 74.77 M) | shape + ±25 % | yes |
| SAI disk C1 / C2 / C3 / C4 (big, frz) | 24 B / 49,251,334, 49,315,694 / 24 B / 49,251,334, 49,315,694 | identical (3 reps) | side; ±5 % | yes |
| Data.db t_big, t_frz C1 vs C2 | ≤ 0.001 % | ≤ 0.004 % | ±5 % | yes |
| Probes C1/C2/C3/C4 | 0 / 1 / 0 / 1 | same | exact | yes |
| Refusal lines C1 / C2 / C3 | 4000 / 0 / 4000 | 4000 / 0 / 4000 | in shape | yes |
| No Data.db before manual flush | holds | holds (all 10 runs) | exact | yes |
| C5 vec1 MemtableIndexBytes / ANN / refusal | 0 / 0 / 500 | 0 / 0 / 500 (×3) | exact | yes |
| C5 vec2 MemtableIndexBytes / ANN | 0 / 5 | 0 / 5 (×3) | exact | yes |
| C5 MemtableOnHeapDataSize vec1 → vec2 | 4,860,000 → 14,456,500 | identical (×3) | ±10 % | yes |
| C5 flush / rebuild disk | 4,688,418 / 24 B | 4,688,418 / 24 B (×3) | ±5 % / side | yes |
| C6 vec1 MemtableIndexBytes / MemtableOnHeap / ANN | 4,988,500 / 9,848,500 / 5 | identical | ±10 % / exact | yes |
| C6 flush (vec1 only) | 4,688,418 | 4,688,418 (C6vec1only); 9,372,418 in the vec1+vec2 run (different procedure, not compared) | ±5 % | yes (like-for-like) |
| Vector memtable real heap (`[F` live) | not measured (run 1 gap, §4.2(c), §5.2) | C5: 240 B → 240 B (vec1) → **4,729,416 B** (vec2, ×3); C6: **4,732,000 B** after vec1 (×2) | run-2 only | n/a — new evidence |
| Matched rows, per constraint per tier | B2g "predictions hold"/B3g row 1, with recorded gauge gap | same rows, same two instrument misses | exact | yes |
| Bypass (b) | confirmed both tiers (index evidence) | confirmed both tiers (index evidence + real heap) | exact | yes |

No criterion failed. Readings also agree with each other on the instrument explanations (gauge blind to `MemtableIndex.update`;
`liveDiskSpaceUsed` includes SAI components; `[B` does not see `float[]`).

One reasoning difference, not a verdict difference: run 2's deviation 3 says the refusal log prints one line per refused term
(message formatted per key before NoSpamLogger). Run 1 noted that NoSpamLogger dedups an identical message within a minute.
Both hold: the message is per key, and vec2 re-sends the same keys with the same term size within a minute of vec1, so those
identical messages can be suppressed. Neither run uses "no refusal line on overwrite" as evidence; nothing depends on it.

## Final verdict (README row: "Run 2 matches run 1's §9a row, readings within the agreed tolerance → Verdict: that row")

| Constraint | Unit | Cluster | Effect |
|---|---|---|---|
| `sai_string_term_size_fail_threshold` | Confirmed | Confirmed | caps |
| `sai_frozen_term_size_fail_threshold` | Confirmed | Confirmed | caps |
| `sai_vector_term_size_fail_threshold` | Confirmed with bypass | Confirmed with bypass (now also on real heap: overwrite puts 4.73 MB of `float[]` on heap at 8KiB = the admitted 32KiB amount, gauge 0) | caps only on some paths (bypass) |

**Outcome class: true positive** — string TP, frozen TP, vector TP with the recorded overwrite bypass; both tiers, both runs.
Run 2 closes run 1's open gap (§5.2): the bypass is shown on the real heap resource, not only on ANN/flushed bytes.

## Notes for the owner (not verdict-changing)
- The `MemtableIndexBytes` gauge under-counts **every** vector overwrite, not only the bypass: in C6 vec2 (admitted, 32KiB) the
  gauge stayed 4,988,500 while `[F` doubled to 9,467,024 and the flushed index doubled to 9,372,418 B (old and new vectors both in
  the graph until rebuild, 4,706,842 B). A monitoring gap beside the bypass.
- After `nodetool flush`, ≈ 4.0–7.7 MB of `float[]` stays live (C5 3,988,608; C6vec1only 4,182,480; C6 vec1+vec2 7,653,712) —
  heap held for the flushed vector index outside the memtable; not explained, outside the claim.
