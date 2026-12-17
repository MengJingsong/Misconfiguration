# Hadoop B33 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CDIR` = `REPO/experiments/OOM-exp/hadoop/cases/RMAppImpl.submissionContext--stale-proto-launch-context-kept-per-completed-app`;
`CASE` = `CDIR/RMAppImpl.submissionContext--stale-proto-launch-context-kept-per-completed-app.md`;
`AM` = `CDIR/amendments.md`;
`3B` = `REPO/experiments/OOM-exp/hadoop/stage3b-client-trigger/B33.md`;
`IDX` = `REPO/experiments/OOM-exp/hadoop/cases/_INDEX.md`.

## Draft

- Category: **mixed / conditional** (`REPO/paper/a11-columns/default-heap-draft.md:93`, source `IDX:29`).
- Check reason (`default-heap-draft.md:134`): "index clauses ambiguous or disagree (mixed / conditional)"; other sources: "case: mixed / conditional, no – service loss only, no – survives, yes; 3-b: mixed / conditional, not run at default, yes".

## Proposed

**`mixed / conditional` — 2/3 OOM + 1/3 GC service loss** at the shipped 30.0 GiB heap, same load in all three runs (keep the draft category; fix its evidence text).
Alternative, if the owner counts a defect as `yes` whenever the shipped heap OOMs in a majority of identical runs: **`yes` (2/3)**. I put `mixed` first only because the owner-frozen n/3 rule of the A11/A17 shipped-heap re-runs maps 1–2/3 to `mixed / conditional` (`REPO/experiments/OOM-exp/cassandra/default-heap/C2/DESIGN.FROZEN.md:143`: "**mixed / conditional** = anything else (1–2/3, …"; same in `B13/DESIGN.FROZEN.md:138` "2 OOM + 1 NONE | 2/3, mixed / conditional", `R20/DESIGN.FROZEN.md:117`). The non-OOM run is not a survival and not a different condition: it is the same 137 apps, ended by the 45-min cap while wedged at ≈ 100 % full GC.

- T-done-def-1: `Java heap space` in the IPC Reader ("Bug in read selector!") + caught `GC overhead limit exceeded` in handlers → `ExitUtil` **exit 1**, k_done = 137.
- T-done-def-2: Reader OOM, then uncaught `GC overhead limit exceeded` in the 8031 handler → `YarnUncaughtExceptionHandler` halt, **exit 255**, k_done = 137.
- T-done-def-3: **no `OutOfMemoryError` within the 45-min cap**; ≈ 100 % full GC for 2,240 s (298 full GCs), served no one from ≈ 10 min, ignored SIGTERM, SIGKILLed — GC service loss (design row O8).

## Budget actually run

ResourceManager heap **JVM default 30.0 GiB = 32,210,157,568 B** (no `YARN_RESOURCEMANAGER_HEAPSIZE`), Parallel GC, pc72 (125 GiB). Heap endpoint. Smaller budgets: 2 GiB 3/3 (k_done = 8), 4 / 8 / 16 GiB 1/1 each (18 / 36 / 72). No heap boundary.

## Deciding quotes

