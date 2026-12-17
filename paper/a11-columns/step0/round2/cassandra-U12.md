# Cassandra U12 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/sstable-row-body-scratch-DOB--appended-collection-row-compaction/sstable-row-body-scratch-DOB--appended-collection-row-compaction.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/U12.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **not run at default**, "Default run at": – (`DRAFT:58`, source `IDX:154`).
- Check reason (`DRAFT:121`): "direct-memory endpoint: the default direct limit (heap/2) matters too".

## Proposed

**`no – by own bound (not run)`** (fallback: `not run at default` if the owner wants the bound to cover the flush,
streaming and index-build sites too, which the case did not exercise).

Endpoint: `OutOfMemoryError: Direct buffer memory` in the compaction thread's thread-local scratch `DataOutputBuffer`
(`expandToFit` ← `UnfilteredSerializer.serialize`). The shipped direct limit on the 125 GiB nodes is **15,872 MiB**; no U12 run
went above 3,072 MiB direct. The case file bounds the holder independently of the heap:

- **per thread:** the buffer grows ×2 to 64 MiB, then ×1.5 up to the Java array cap (`MAX_ARRAY_SIZE` = 2³¹ − 9); the largest
  peak (old + new live during the last copy) is **≈ 3,688 MiB** (row in (1,640.3, 2,048) MiB; the design table said 3,506 before
  the growth sequence was corrected); rows ≥ 2 GiB throw `BufferOverflowException` instead of growing. So "one thread cannot
  exceed ≈ 3,688 MiB + B_d".
- **threads:** `concurrent_compactors` = min(8, max(2, min(cores, data dirs))) = **2** with the shipped single data directory; it
  depends on cores and data directories, not on the heap.

Arithmetic at the shipped direct limit:

