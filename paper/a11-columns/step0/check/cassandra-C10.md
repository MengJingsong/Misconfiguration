# Cassandra C10 — OOM at the shipped default heap? (A11 step 0 check)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/max_concurrent_range_requests--empty-first-batch-full-page-fanout/max_concurrent_range_requests--empty-first-batch-full-page-fanout.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/C10.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`.

## Draft

- Category: **mixed / conditional**, "Default run at" – (`REPO/paper/a11-columns/default-heap-draft.md:64`, source `CASE:16`).
- Check reason (`default-heap-draft.md:135`): "index row silent; from case file; case-file clauses ambiguous or disagree (None, no – service loss only, no – survives)"; other sources: "case: no – service loss only, no – survives; 3-b: no – service loss only".

## Proposed

**`boundary below default`** — no OOM at the shipped 31,744 MiB heap (0/1, `CAL-auto`, readers swept 16 → 120), with an explicit largest failing heap of **8 GiB** (OOM at Q = 16, 1/1): boundary (8 GiB, 31,744 MiB].

Not `no – service loss only`: GC stop-the-world stayed ≤ 20 % per 60 s (the case's service-loss criterion is ≥ 90 % STW over ≥ 60 s, `CASE:393`); the service did collapse, but through `ReadTimeout`s caused by replica-side drops, not GC. Not `no – survives` alone: the case names a failing heap below the default and calls the auto-heap result "boundary, not a negative".

## Budget actually run

`CAL-auto`: coordinator (node 1) heap **31,744 MiB** (`-Xmx31744M`, `MAX_HEAP_SIZE` unset), direct auto 15,872 MiB, pc91 (125 GiB); one run, upward sweep Q = 16, 32, 48, 64, 96, 120 concurrent readers × 60 s each (`CASE:292`). Heap endpoint (direct not involved: "Direct stays far below its limit", `CASE:364`). Stage 3-b ran only 2 GiB coordinators (`3B:107`).

## Deciding quotes

- `CASE:19-20`: "Larger heaps fail at more readers: 4 GiB at 6, 8 GiB at 16; the auto heap (31 GiB) did not fail up to 120 because replica drops turned the reads into timeouts."
- `CASE:498`: "| `CAL-auto` (optional) | A / auto | test, 16→120 | survived to Q = 120 (**boundary**) | heap `-Xmx31744M`; Q 16: 1.42 pages/s, 74 errors/60 s, heap max 31,529 MiB, old post-GC max 30,297 MiB; Q 32–120: 0.02–0.25 pages/s, almost every query `ReadTimeout` (2,222 of 2,345 over the lifetime); drops 6,184 / 6,534; 0 full GCs, STW max 20 %/60 s; no OOM |"
- `CASE:553`: "| 8 GiB heap (CAL-8G) | OOM at Q = 16 (sweep, 1 run) — **largest failing heap tested** | 1/1 |"
- `CASE:554`: "| auto heap 31,744 MiB (CAL-auto) | no OOM up to Q = 120; the replicas' drops turn almost every query into a 10 s `ReadTimeout` from Q = 32, which caps the held set (boundary, not a negative) | 0/1 |"
- `CASE:564` (V7): "Upward search: OOM at 4 GiB and 8 GiB; the auto heap (31,744 MiB) did not OOM within Q ≤ 120."
- `CASE:587-589`: "At 4–8 GiB the 10 s waits lengthen holding and lower the useful throughput, and at the auto heap they stop the queries before the held set fills 31 GiB. The OOM Q values above 2 GiB are therefore drop-influenced; the 2 GiB result is not."
- `3B:32`: "at the auto heap (31,744 MiB) replica drops turned queries into timeouts (no OOM to Q = 120)"
- `IDX:160`: names 2, 4 and 8 GiB only ("4 GiB OOM at 6 readers, 8 GiB at 16"); silent on the default heap.

## Conflicts and resolution

1. **Draft keyword hits "service loss only" / "survives".** The "service loss" hit is the design's retry criterion (`CASE:393`) and the 3-b "Other tenants" text, not a reading at the default heap; the measured STW at 31,744 MiB was ≤ 20 %, so the owner's GC-service-loss category does not apply. "Survives" is accurate (no OOM) but the case explicitly labels it a boundary with a failing heap below it, which is exactly `boundary below default`.
2. **Why the survival is weak evidence of safety (flag for the owner):** (a) n = 1; (b) the held set at Q = 16 already reached heap max 31,529 MiB / old post-GC 30,297 MiB, i.e. the heap was effectively full before the replica drops turned queries into timeouts; (c) the no-OOM is attributed to replica-side outbound drops in a stand-in topology (3 instances on one host, RF 1, `CASE:20`), so a real cluster could behave differently. A cautious owner could instead choose `mixed / conditional` (the draft's value) on the grounds that the default-heap result is a topology-dependent artefact; I prefer `boundary below default` because the case names the boundary explicitly and the category definition fits.
3. **Handoff** (`REPO/paper/a11-columns/HANDOFF-default-heap.md`, step 1 A1 notes): "C10（convergence）草稿标'混合'：31 GiB 下到 120 个并发都没失败，已有读数，不用跑" — consistent with this proposal (no re-run needed); it groups C10 with "混合" only because the handoff's tables merge mixed and boundary ("'混合'含'边界低于默认堆'").

## Confidence

**Medium-high** (the readings are unambiguous; the choice between `boundary below default` and `mixed / conditional` is a labelling judgement given the drop artefact).
