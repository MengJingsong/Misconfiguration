# Cassandra U3 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/items_per_collection--whole-collection-read-materialization/items_per_collection--whole-collection-read-materialization.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/U3.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **mixed / conditional**, "Default run at": **31,744 MiB** (`DRAFT:34`, source `CASE:16`).
- Check reason (`DRAFT:112`): "index row silent; from case file; case-file clauses ambiguous or disagree (None, no – service loss only, no – survives, not run at default)"; other sources: "case: no – service loss only, no – survives, not run at default; 3-b: no – survives".

## Proposed

**`not run at default`.**

No valid U3 run used the shipped 31,744 MiB heap. The only attempt at it (HS16G, `MAX_HEAP_SIZE` unset) was killed by the
harness's 30 G guard scope during JVM start, before any client ran, and was recorded as **invalid**. The top valid step was an
explicitly set **15,872 MiB heap** (below the shipped default): 0/3 OOM within the 180 s window, GC service loss 3/3.

That survival does **not** carry over to 31,744 MiB, by both conditions of the rule:
1. the load was scaled with the heap (M = 10⁶ items per set at 2 GiB → 8·10⁶ at 15,872 MiB, "M scaled to the heap"), so a 31,744 MiB run would need a new, larger load (the design planned `s8m` again, a "harder step");
2. the run was cut short by a time cap: the case says "the window, not the heap, sets the boundary there" (time to OOM grows ∝ M).

So neither `no – survives` nor `no – service loss only` can be read for the default; and the draft's "Default run at 31,744 MiB" is
wrong (it picked up the invalid HS16G line / the "31744" tokens of amendment A4).

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| T1–T3 (verified arm) | 2,048 MiB (`MAX_HEAP_SIZE=2G`) | auto, resolved 15,872 MiB (D2) | heap OOM 3/3 |
| HS4G | 4,096 MiB | auto | heap OOM 1/1 |
| HS8G, r2, r3 | 8,192 MiB | auto | heap OOM 3/3 (largest failing heap) |
| HS16G | unset → 31,744 MiB | auto | **invalid**: cgroup guard kill at JVM start, no client ran |
| HS16Gx, r2, r3 | **15,872 MiB heap, set explicitly** (`MAX_HEAP_SIZE=15872M`) | auto | no OOM within 180 s 0/3; GC service loss 3/3 |
| 31,744 MiB valid run | — | — | not run |

B9 trap: the 15,872 MiB here **is the heap** (`MAX_HEAP_SIZE=15872M`, `CASE:361`), not the direct limit. Endpoint is the Java heap; direct is not involved.

## Deciding quotes

- `CASE:20-21`: "**8 GiB (3/3, largest failing heap)** with M scaled to the heap; at 15872 MiB no OOM came within the 180 s window (0/3) but the node" / "was in GC service loss (≥ 90 % STW) for the whole window."
- `CASE:358`: "| HS16G | S8 heap search, `MAX_HEAP_SIZE` unset, `s8m`, guard 30G | 16 | none (no client started) | **invalid**: cgroup OOM-kill during JVM start (journal, 2 s after start; unset heap resolves to 31744M with G1 > guard; A4) | — |"
- `CASE:361`: "| HS16Gx | S8 heap search, `MAX_HEAP_SIZE=15872M` (A4), `s8m` (M = 8·10⁶), guard 30G | 16 | … | **no OOM** in the window (no `OutOfMemoryError` up to the stop at ≈ 290 s; `stopdaemon` failed, killed by the harness after 90 s); **service loss** | post-GC peak 15852 of 15872 MB …"
- `CASE:372`: "| 15872 MiB (set) | `s8m` (8·10⁶) | HS16Gx, r2, r3 | **0/3** within the window | — | boundary: no OOME in 180 s (to the stop at ≈ 290–315 s), but service loss 3/3 (heap pinned at 15.83 of 15.87 GB, ≥ 90 % STW from ≈ 1 min on) |"
- `CASE:373`: "| 31744 MiB (unset, automatic) | — | not run | — | — | climbing stopped at the first survivor (§2.7); HS16G with this heap was invalid (A4) |"
- `CASE:375-376`: "The time to the first OOME grows with H (≈ 10 s at 2G, 38 s at 4G, 111–144 s at 8G) because each read's row is M ∝ H items and" / "takes ∝ M to build; at 15872M it would come after the 180 s window, if at all — the window, not the heap, sets the boundary there."
- `CASE:450-451` (A4): "with the shipped G1 it is" / "**31744M**, so on pc99 an unset heap resolves to `-Xmx31744M` and `MaxDirectMemorySize` = 15872M"
- `CASE:480`: "| 31744 MiB (unset heap, automatic for G1 on pc99) | — | not run (climbing stopped at the first survivor; the first attempt was invalid, A4) | untested |"
- `CASE:515-516`: "**Top of the heap search.** The 180 s window, not the heap, bounded the search at 15872 MiB (time to OOME grows ∝ M); the shipped" / "automatic heap for G1 on pc99 (31744M, A4) was not tested. "Largest failing budget = 8 GiB" is under this window."
- `3B:30`: "| Environment | single node (coordinator = replica), 2 GiB heap (3/3), 4 GiB 1/1, 8 GiB 3/3; 15,872 MiB 0/3 OOM with ≥ 90 % STW for the whole window | — | …"
- `IDX:122`: "Largest failing heap: 8…" (silent on the default heap).

## Conflicts and resolution

1. **Draft "mixed / conditional" at "31,744 MiB".** No source reports a reading at 31,744 MiB; the 31,744 tokens come from the invalid HS16G attempt and the A4 explanation (`CASE:358`, `:450-456`). The one-line keyword hits (service loss, survives, not run) are all true of the 15,872 MiB step, not of the default. Resolved: `not run at default`.
2. **Could it be `no – service loss only` or `no – survives` by extrapolation from 15,872 MiB?** No: the load was scaled with the heap and the 180 s window cut the runs short (`CASE:375-376`, `:515-516`); the rule allows the extrapolation only when neither holds.
3. **3-b label** "OOM at heaps ≤ 8 GiB, GC service loss at 15.5 GiB" (`3B:14`) agrees; 3-b ran only 2 GiB (`3B:103`).
4. For the paper's evidence string: "below the shipped default: OOM up to 8 GiB 3/3; GC service loss without OOM at 15,872 MiB heap within a 180 s window 0/3; 31,744 MiB not run (one attempt invalid)".

## Confidence

**High.**
