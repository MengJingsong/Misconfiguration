# Cassandra U13 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/sai_rowmapping--flush-offheap-trie-per-writer/sai_rowmapping--flush-offheap-trie-per-writer.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/U13.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`SRC` = `REPO/systems/cassandra/source`.

## Draft

- Category: **mixed / conditional**, "Default run at": "15,872 MiB only: below the shipped default" (`REPO/paper/a11-columns/default-heap-draft.md:62`, source `IDX:158`).
- Check reason (`default-heap-draft.md:124`): "index clauses ambiguous or disagree (no – survives, yes); only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB); direct-memory endpoint: the default direct limit (heap/2) matters too"; other sources: "case: no – survives, yes".

## Proposed

**`no – by own bound (not run)`**, supported by a survival at the half-size pairing. Fallback: `no – survives` with "Default run at" = "15,872 MiB heap / 7,936 MiB direct only: below the shipped default".
Not `mixed / conditional`: the one OOM near the default size (15,872 MiB heap / **2,048 MiB** direct) used an explicitly set direct limit 1/7.75 of the shipped 15,872 MiB direct; it is not a run at the shipped budget. Not `yes`.

## Which "15,872 MiB" this is

Both 15,872 MiB readings in the draft are the **heap**, not the direct limit:
- 15,872 MiB heap / **2,048 MiB direct (explicit `MAX_DIRECT_MEMORY_SIZE`)**: OOM 1/1 (`m16-2g-1`).
- 15,872 MiB heap / **7,936 MiB direct** (the case's "env.sh pairing on ms0617"): no OOM 1/1 (`c0-16g-env`, peak direct 2,413 MiB).

The case calls 15,872 / 7,936 MiB "what `cassandra-env.sh` resolves on ms0617 itself" (`CASE:212`, `:296`, `:302`); that is the CMS branch. Under the shipped G1 a 62 GiB node resolves 31,744 MiB heap / 15,872 MiB direct (same correction as check-proposals D6). So the survival run is at exactly half the shipped heap and half the shipped direct (same ratio, direct = heap/2). The shipped pair 31,744 / 15,872 MiB was never run.

## Budget actually run

| Heap / direct | n/N OOM | note |
|---|---|---|
| 8 GiB / 1 GiB (verdict) | 3/3 | explicit direct = heap/8 |
| 4 GiB / 512 MiB | 3/3 | explicit |
| 15,872 MiB / 2,048 MiB | 1/1 | explicit, direct ≈ heap/7.75 |
| 4 GiB / 768 MiB | 0/3 | boundary |
| 2 GiB / 512 MiB | 0/3 | |
| 4 GiB / 2 GiB, 8 GiB / 4 GiB, 15,872 / 7,936 MiB (direct = heap/2) | 0/1 each | peaks 629, 1,261, 2,413 MiB (≈ 0.3 of the limit) |
| 31,744 / 15,872 MiB (shipped) | — | not run |

## Deciding quotes

- `IDX:158`: "4 GiB/512 MiB OOM 3/3, 15,872 MiB/2 GiB OOM 1/1; cassandra-env.sh pairings (direct ≥ heap/2) all survive at ≈ 0.3 of the limit"
- `CASE:115` (§2.4 table): "| 15872 MiB | ≈ 1.16 M | ≈ 1.3 GiB (1.1–1.6) | **2 GiB − 256 B** (jump 1 → 2 GiB; under the 2 GiB hard limit) | ≈ 23 MiB |"
- `CASE:128`: "**General law to check:** OOM at the first big flush iff 2^⌈log2(r·H/12)⌉ + B0 > D (one writer), or about twice that with overlapping writers. Since 2·2^⌈log2(r·H/12)⌉ ≤ r·H/3 < H/2 for r < 1.5, env.sh's pairing (D = H/2) is predicted safe at defaults with this key shape."
- `CASE:155`: "… A surviving test arm must have completed ≥ 4 flushes of ≥ 0.9 × predicted size to count as a valid survive."
- `CASE:251` (run table): "| m16-2g-1 | arm 8 | 15872 / 2048 MiB | 1,875,210; 11,799; 1,678 | 2 / 0; 641,830, 627,750 | 44.3 / 1581.1 | **OOM**, + 156 s …"
- `CASE:253`: "| c0-16g-env | C0-16 (A3) | 15872 / 7936 MiB (= env.sh on ms0617) | 4,526,970; 10,117; 6,803 | 8 / 6; 605,040 – 694,390 | 44.0 / 2413.1 | no OOM |"
- `CASE:264`: "**The largest failing direct limit found is 2 GiB (heap 15,872 MiB), 1/1;** … Every failing condition needs `MaxDirectMemorySize` < 2 × (mapping capacity per flush) + B0 ≈ 0.13–0.25 × heap with this key shape; the env.sh pairings tested (4 GiB / 2 GiB, 8 GiB / 4 GiB, 15,872 MiB / 7,936 MiB) did not fail."
- `CASE:282` (V6): "`memtable_heap_space` (heap/4), `memtable_cleanup_threshold` (1/3), `memtable_flush_writers` (2) …"
- `CASE:302`: "| 15,872 MiB heap | 2,048 MiB | 7,936 MiB (this is ms0617's full default) | 7,936 MiB (any node ≥ 31 GiB RAM) | 1/3.9 | 15,872 / 7,936 MiB: no OOM, peak 2,413 MiB |"
- `CASE:304`: "So the endpoint is reached only with an explicitly set `MaxDirectMemorySize` of about heap/4 or less (fail iff direct < 2 × 2^⌈log2(≈ 0.57 · heap/12)⌉ + ≈ 44 MiB with this key shape); at the pairing env.sh computes by itself it is not reached (peak ≈ 0.3 of the limit, including uncollected mappings of finished flushes)."
- `3B:32`: "At the pairing `cassandra-env.sh` resolves by itself (direct ≥ heap/2) all three heaps survived (peaks ≈ 0.3 of the limit); the case's own law says ≥ heap/2 is safe at defaults for this key shape"
- `3B:73-74`: "the OOM was reached only with / `MaxDirectMemorySize` set explicitly to heap/4 or less, and every `cassandra-env.sh` pairing survived."

## Own-bound arithmetic at the shipped budget (31,744 MiB heap / 15,872 MiB direct)

1. **Case's law** (`CASE:128`, `:304`), r ≈ 0.57 measured: r·H/12 = 0.57 × 31,744 / 12 ≈ 1,508 MiB → capacity per flush 2^⌈log2⌉ = 2,048 MiB (− 256 B); two overlapping writers + B0 ≈ 2 × 2,048 + 44 ≈ **4,140 MiB ≈ 26 % of 15,872 MiB**. This term grows with the heap, but always at ≈ H/8 vs D = H/2.
2. **Heap-independent cap** (the bound the rule asks for): each RowMapping trie is capped at 2 GiB ("under the 2 GiB hard limit", `CASE:115`; `SRC/src/java/org/apache/cassandra/db/tries/InMemoryTrie.java:46` "this trie has a fixed size limit of 2GB", `:110` `SpaceExhaustedException` "The hard 2GB limit on trie size has been exceeded"), and at most `memtable_flush_writers` = 2 memtables flush at once on one data directory (`CASE:282`; `SRC/conf/cassandra.yaml:885-886` "the number of memtable flush writer threads per disk / as well as the total number of memtables that can be flushed concurrently"; `DatabaseDescriptor.java:755` default 2 for one data dir). So live RowMapping direct ≤ 2 × 2 GiB + B0 ≈ **4.04 GiB ≈ 25 % of 15,872 MiB at any heap** — under the shipped direct limit with ≈ 3.9× margin. (Source lines are my reading of the pinned tree; the case file states the 2 GiB limit and the 2 writers.)
3. **Supporting reading**: 15,872 / 7,936 MiB (same direct/heap ratio as shipped) survived with 8 flushes started / 6 completed — a valid survive by `CASE:155` (≥ 4 full flushes), not cut short — peak 2,413 MiB = 0.30 of the limit, matching the law (2 × 1 GiB + 44 + uncollected finished mappings). The load (sustained writes) does not need to scale with the heap beyond running long enough to flush, which the 4-flush rule ensures; flush size scales by itself.

## Conflicts and resolution

1. **"yes" vs "no – survives"** in the index/case: the yes readings are all at an explicitly set direct limit ≤ heap/4 (the case's own caveat, `CASE:11`, `CASE:18`, owner to rule deployment vs diagnostic); the no readings are all at direct = heap/2, the shipped ratio. At the shipped budget only the latter shape applies → not mixed.
2. **"15,872 MiB" label**: both are heaps; none is the shipped value (31,744 MiB under G1). The direct-endpoint concern in the check reason is resolved by the arithmetic above: the shipped direct limit 15,872 MiB is ≈ 3.9× the heap-independent cap.
3. **Why own bound rather than plain `no – survives`**: the only survival is at half the shipped pair; the claim at the default rests on the case's law plus the 2 GiB trie cap × 2 writers, not on a shipped-budget run. If the owner prefers a run-based label, use `no – survives` with the 15,872 / 7,936 MiB "below the shipped default" tag.

## Conditions the result depends on (flag)

- **One data directory, default `memtable_flush_writers` (2)**: an operator who raises the flush writers raises the cap by 2 GiB per writer (e.g. 8 writers ≈ 16 GiB > 15,872 MiB). The case and 3-b say "Larger multiplicity (several SAI tables or data directories flushing together) could lower the needed ratio but was not tried" (`3B:75-76`, `CASE:309`); several tables do not add concurrent flushes beyond the writer count (yaml text above), multiple data dirs split one flush across per-disk writers.
- **r > ≈ 1.06** (longer or less compressible keys than 1,000 random chars; the design predicted r ≈ 1.0, measured 0.57) would make one flush's trie exceed 2 GiB at 31,744 MiB heap: that ends in `SpaceExhaustedException`, not a direct OOM, and still under the 2 × 2 GiB cap.
- Heap near full in C0/CTL/INT from memtable/flush load (`CASE:311`) — no heap OOM seen; not claimed by the case.

## Confidence

**Medium-high**: the arithmetic and the source cap are clear and the half-size pairing survived with a valid run; medium on the label choice (own bound vs survives at below-default).