| Case | Bound | Share of 15,872 MiB |
|---|---|---|
| one compaction thread (case file) | ≤ 3,688 + B_d (≈ 50) ≈ 3.7 GiB | ≈ 24 % |
| two compaction threads, two such rows at peak at the same instant (case file: "double it", S3 not run) | ≤ 2 × 3,688 + 50 ≈ 7.4 GiB | ≈ 47 % |
| (my extension, not in the case's arithmetic) + the 2 `memtable_flush_writers` on the same buffer type | ≤ 4 × 3,688 + 50 ≈ 14.8 GiB | ≈ 93 % |

The case's own bound (one or two compaction threads) leaves the held direct memory at ≤ ≈ 47 % of the shipped budget. Only by
adding sites the case did not exercise, at simultaneous peaks, does it approach the limit, and it still stays below.

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| T ×3, N ×3 (verified arms) | 2,048 MiB | 1,024 MiB (`MAX_DIRECT_MEMORY_SIZE`, a 4 GiB node's values) | direct OOM 3/3 each (largest failing direct) |
| A, B, I (controls/intervention) | 2,048 MiB | 1,024 MiB | survive 3/3 each |
| S1, S1-c (1,000 MiB row) | 4,096 MiB | 2,048 MiB | 0/3 (row just below the 1,093.5 MiB band edge) |
| S2 (1,500 MiB row) | 6,144 MiB | 3,072 MiB | 0/3 (row just below the 1,640.3 MiB band edge) |
| shipped 31,744 MiB heap / 15,872 MiB direct | — | — | never run |

B9 trap: no 15,872 MiB reading exists for U12; the only "15,872 MiB" in the case file (`CASE:390`) is a wrong statement of the *heap* `cassandra-env.sh` would resolve (see Conflicts 2).

## Deciding quotes

- `CASE:150`: "`MAX_ARRAY_SIZE` = 2³¹ − 9 (`:118`, `:149-155`, `BufferOverflowException` above)."
- `CASE:166`: "| P4 | Compaction concurrency and rate | `CompactionExecutor` | `concurrent_compactors` = min(8, max(2, min(cores, data dirs))) = **2** (`DatabaseDescriptor.java:777-778`); `compaction_throughput` 64 MiB/s (a rate, not memory) | per node | bounds threads, not bytes |"
- `CASE:213-214`: "So at 1 GiB direct the endpoint is reached iff R > 432 MiB, and with one compaction thread no direct limit above ≈ 3,506 MiB +" / "B_d can be reached by this holder (claimed node range: RAM ≤ ≈ 14 GiB; two compaction threads with two such rows double it, arm S3)."
- `CASE:497-498`: "there: 96, 144, 216, 324, 486, 729, 1,093.5, 1,640.3, 2,047.99 MiB. Corrected bands: R ∈ (324, 486] peaks at 810, (486, 729] at" / "1,215, (729, 1,093.5] at 1,822.5, (1,093.5, 1,640.3] at 2,733.8, (1,640.3, 2,048) at 3,688."
- `CASE:548-552`: "**Budget search.** Largest direct limit that reached the endpoint here: **1,024 MiB** (n = 3/3 T, 3/3 N). 2,048 MiB (S1, 1,000 MiB" / "row) and 3,072 MiB (S2, 1,500 MiB row) did not (0/3, 0/3) … (peaks 2,733.8 and 3,688); one thread cannot exceed ≈ 3,688 MiB + B_d, and rows ≥ 2 GiB throw `BufferOverflowException`" / "(CASSANDRA-16764) instead. Those larger budgets are arithmetic, not readings."
- `CASE:561-562`: "**Limits.** One node, aarch64, single compaction thread; flush, streaming receive and index-build sites of the same buffer not" / "exercised; S3 (two threads) not run; the budget search above 1 GiB direct is arithmetic only."
- `3B:17`: "**Label: `client-triggerable · data role; replicas of the row's partition (steerable by key), repeatable, crash loop on restart; nodes with ≤ ~3 GiB direct (≤ ~12 GiB RAM)`**"
- `3B:36-38`: "Node size is the limit: verified at 1 GiB direct, arithmetic" / "up to ≈ 3 GiB direct; nodes whose resolved direct limit is ≥ ≈ 4 GiB are out of reach of one row on one thread (two" / "concurrent compactions of two such rows might reach them; not run)."
- `IDX:154`: "2,048/3,072 direct survived (rows below the ×1.5 band edges)"

## Conflicts and resolution

1. **Draft "not run at default" vs the bound.** True that no run used the shipped budget; but the case file states a heap-independent per-thread ceiling (array cap) and a thread count fixed by `concurrent_compactors`, which together keep the holder at ≤ ≈ 7.4 GiB, under half of the shipped 15,872 MiB direct. That is the D2 pattern (C1, S1, R7 in this batch) → `no – by own bound (not run)`.
2. **Case-file error (D6-type, flag for the owner):** `CASE:389-391` says "Unset on ms0611, `cassandra-env.sh` would give heap 15,872 MiB and direct 7,936 MiB (RAM > 31.75 GiB branch of `calculate_heap_sizes` …)". That is the CMS branch. With the shipped G1 on ms0611 (62 GiB RAM) it resolves **31,744 MiB heap / 15,872 MiB direct**, as B16's case file states for the same node (`REPO/experiments/OOM-exp/cassandra/cases/tombstone_failure_threshold--range-marker-bound-bytes/tombstone_failure_threshold--range-marker-bound-bytes.md:216-217`). The proposal uses 15,872 MiB direct; with the case's 7,936 MiB the bound (≤ 7.4 GiB for two threads) would be marginal, so this correction matters.
3. **Where the bound is weakest (why not "high"):** (a) `concurrent_compactors` rises to up to 8 on a node with ≥ 8 cores and ≥ 8 data directories (8 × 3,688 ≈ 29.5 GiB > 15,872), a deployment choice outside the shipped one-directory layout; (b) flush (2 writers), streaming receive and index-build sites use the same buffer and were not exercised; with the 31,744 MiB heap the memtable space is heap/4 ≈ 7,936 MiB, so a flushed fragment could also be ≥ 1.64 GiB. Each extra concurrent site needs its own ≥ 1.64 GiB row at its peak copy at the same instant. If the owner wants the bound to cover these, use `not run at default`.
4. **Heap side** (OC-85, merged row on heap ≤ 1.3 GiB, measured, not claimed, `CASE:562-563`) is irrelevant at a 31,744 MiB heap.

## Confidence

**Medium** (the bound is in the case file and has a 2× margin for its own two compaction threads; it does not cover the unexercised sites or many-data-directory nodes).
