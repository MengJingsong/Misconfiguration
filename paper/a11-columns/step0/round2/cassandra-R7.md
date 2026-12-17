# Cassandra R7 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/concurrent_writes+max_mutation_size--inflight-DOB-fill-R7/concurrent_writes+max_mutation_size--inflight-DOB-fill-R7.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/R7.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **not run at default**, "Default run at": – (`DRAFT:36`, source `IDX:124`).
- Check reason (`DRAFT:113`): "direct-memory endpoint: the default direct limit (heap/2) matters too".

## Proposed

**`no – by own bound (not run)`** (fallback: `not run at default`).

Endpoint: JVM direct-buffer OOM (`CommitLog.add` → `DataOutputBuffer.expandToFit` on `MutationStage`). The case file's own ceiling
arithmetic bounds the direct demand by two shipped settings that do not grow with the heap: `concurrent_writes` = 32 writer threads
and `max_mutation_size` = 16 MiB (each writer's scratch ≤ 2S, 3S transiently).

Arithmetic (`CASE:151-158`, JDK direct counter):

| Term | MiB |
|---|---|
| idle baseline B0 | 50 |
| networking pool at cap + 1 chunk | 136 |
| 32 writers × 2S (S = 16,776,192 B) | 1,024 |
| **sum, all writers holding 2S** | **1,210** |
| + transient copy (≤ 32 × S) | ≤ 512 |
| **worst case** | **≤ 1,722 ≈ 11 % of the shipped 15,872 MiB direct** |

Even adding the internode receive queue on top (K, fixed at its 544 MiB contract: 512 MiB global reserve), the total is
≈ 2.3 GiB ≈ 14 % of 15,872 MiB. None of the terms scales with the heap; the 31,744 MiB heap is not the endpoint (default
`allocate_type` DIRECT). The one run at the shipped direct limit agrees: the 60 s shakedown at auto (15,872 MiB direct, 2 GiB heap)
stayed alive with U_peak 1,292 MiB, matching the ceiling (it is labelled "not a reading", so it corroborates, it is not the basis).

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| SHAKE_auto (60 s, "not a reading") | 2,048 MiB | auto = **15,872 MiB** (shipped direct) | alive, U_peak 1,292 MiB |
| E_d896_r1–r7 (verified arm) | 2,048 MiB | 896 MiB (explicit) | direct OOM 6/7 (4/5 valid) |
| H_d1024_r1–r5 | 2,048 MiB | 1,024 MiB | direct OOM 2/5 (largest failing direct) |
| H_d1152 | 2,048 MiB | 1,152 MiB | 0/1 |
| 31,744 MiB heap | — | — | never run |

B9 trap: the only 15,872 MiB in R7 is the **direct** limit (heap 2 GiB), in the shakedown only.

## Deciding quotes

- `CASE:135`: "| V direct | budget (the dial) | `MAX_DIRECT_MEMORY_SIZE=896M` for the endpoint condition (documented `cassandra-env.sh` override); 1,024 / 1,152 in the upward search; unset (auto) in the shakedown — resolves to **15,872 MiB** on the m400 (½ RAM 32,124 > 31,744 → 31,744/2) |"
- `CASE:155-158`: "| 32 writers × 2S16 standing (S16 = 16,776,192 B → 2S ≈ 32 MiB) | 1,024 |" / "| **Sum (all writers holding their doubled buffer)** | **1,210** (run 2 measured U_peak 1,212 at auto) |" / "| + transient doubling copy (≤ 32 × S) | up to + 512 |" / "| Budget | 896 (endpoint condition) → demand exceeds it by ≥ 314 MiB when ≥ 22 writers hold 2S at once |"
- `CASE:355`: "| SHAKE_auto (60 s) | auto 15,872 | alive | — | — | **1,292** | 544 | 1,953 | 39 % / 47 % | 92 | 0 | shakedown passed (pred. U ≥ 1,100); …"
- `CASE:450-451`: "Unconstrained, the scratch pushes U to 1,292 MiB (shakedown at auto). **Upward search:** the largest budget with the" / "endpoint is **1,024 MiB (2/5)**; 1,152 MiB 0/1 (U at the cap, 96 forced GCs)."
- `CASE:476-479`: "**Classification.** Unprotected accumulation: per-thread in-flight scratch (≤ 2(M − 13) ≈ 32 MiB, 3S transient) ×" / "`concurrent_writes` threads with no aggregate memory bound; … Interpretation: configuration-sizing gap (the default thread count × default" / "mutation cap exceeds the default direct budget of small nodes)"
- `3B:15`: "**Label: `client-triggerable given a small node (direct limit ≤ ≈ 1 GiB: the cassandra-env.sh value on a ≤ 4 GiB-RAM node, or an explicit MAX_DIRECT_MEMORY_SIZE) · data role (MODIFY); …`**"
- `3B:27`: "Measured unconstrained peak 1,292 MiB. 1,152 MiB 0/1. Ceiling ≈ 1.2–1.7 GiB (32 × 2–3 × 16 MiB + pools). So any node with ≥ 8 GiB RAM at automatic settings (direct ≥ 2 GiB) is out of reach of this holder."
- `3B:70-71`: "The holder's ceiling (≈ 1.2–1.7 GiB) exceeds only the direct limits of nodes with ≤ 4 GiB RAM or an explicit small" / "limit."
- `IDX:124`: "Heap was 2,048 MiB and direct memory 896 MiB" (silent on the default).

## Conflicts and resolution

1. **Draft "not run at default" vs the bound.** True that no run used the shipped heap, but the case file and 3-b file both state a heap-independent ceiling (≈ 1.2–1.7 GiB) far below 15,872 MiB direct, and the shakedown at the shipped direct limit fits it. This is exactly the D2 pattern (C1, S1): `no – by own bound (not run)`.
2. **Is the bound really heap-independent?** `concurrent_writes` (32) and `max_mutation_size` (16 MiB = half the 32 MiB commit-log segment) are fixed yaml defaults; the networking pool is at its 128 MiB cap (`CASE:154`); the receive-queue reserves are fixed (`3B:24`: "4 MiB per connection, 128 MiB per peer, 512 MiB global"). Only an operator raising `concurrent_writes` (thread count) would move it. Holds.
3. **Heap side.** The ONHEAP intervention (non-default `-Dcassandra.dob.allocate_type=ONHEAP`) moved the scratch to the 2 GiB heap and OOMed it 2/3 (`CASE:445-446`); at the shipped default (DIRECT) and 31,744 MiB heap the same ≤ 1.7 GiB would be ≈ 5 % of the heap even if it were there. Not a conflict.

## Confidence

**High** (the arithmetic is the case file's own, with ≈ 9× margin; the only judgement is whether to use the bound category or stay with `not run at default`).