- `IDX:29`: "at the JVM-default 30.0 GiB k_done = 137 / 137 / 137 — 2/3 OOM (Reader OOM → exit 1; uncaught 8031-handler OOM → halt 255) and 1/3 service loss (≈ 100 % full GC for 37 min, no OOM line by the 45-min cap, SIGTERM ignored); the restarted RM (recovery off) has lost every application."
- `CASE:243`: "JVM default `MaxHeapSize` = **32,210,157,568 B (30.0 GiB)** on `pc72`"
- `CASE:577` (T-done-def-1..3 row): "**2/3 OOM, both O2, at k_done = 137 / 137; run 3 O8 at k_done = 137** (band 113–170, k̂ 141): run 1 — first OOM `Java heap space` in the IPC **Reader** ("Bug in read selector!", `Server.java:2544`) … **exit status 1** at 1,991 s; run 2 — Reader OOM (`Server.java:2544`) at 660 s, then an uncaught `GC overhead limit exceeded` in `IPC Server handler 45 on default port 8031` … **exit 255** at 1,287 s; run 3 — **no `OutOfMemoryError` within the 45-min cap**: back-to-back full GCs (≈ 100 % of wall time for the 2,240 s from the 137th completion to the cap, 298 full GCs, 2,738 s of full-GC time), no victim call answered after ≈ 10 min, RM ignored SIGTERM and was SIGKILLed (137) after the hold (N11)"
- `CASE:598-602`: "**T-done-def-3 is O8, not O1/O2 (N11).** The third default-heap run completed the same 137 applications but then stayed in / back-to-back full GCs for the rest of the 45-min cap without any thread logging an `OutOfMemoryError` … The verdict's V1 rests on / T-done-2G 3/3; at the default heap the Result line states 2/3 OOM + 1/3 service loss."
- `CASE:410`: "| O8 | at a large budget: ≥ 90 % STW for ≥ 60 s for ≥ 20 min without an OOM by the cap | service loss at that budget (verified-gap there); the largest OOM budget is the boundary |"
- `CASE:413-414`: "time caps from the first / crafted submission: 15 min (2–8 GiB), 25 min (16 GiB), 45 min (JVM default; then O8 or O9)"
- `CASE:640-641`: "V7 2 GiB (ideal) up to the JVM default heap — / no boundary found: every budget tested reached the endpoint (one default-heap run as service loss)."
- `AM:56-59` (N11): "T-done-def-3 completed 137 applications like runs 1–2, then the RM / spent the rest of the 45-min cap in back-to-back full GCs … without logging an `OutOfMemoryError` (the JVM's GC-overhead check never fired; no thread's / allocation failed outright)."
- `3B:44`: "**No heap condition.** The endpoint was reached at every budget, including the JVM default."

## Conflicts and resolution

1. **Keyword set (yes / service loss / survives / mixed).** All describe the same three runs: two OOMs and one GC service loss; "survives" is from the controls (CA-done, CS-done, I2) and does not concern the test arm at the default. No run at 30.0 GiB survived in the A11 sense.
2. **mixed vs yes.** See "Proposed". The A11 category definitions say `no – service loss only` is not an OOM (owner), so run 3 cannot be counted as an OOM; whether 2/3 is `yes` or `mixed` is a labelling choice. The case itself reports "2/3 OOM + 1/3 service loss" and claims no boundary.
3. **Run 3 cut short by the time cap.** The 45-min cap ended run 3 while it was wedged (100 % full GC, RM unresponsive); an OOM later is possible but not observed, so it must stay "service loss, no OOM by the cap".
4. **Load scaling.** k_done scaled with the heap (8 → 137, matching ⌊(0.80·H − B₀)/r_done⌋ ≈ 141, `CASE:555`); the count cap (1,000 completed apps) would hold only above ≈ 220 GiB of heap (`3B:63`), so no own bound applies at 30.0 GiB, and the default arm used kmax 340 (`CASE:454`), so it was not cut short by an operation cap before k = 137.

## Conditions (flag)

- The default-heap arm ran with another user's ("`alice`") occupier application; the attacker-only arm A-FIN ran at 2 GiB only (`3B:66-69`: "The default-heap arm T-done-def ran with `alice`'s occupier, and / the attacker-only A-FIN ran at 2 GiB only. The occupier has no role in the residue …"). Matters for "alone" at the default heap, not for the A11 category.
- Default `simple` auth, ACLs off, recovery off / `NullRMStateStore` (all shipped defaults).

## Confidence

**High** on the readings (2/3 OOM, 1/3 GC service loss, all at exactly 30.0 GiB); **medium** on `mixed / conditional` vs `yes (2/3)` — owner's labelling call.
