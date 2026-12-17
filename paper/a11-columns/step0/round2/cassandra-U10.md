# Cassandra U10 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/default_page_size--unpaged-aggregate-whole-partition/default_page_size--unpaged-aggregate-whole-partition.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/U10.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **no – survives**, "Default run at": **31,744 MiB** (`DRAFT:52`, source `CASE:16`).
- Check reason (`DRAFT:117`): "index row silent; from case file".

## Proposed

**`boundary below default`** (fallback: `no – survives`; the reading itself is right, the label is the question).

One run at the shipped budget (CAL-31G: 31,744 MiB heap / 15,872 MiB direct on pc82, 125 GiB) swept c = 8 → 48 concurrent
unpaged aggregates and did **not** OOM (0/1). STW stayed ≤ 6 % per 60 s, so it is not GC service loss. The case names a failing
heap below the default — **16 GiB, 3/3** (CAL-16G + REP ×2) — and calls the 31 GiB result "the boundary". Boundary:
(16,384 MiB, 31,744 MiB]. Same shape as C10 (owner-confirmed `boundary below default`).

Why not a plain `no – survives`: the protection at 31 GiB is the 5 s read timeout, a **time** bound that the case says depends
on read speed ("the timeout bounds time, not bytes"), and at ≤ 16 GiB the same timeout did not stop the OOM. It is a
single run (n = 1), steps of 40 s, and c = 9–11 at 31 GiB was not tried. `boundary below default` records both facts (survived
at the default, fails below it) without claiming a bound.

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| T ×3 (verified arm) | 2,048 MiB | 1,024 MiB (a 4 GiB node's resolution) | heap OOM 3/3 (c = 1) |
| CAL-4G | 4,096 MiB | 2,048 MiB | heap OOM at c = 2 (1/1) |
| CAL-8G | 8,192 MiB | 4,096 MiB | heap OOM at c = 4 (1/1) |
| CAL-16G, REP-16384M-1, -2 | 16,384 MiB | 8,192 MiB | heap OOM at c = 10, **3/3** (largest failing) |
| **CAL-31G** | **31,744 MiB** (shipped) | **15,872 MiB** (shipped) | no OOM up to c = 48 (0/1); 3,054 "Query cancelled (timeout)"; STW max 6 %/60 s |

Heap endpoint (every OOM "Java heap space" in the replica buffer). Both shipped values ran together in CAL-31G (`CASE:428` lists `31744M/15872M`), so the B9 trap does not apply.

## Deciding quotes

- `CASE:21-23`: "The budget search fails at 2/4/8/16 GiB heaps (c = 1/2/4/10" / "concurrent queries; 16 GiB 3/3); at 31 GiB (pc82's own resolution) no OOM up to c = 48, where the 5 s read timeout" / "cancels every read before its buffer outgrows the heap (boundary)."
- `CASE:202`: "| `31G` | 31744M / 15872M | ≥ 62 GiB RAM, **pc82's own resolution** |"
- `CASE:490`: "| CAL-31G | 31744M / 15872M | c=8: 72 (mean 4.13 s; heap max 29,448 MiB, old post-GC max 5,761 MiB); c=12: 10 (64 RT, 11 RF); c=16 … 48: **0** (RT 84–374 per step, RF 2–48) | **survived to c = 48** (incl. the +1 step); 3,054 "Query cancelled (timeout)"; ReadStage active capped at 32; heap max ≤ 25.9 GiB at c ≥ 12; RSS 34 GB; STW max 6 %/60 s | – |"
- `CASE:493-497`: "**Largest failing budget: 16384M / 8192M (the full resolution of a 32 GiB node),**" / "**3/3 at c = 10.** At 31744M / 15872M (pc82's own resolution) the endpoint was not reached in the planned steps: up to" / "c = 8 the reads complete (≈ 4.1 s each, 8 × ≤ 1.6 GiB of buffers), and from c = 12 the reads slow past the 5 s read" / "timeout and are cancelled per row … before their buffers" / "reach the heap: the boundary. The c = 9–11 interval at 31 GiB was not in the planned list and was not tried."
- `CASE:529-531`: "at 31 GiB (pc82's own resolution) no OOM up to c = 48 because the 5 s read timeout cancels every read from c = 12 on" / "(3,054 cancellations, 0 useful queries) — the timeout bounds time, not bytes, and at ≤ 16 GiB it did not prevent the OOM" / "(CAL-16G and REP-2 died while reads were already timing out)."
- `CASE:560-562`: "The 31 GiB boundary is "no OOM at c = 8 and c ≥ 12 within 40 s" / "steps"; c = 9–11 at 31 GiB was not tried (outside the frozen list). The 5 s timeout's protection depends on read speed:" / "on faster hardware a read serializes more bytes before the timeout, on this node 1 GiB takes ≈ 3.5 s alone."
- `3B:31`: "At 31 GiB the 5 s timeout cancelled reads before their buffer outgrew the heap (no OOM up to c = 48): the timeout is the only bound and it depends on read speed |"
- `3B:37`: "Holds at heaps ≤ 16 GiB (tested); at 31 GiB the read timeout bounded it on that hardware."
- `IDX:144`: "One unpaged count(v) over ≈ 1 GiB OOMs at 2 GiB 3/3; paging on 0/3; largest failing heap 16 GiB (overlaps U4)"

## Conflicts and resolution

1. **Draft `no – survives` vs the case's own word "boundary".** Both are true of CAL-31G; the category list has `boundary below default` for exactly "no OOM at the default, failing heap named below it", and the owner used it for C10 on the same kind of evidence. The keyword extraction missed the index's "largest failing heap 16 GiB" as a boundary (the script's boundary refinement looks for explicit boundary text in the index row). Resolved: `boundary below default`.
2. **Not `no – service loss only`:** STW max 6 %/60 s at 31 GiB (`CASE:490`); the service did collapse (0 useful queries from c = 16) but through read timeouts, not GC.
3. **Strength of the survival (flag):** n = 1; 40 s steps; c = 9–11 untried; the protecting bound is time-based and hardware-dependent (`CASE:560-562`). At c = 8 the heap max already reached 29,448 MiB (mostly garbage: old post-GC 5,761 MiB). A cautious owner could choose `mixed / conditional`; I prefer `boundary below default` because the case states the boundary explicitly.

## Confidence

**Medium-high** (the reading is unambiguous; `boundary below default` vs `no – survives` is a labelling choice, with C10 as precedent).
