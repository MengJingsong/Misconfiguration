# HBase B9 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/hbase/cases/hbase.server.scanner.max.result.size--tripped-multi-cap-adds-stringified-exception-per-action/hbase.server.scanner.max.result.size--tripped-multi-cap-adds-stringified-exception-per-action.md`;
`3B` = `REPO/experiments/OOM-exp/hbase/stage3b-client-trigger/B9.md`;
`IDX` = `REPO/experiments/OOM-exp/hbase/cases/_INDEX.md`.

## Draft

- Category: **no – service loss only** (`REPO/paper/a11-columns/default-heap-draft.md:104`, source `IDX:21`).
- Check reason (`default-heap-draft.md:137`): "also states a heap boundary (heap boundary 4 GiB)"; other sources: "case: no – service loss only, no – survives, yes; 3-b: no – service loss only, yes".

## Proposed

**`no – service loss only`** (confirm the draft): at the shipped 30.0 GiB heap T-D **0/3 OOM** within the 1,200-s budget, 3/3 GC service loss (≥ 96.9 % of +60…+1,200 s in Full GC) followed by a ZooKeeper-expiry abort line; the A1 arm TR-D (report-thread render left in) also **0/1 OOM**, ZK-expiry abort and RS exit at +228.8 s. The heap boundary (OOM at ≤ 4 GiB, not at 8 GiB) is a fact to carry in the evidence text, not a reason to change the category: the default-heap outcome is service loss, not survival, so `boundary below default` (which in the draft means "no OOM and the node keeps going", e.g. C10, Hadoop B8) would understate it.

## Budget actually run

RegionServer heap unset → **MaxHeapSize 32,210,157,568 B = 30.0 GiB** (CMS; direct = heap, not involved), pc99 (125 GiB). Heap endpoint. Load at default: 30 raw-RPC multis × 2.5 M Gets (one per handler; k scaled ⌈1.5 × heap / 2.2 GiB⌉ by the design rule, 30 = all handlers).

| Run | Heap | Result |
|---|---|---|
| T-S ×3 (+ TR-S, RAW-S, diag) | 2 GiB | heap OOM 3/3 |
| b-4g | 4 GiB | heap OOM 1/1 (+960 s) |
| b-8g | 8 GiB | no OOM in 1,200 s (GC thrash); `Java heap space` ≈ 1.5 min after the window, during the harness stop (not counted) |
| td-1..3 (T-D) | 30.0 GiB | no OOM in 1,200 s; GC service loss + ZK-expiry abort 3/3; JVM kept thrashing to the window end |
| tr-d-1 (TR-D, A1) | 30.0 GiB | no OOM; ZK-expiry abort, RS exit +228.8 s |
| cd-1..3 (C-D), id-1..3 (I-D) | 30.0 GiB | none 3/3 each |
| D-2BIG (2 × 21 M actions) | 30.0 GiB | not run |

## Deciding quotes

- `IDX:21`: "2 GiB 3/3 (+22–80 s), 4 GiB 1/1; 8 GiB and the shipped default 30.0 GiB: GC service loss without OOM (30 raw multis: 18.3 GB of pairs, ≥ 96.9 % of time in GC, ZooKeeper-expiry abort 3/3 at +213–422 s); … 0/3 at 30 GiB"; status column: "verified-OOM · deployment (heap boundary 4 GiB; shipped default: verified-gap · service-loss, no OOM)"
- `CASE:11` (Verdict): "at the default 30 GiB heap `verified-gap · service-loss · deployment` with a ZooKeeper-expiry abort, no OOM (§4)"
- `CASE:426`: "**default (unset) → MaxHeapSize / 32,210,157,568 (30.0 GiB)**"
- `CASE:482` (td-1..3): "**no OOM in the 1,200-s budget; GC service loss (O4) and ZooKeeper-expiry abort (O5)** 3/3 | … GC stopped **≥ 96.9 % of +60…+1,200 s** (1,105–1,107 s) … live after Full GC 30,173–30,226 MiB of 30,527; … the RS logged `***** ABORTING region server … received expired from ZooKeeper` at **+212.7 / +357.9 / +422.4 s** … but its JVM kept thrashing with the handlers in the loops to the window end; 0/30 responses"
- `CASE:485` (tr-d-1): "**no OOM; ZooKeeper-expiry abort, RS exit +228.8 s** (O5 after O4) | … **no `OutOfMemoryError`** in the RS log, `.out` or VM-output log … A1 predicted a heap OOM: not met; with D10 removed the default-heap outcome is the same as T-D"
- `CASE:381`: "| O5 | RS abort by ZooKeeper session expiry after a ≥ 90 s pause | possible in T-D; recorded as its own outcome, **not** an OOM |"
- `CASE:522-525`: "at 8 GiB (k = 6) and at the default 30 GiB (k = 30) the RS / was still thrashing at the 1,200-s budget (O4, no OOM): the heap was full of live pairs and parsed requests, each Full / GC (20–69 s at 30 GiB) recovered only the per-action transients (D7), and the loops advanced a few refusals per GC / cycle. The design predicted an OOM within 10 min at 30 GiB; it did not come within the 20-min stopping budget."
- `CASE:548`: "D-2BIG (optional, last) was not run: the D arm already showed the default-heap outcome (GC thrash, no OOM in 20 min) at 30 × 2.5 M"
- `CASE:577` (V7): "8 GiB (k = 6) and the default 30 GiB (k = 30): GC service loss without OOM within the 20-min budget → heap boundary 4 GiB"
- `3B:29` (label): "shipped 30 GiB default: RS lost alone without OOM, GC thrash + ZooKeeper-expiry abort 3/3"

## Conflicts and resolution

1. **"yes" keyword**: the ≤ 4 GiB OOMs. **"no – survives"**: the controls C-D and I-D at 30 GiB (0/3 each) and the 250 k-action control. Neither concerns the test arm at the default.
2. **Service loss vs boundary.** The draft's flag is only that the row also names a 4 GiB heap boundary. At 30 GiB the RS is unusable (≥ 96.9 % STW, 0/30 responses, ZK session expired, abort logged; in TR-D the process exits) with no `OutOfMemoryError` line — exactly the owner's `no – service loss only` (GC service loss, no OOM error). Keep it; mention "heap boundary 4 GiB" in the evidence text.

## Conditions / caveats (flag)

- **Cut short by a time cap**: the T-D runs stopped at the 1,200-s budget with the live heap at 30,173–30,226 of 30,527 MiB and the loops still advancing (`CASE:482`, `:522-525`); b-8g raised `Java heap space` ≈ 1.5 min after its window (`3B:85-87`: "it suggests an attacker who keeps the load up longer than the 20-min budget may get the OOM at 8 GiB too"). So an OOM at 30 GiB with a longer hold is possible but unmeasured; the ZK-expiry abort usually comes first (+213–422 s) and in TR-D the process exits before any OOM.
- **Larger multis untested**: D-2BIG (2 × 21 M actions, predicted heap OOM, `CASE:333`) was not run (`3B:88-89`: "it is open whether larger multis change the default-heap outcome").
- The default-heap arm used a raw-RPC sender (same request shape as the stock client; `CASE:12`).

## Confidence

**High** (3/3 + 1/1 at exactly the shipped heap, no OOM line, service loss by the owner's criterion); the caveat is the 20-min cap and the unrun larger-multi arm, which could only move it toward an OOM.
