# Cassandra U7 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/in_select_cartesian_product--modification-IN-product-row-build/in_select_cartesian_product--modification-IN-product-row-build.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/U7.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **not run at default**, "Default run at": – (`DRAFT:49`, source `CASE:438`).
- Check reason (`DRAFT:116`): "index row silent; from case file"; other sources: "case: not run at default, yes".

## Proposed

**`not run at default`** (confirm the draft).

The shipped-heap step (BA, auto 31,744 MiB) was planned but **skipped** by the design's own time rule. The largest heaps run were
8 GiB and 16 GiB, both ending in GC service loss without OOM **within their time caps** (10 min and 25 min), and the largest
heap that reached the OOM is 4 GiB (3/3).

The 8/16 GiB survivals do not carry over to 31,744 MiB: the load did not limit them (the search request builds 8·10⁸ rows ≈
72–128 GB, ≥ 2.2× even the shipped heap), the time cap did (STW ≥ 90 % for 500 s and 1,220 s while the build "creeps on"). That
is a run cut short by a time cap, so the rule does not allow the extrapolation either way. The "yes" keyword hit is the stage-1
prediction ("OOM … at every heap up to the node's own auto-sized 31,744 MiB", `CASE:25-26`), not a reading.

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| T-1..3 (verified arm), D-1..3 | 2 GiB | auto 15,872 MiB | heap OOM 3/3 (UPDATE), 3/3 (DELETE) |
| B4, R-1, R-2 | 4 GiB | auto 15,872 MiB | heap OOM 3/3 (largest failing heap) |
| B8, B8b | 8 GiB | auto 15,872 MiB | no OOM within the 10-min cap; GC service loss |
| B16 | 16 GiB | auto 15,872 MiB | no OOM within the 25-min cap; GC service loss (STW ≥ 90 % over 1,220 s) |
| BA | auto 31,744 MiB | auto 15,872 MiB | **not run** (skipped by §2.7) |

Heap endpoint; direct ("Netty frames … not the endpoint; recorded only", `CASE:154`). B9 trap: 15,872 MiB appears only as the direct limit.

## Deciding quotes

- `CASE:11`: "| Verdict | **true positive** — `verified-OOM · deployment` (2 GiB; largest OOM budget 4 GiB 3/3; 8 and 16 GiB: GC service loss without OOM within the caps) |"
- `CASE:212`: "| S (search) | UPDATE | 40,000 × 20,000 = 8 × 10⁸ | ≈ 480,060 B | 72–128 GB | ≥ 2.2× the auto heap 31,744 MiB ⇒ OOM at every searched budget |"
- `CASE:301-303`: "OOM at 4, 8, 16 GiB and at the auto 31,744 MiB, the time to OOM growing roughly with the heap (CAL's rows/s" / "gives the estimate; if the estimate for BA exceeds 25 min, skip BA and report 16 GiB as the largest tested)."
- `CASE:438`: "Not run: BA (auto heap 31,744 MiB; skipped by the §2.7 rule: 8 and 16 GiB did not reach OOM within their caps, so the estimate for BA exceeds the 25-min cap); …"
- `CASE:452-454`: "at 16 GiB likewise **GC service loss without OOM within the 25-min cap** (B16: ≈ 1.5 × 10⁸ rows of 110.6 B fill 16 GiB; full GCs then reclaim only 16–30 MiB each, so the build creeps on; STW ≥ 90 % over 1,220 s). BA skipped by the §2.7 rule (8 GiB did" / "not reach OOM in 10 min, so the 31,744-MiB estimate exceeds the 25-min cap)."
- `CASE:463-465`: "Largest heap budget that reaches the OOM: **4 GiB, 3/3** (B4, R-1, R-2). At 8 GiB" / "(B8, B8b) and 16 GiB (B16) the same 480 KB request ends in `verified-gap`-type **GC service loss without OOM** within" / "the 10-/25-min caps (STW ≥ 90 % over 500 s and 1,220 s); the auto heap (31,744 MiB) was not run (§2.7 rule)."
- `3B:22`: "| Environment | single node, 2 GiB 3/3, 4 GiB 3/3; 8 and 16 GiB GC service loss | — | No fault, restart or diagnostic aid in the test arm. |"
- `IDX:141`: "largest failing heap 4 GiB" (silent on the default).

## Conflicts and resolution

1. **"yes" keyword in the case file** is the stage-1 prediction (`CASE:25-26`, `:301-303`); the readings contradict it above 4 GiB. Not a reading.
2. **Handoff note** (`REPO/paper/a11-columns/HANDOFF-default-heap.md:150`): "U7（8、16 GiB 未到达 OOM）先读案例文件，可能不用跑". Reading the file: the 8/16 GiB results are time-capped GC service loss, not a bound; a paper check cannot settle 31,744 MiB either way (no heap-independent bound: the row build is unbounded, only time limits it). So the row stays `not run at default`; whether to run it is a B-batch decision (an OOM at 31,744 MiB would need > 25 min, ≈ 2× B16's fill, plus whatever GC thrash adds).
3. **3-b with authentication** (CassandraAuthorizer at 2 GiB: GC service loss with recovery, OOM 0/3, `3B:173-174`) concerns the client-trigger label, not the default heap.

## Confidence

**High.**
