# Cassandra B29 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/cached_rows_fail_threshold--rfp-static-fetch-whole-partition/cached_rows_fail_threshold--rfp-static-fetch-whole-partition.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/B29.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`;
`A17` = `REPO/experiments/OOM-exp/cassandra/default-heap/README.md`.

## Draft

- Category: **no – survives**, "Default run at": **15,872 MiB only: below the shipped default** (`DRAFT:73`, source `IDX:171`).
- Check reason (`DRAFT:130`): "only 15,872 MiB named (†: shipped G1 heap is 31,744 MiB)"; other sources: "case: no – survives, yes".

## Proposed

**`not run at default`** (fallback, if the owner keeps the A17 / D6 reasoning: `no – survives` with the "15,872 MiB only: below
the shipped default" label, as the draft has it).

B9 trap checked: B29's 15,872 MiB **is the heap** (budget-search column "Heap · Q", run S15872M), with the direct limit also
15,872 MiB (`cassandra-env.sh` with a hand-set heap on pc72). The shipped 31,744 MiB heap was never run.

The one 15,872 MiB run survived (0/1): 61/96 queries answered, 35 cancelled at the 5 s read deadline, live heap after Full GC
up to 11,831 MiB (74 %), STW ≤ 3 % (not service loss). Does that survival carry over to 31,744 MiB? The rule's two conditions:

1. **Did the load need to scale with the heap? Yes.** The search scaled concurrency with the heap (Q = 8 / 16 / 32 / 48 / 64 at 2 / 4 / 8 / 12 / 15.5 GiB), and every step below 15,872 MiB OOMed. The 31,744 MiB analogue (Q ≈ 128) was not run; the same Q = 64 load on a bigger heap would not test the default.
2. **Was the run cut short by a time or operation cap? Yes, both.** Each run issues a fixed 96 test queries (D = 96 partitions, "1.5 waves at Q = 64"), and what stopped the growth is the 5 s read deadline, which the case itself calls "a time bound, not a memory bound".

Neither condition holds, so the survival does not imply survival at 31,744 MiB. The case also gives no heap-independent memory
bound that would allow `no – by own bound`: the 32 READ permits cap concurrent builds (32 × ≤ 540 MiB transient ≈ 17 GiB), but
retained responses come on top and are bounded only by time (11.8 GiB live at 15,872 MiB was builds plus retained responses).

## Budget actually run

| Run | Heap | Direct | Q | Result |
|---|---|---|---|---|
| T1–T3 (verified arm) | 2 GiB | 15,872 MiB (resolved) | 8 | heap OOM 3/3 |
| S4G | 4 GiB | 15,872 MiB | 16 | heap OOM 1/1 |
| S8G | 8 GiB | 15,872 MiB | 32 | heap OOM 1/1 |
| S12G (bisect, D10) | 12 GiB | 15,872 MiB | 48 | heap OOM 1/1 (largest failing heap) |
| S15872M | **15,872 MiB heap** (below the shipped default) | 15,872 MiB | 64 | survived 0/1 ("boundary"): 35/96 cancelled at 5 s |
| 31,744 MiB heap | — | — | — | never run |

## Deciding quotes

- `CASE:20-21`: "Budget search: OOM at 4 GiB (Q = 16), 8 GiB (Q = 32)" / "and **12 GiB (Q = 48)**; 15,872 MiB at Q = 64 survives because the 5 s read deadline cancels 35 of 96 queries (boundary)."
- `CASE:342-344`: "**15,872 MiB** (cassandra-env's heap for this node class), **Q = 64** (needs ≥ 54 retained responses of 288 MiB at once while" / "builds run 32 at a time; uncertain, recorded as the boundary if it survives). D = 96 partitions suffice for 1.5 waves at Q = 64." / "Report the largest failing heap."
- `CASE:416`: "| Run (EST) | Arm · template · build | Heap · Q | Outcome | Test queries (96) | …"
- `CASE:427`: "| S15872M 21:25 | search | **15,872 MiB** · 64 | survived (**boundary**) | 61/96, 1 row each; **33 read timeouts + 2 read failures** (`QueryCancelledException` at the 5 s deadline), latency median 4.7 s, max 5.3 s | 2 · +96 · +96 | ReadStage active max 32 (READ permits), NTR 64; live after Full GC up to **11,831 MiB (74 %)**, after-GC max 14,087 MiB; STW ≤ 3 % | …"
- `CASE:454-456`: "The search follows the 32 READ permits: Q = 16 / 32 / 48" / "put 16 / 32 / 32 builds in flight and OOM at 4 / 8 / 12 GiB. At 15,872 MiB, 32 builds plus retained responses peaked at 11.8 GiB live;" / "the remaining queries waited past the 5 s deadline and were cancelled, which released their share."
- `CASE:506`: "| Budget search: 4 GiB Q 16 · 8 GiB Q 32 · 12 GiB Q 48 · 15,872 MiB Q 64 | 1/1 · 1/1 · 1/1 · 0/1 (35/96 cancelled at 5 s) | largest failing heap **12 GiB** (n/1) |"
- `CASE:536-537`: "At large heaps the 5 s read deadline and the 32 READ permits are what stop the growth. That is a time bound, not a memory bound" / "(15,872 MiB: 74 % live, 36 % of queries failed)."
- `3B:47`: "Nodes whose heap is ≤ 12 GiB are in the verified failing range; the shipped `cassandra-env.sh` auto heap on a large node (15,872 MiB here) survived one run with 36 % of the attack queries failing. |"
- `IDX:171`: "OOM up to 12 GiB (Q 48), 15,872 MiB survives via the 5 s read deadline"
- `A17:30-33`: "Not re-run: B9 and B29 (survive at 15,872 MiB; a larger heap cannot make them OOM sooner, so they stay "no – survives" with the 15,872 MiB label); *(Withdrawn for B9 … B29, covered by the same sentence, reads heap there (index row: OOM up to 12 GiB, 15,872 MiB heap survives through the 5 s read deadline), so the reason still holds for B29.)*"

## Conflicts and resolution

1. **A17 README / D6 vs this proposal (the owner should decide).** D6 (owner-approved 2026-12-17, `REPO/paper/a11-columns/check-proposals.md:3`, `:113-114`) only established that B29's 15,872 MiB is the heap, and kept A17's argument "a larger heap cannot make them OOM sooner". That argument is true for the *same* load, but it is not the rule given for this check: the survival came from a scaled load (Q = 64) on a fixed 96-query run, stopped by a time bound. Under the rule, B29 is `not run at default`. If the owner prefers to keep A17's reasoning, the draft's `no – survives` with the "15,872 MiB only: below the shipped default" label stands; it should then not be counted as a default-heap survival without that label.
2. **Stale wording in the sources (flag):** `CASE:342` "cassandra-env's heap for this node class" and `3B:47` "the shipped `cassandra-env.sh` auto heap on a large node (15,872 MiB here)" are the old CMS reading; on pc72 (125 GiB, G1) the auto heap is 31,744 MiB. The run itself used a hand-set 15,872 MiB heap, i.e. below the shipped default.
3. **Not `boundary below default`:** that category needs a no-OOM reading at the default (as C10, U10); B29's boundary (12 GiB, 15,872 MiB] lies wholly below it.
4. **Premise:** B29 also needs an external fault (a replica that missed writes past the hint window, F1, `CASE:535`); that affects the client-trigger label, not this column.

## Confidence

**Medium** (the readings are clear; the category depends on whether the owner applies the stated extrapolation rule or keeps the A17 / D6 shortcut).
