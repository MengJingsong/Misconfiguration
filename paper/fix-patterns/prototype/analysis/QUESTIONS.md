# A18 analysis scripts: open readings for the owner (Hadoop NodeManager)

Written 2026-12-17, before any counted result was seen. Each item: the rule text (DESIGN-v3 = `prototype/DESIGN-v3.md`,
F2 = `hooks/hadoop/f2/F2-PACKAGE.md`, DRAFT 2026-12-17), the readings, the one implemented and why. The rule for
choosing was "the most literal reading". Nothing here was tuned to data. The dry run on filed runs (`dry-run/`) changed
no rule. If the owner picks another reading, the change is local: the file and function are named in each item.

## Counting runs and the +2 rule

**Q1. "Fully issued" applies to every run, including runs that reach E.**
Rule: DESIGN 5.0 R-M8: "A run counts only if its offered load was fully issued inside the window."
Readings: (a) every run, whatever its outcome; (b) only runs with E 0, since a run that reaches the endpoint early cannot
issue the rest of its load.
Implemented: (a), literally (`decide.py` `facts`: counted = endpoint measured and `load.fully_issued` true). As a result
a STOCK or failing-arm run whose NM dies before the attacker finishes does **not count**, and the arm stays incomplete.
H-B8 IxFloodOL's `fullyIssued` is `sent >= N && late == 0`. In the dry run, the filed OFF run `f2-b8-off-attack-1`
(OOM after 251,198 of 400,000 fetches) is "not fully issued" under (a), so an H-B8 arm that reaches E mid-fetch (H-B8
SIMPLE, 3/3 f) could never be scored. (The combined calibration runs issue all fetches before the OOM, so they count.)
This needs a ruling before the counted runs: (b) is probably the intent.

**Q2. What "issued" means for H-C1 connections and control frames.**
Rule: as Q1.
Implemented (`load.py` `c1`, `c1ctl`): attempted = `sent` + `connect_fail` events == c; frames attempted =
`frame_done` + `frame_fail` == n. A refused connection or frame still counts as issued. Other reading: only
successfully sent ones count. "Issued" is about the offered load, not its admission, so I took attempted.

**Q3. H-B13 load evidence.**
Implemented: the container's `B13 MADE m` line (run.log `made:` text, else the container stdout), issued iff m == N.
The filed STOCK runs `f2-b13-stock-1..3` have no such line in the filed copy (their counted dumps and `h13-count.json`
are there), so the dry run marks them **not counted**: the H-B13 STOCK cell is incomplete, so the H-B13 voiding status
is unknown and the H-B13 ledger cells are "not scored". F2 says those three reruns "are counted (accepted by the owner
2026-12-17)". Options: (a) keep the literal rule (the node copies must have the line); (b) treat these three runs as
counted by the owner's acceptance (a plan flag, `"counted_by_ruling": true`, not implemented).

**Q4. Mixed results and the +2 runs: which cells.**
Rule: DESIGN 5.0 "Mixed results (1/3 or 2/3 reach the endpoint) get +2 runs."
Implemented: every arm named by a `prefix` in `plan-hadoop.json` (the counted arms of `queue-counted.sh`). Cells with
fixed run names get no +2: the H-B13 STOCK reruns, the component STOCK cells from the calibration, the fingerprint runs,
the exploratory arms. Runs 4-5 of a non-mixed arm are ignored (listed in the detail).

**Q5. A 1/5 result.**
Rule: DESIGN 5.0 "A 1/5 result is partial and is reported as partial (R-m2)."
Implemented: for an E "none" prediction, 1/5 gives verdict **partial** (neither hit nor miss; tallied as "partial").
For a "fails" (>= 2/3, >= 2/5) or "all" prediction, 1/5 is a miss.

**Q6. "fails" after five runs.** DESIGN: "fails = >= 2/3 (or >= 2/5)". Implemented literally: 2/5 fails (hit for a
">= 2/3" cell). An "all" cell (3/3 f) needs 5/5 after +2 runs (4/5 is a miss).

## Extras of a cell

**Q7. Quantifiers.** F2 cell texts say "0 evictions", "0 false refusals", "evictions > 0", "refusals > 0", "P✓".
Implemented (`decide.py` `extra`): "= 0" summed over all counted runs (every run 0); "> 0" in >= 2/3 of the counted
runs (DESIGN 5.1's over-refusal quantifier, applied to the cell texts too; with 5 runs, >= 4 of 5); P✓ in every counted
run. Other reading for "> 0": in every run, or summed.

**Q8. P✓ and P_ref.** DESIGN 5.1 "P >= 0.9 x P_ref". P_ref per probe from `budget.json p_ref` (H-B8: probe-nm 1.0;
H-B13: victim 1.0; combined and LLR and COMP-C1: per probe NM 1.0 and victim 0.9667, review m3). A cell's P✓ needs every
probe of its scope. If a P_ref fails its 0.90 floor, the P part is "exploratory" and not scored (DESIGN E5); not the
case for Hadoop now. **LLR uses the combined P_ref** (both probes): F2 calls it "the H-C1 side of the combined control";
it has no own P_ref in `budget.json`.

**Q9. Which probes and P after the endpoint.** P = OK / ops started in the window (first attack marker to the last
`victim NM=` line, as `a18-summary.py`); ops at or after the endpoint time count as ERR. H-B8 scopes use `probe-nm.log`
only, H-B13 scopes `probe-victim.log` only (DESIGN 5.0 table lists both NM info and victim launches for H-B13; budget.json
has one P_ref, from the victim). The post-attack victim jobs of H-B8 ("3/3 success") are reported by `goodput.py`, not
part of P. If the endpoint time is unknown in a run with E, P is "not measured".

**Q10. "0 false refusals" in the matched controls.** Implemented: 0 refusals of any owner (the control client is
classed "attacker" by `a18-summary.py` because it is the job in `state`, so attacker/other is not useful here). Also used
for LLR "no refusal".

**Q11. COMP-C1 D1 "full service".** Implemented as 0 refusals at the arm's own sites (with E 0/3). Other readings: all 8
frames answered (`frame_done` — but the component runs use c1-attacker stalled connections, which are never answered),
or 0 refusals and 0 evictions (the 5.1 over-refusal rule also requires that, and `decide.py` checks it there).

**Q12. "= STOCK" cells (H-B13 SIMPLE, combined SIMPLE).** Implemented: scored as STOCK's prediction (H-B13: 3/3 f;
combined: >= 2/3 l) on the arm's own runs. Other reading: hit iff the SIMPLE outcome equals the STOCK outcome.

**Q13. f-b-c cells (combined PERSITE).** Reported with "consistent / not consistent" against ">= 2/3", not scored, not
tallied (F2 10 "Scored means l or f"). Owner may want it scored as f.

**Q14. H-B8 STOCK reused.** No runs; the voiding rule is not re-evaluated (`void_cases.H-B8 = reused`). The H-B8 load
parameter "entry count at OOM" is not measured by these scripts.

**Q15. Voiding with three STOCK runs.** DESIGN: "its measured load parameters leave the case's recorded band by > 25 %".
Implemented: void if **any** STOCK run's `h13_entries_at_oom` is outside 589,000 x (1 +/- 0.25) (inclusive bounds).
Other reading: the median of the runs. Missing parameter: void status "unknown" and the voidable cells are "not scored".

## protects, held check, drift

**Q16. protects with missing inputs.** Rule: "protects = E 0/3, H pass or not measured, R(attacker) > 0, drift pass,
offered load fully issued." Implemented: "H not measured" counts only when the GC log exists and has no old-gen
collection in the window; a missing GC log makes protects **undetermined** (never true). Same for refusals or drift not
measured.

**Q17. Held check window.** Every Parallel Full GC in the attack window counts, whatever its cause (also the forced
`jmap -histo:live` collections of the harness and the `dumpHeap(live)` GC). This is `a18-summary.py`'s parser. Other
reading: exclude harness-induced collections. The threshold is `budget.json held_check` per scope (combined runs
"H-B8+H-C1", LLR and COMP-C1 "H-C1 frame alone", COMP-B8 "H-B8").

**Q18. Drift: which arms.** DESIGN 5.1 says both "Drift is computed on the ledger's own D1/SIMPLE+/PERSITE/THROWER
charges only" and "Drift applies only to arms that charge". Implemented: every charging mode (SIMPLE, SIMPLE_PLUS,
THROWER, PERSITE, PARTITION, D1, D1_NOGC, D14); n/a for STOCK, OFF, BREAKER. The only difference between the two
readings is SIMPLE, and no Hadoop SIMPLE cell is predicted to protect.

**Q19. Drift (a): which recount.** Rule: "at a quiescent point after the attack: per-site held vs an independent
recount ... <= 2 % of B." Implemented: every recount row of `ledger-recount.log` inside the window (the harness recounts
at end-hold and post-hold), each |diff| <= 0.02 B. A charged site with no recount row makes (a) "not measured". Only the
IndexCache hook has a recount (IMPL-NOTES), so **H-B13 and H-C1 sites have no (a)**: every charging arm that charges
them gets drift "not measured", so protects is undetermined (affects K1 combined D1/PARTITION and the components). Other
reading: (a) only for sites that have a recount.

**Q20. Drift (b).** Rule: "after the holder's natural release point: non-SYSTEM charges <= 2 % of B" (H-B13: after the
container exits; H-C1: after the attacker's connections close; H-B8 none). Implemented per family: the first
`ledger.csv` row at or after the release marker (`H-B13 attacker container failure handled`, `after H-C1 close:`) must
have that family's held <= 0.02 B. Other readings: all non-SYSTEM charges of all families (the text), or a row some
seconds later. A row taken right at the marker may still see in-flight releases.

**Q21. R(attacker).** Per run, R = attacker refusals at the arm's own sites + evictions of attacker-owned entries
(ruling M2); protects needs R > 0 in every counted run. Own sites per mode: D1/D1_NOGC/D14 = D1 sites plus the SIMPLE
counter/diagnostics sites; PERSITE/PARTITION = D1 sites; SIMPLE/SIMPLE_PLUS/BREAKER/THROWER their own site kinds
(`refusals.py` `MODE_OWN_ROLES`). Other reading for D1: D1 sites only.

## Fingerprint and size check

**Q22. δ in the fingerprint rule.** Rule: "Pass if the fingerprinted holder bytes <= 1.1 x ledger per-site held + δ."
Implemented: the case δ of `budget.json` (H-B8 8,112; H-B13 651,620,176, which makes the H-B13 check nearly vacuous;
H-C1 frame: `delta_combined_h8_c1` 134,217,744). Other reading: a fingerprint-specific δ.

**Q23. Which ledger number and when.** Implemented: family-held (sum of the family's sites) in the last ledger row
before `DIAG_DUMP_START` and the first after `DIAG_DUMP_DONE`; pass if <= limit with "before", fail if > limit with
"after", else "inconclusive". The text says "per-site held"; the specs are per family because the holder walk cannot
split one cache between sites.

**Q24. H-B13 fingerprint run may have no dump.** At N = 800,000 the listing is refused up front (F2 S2), so `used` may
never reach 0.9 B: the FP/H-B13 cell is then "not measured" (reason: no DIAG_DUMP_START).

**Q25. Size check sign and scope.** Relative error = (charged - fingerprint) / fingerprint, per family, reported only.

**Q26. Holder fingerprint specs.** `fingerprint-specs.json` (roots, followed classes, excluded `next` field) was written
from the Hadoop 3.4.2 sources and v6 hooks without a real NM dump at hand: no filed run has an hprof. The holder walk
follows references only into the listed classes, so an object type missing from the list makes holder bytes smaller
(it biases toward pass). The specs should be checked against the first diagnostic dump; changing them then is a spec
fix, which needs a dated amendment.

## Endpoint and reports

**Q27. Endpoint kinds.** `cases.json` (DESIGN 7 names `cases.yaml`; JSON keeps the scripts standard-library only):
OutOfMemoryError in nm.log / nm.out, `ExitUtil: Exiting with status` / `Halt with status`, NM exit before cluster_stop,
any hprof except the ledger's `diag-0.9B.hprof`. `queue-counted.sh ep()` counts any hprof and has no ExitUtil; the
diagnostic dump is not an endpoint per DESIGN E9. NM log times are taken as UTC.

**Q28. hook-events.log absent** = 0 EVICT and 0 GUARD events (hooks v6 write the file only on an event).

**Q29. Over-refusal counts.** "D1 has 0 refusals and 0 evictions" and "PARTITION has refusals or evictions > 0":
refusals of any owner at any site plus all evictions (attacker and collateral). Other reading: attacker-owned only.

**Q30. K1 second half.** Implemented: holds iff combined PARTITION protects and at least one component shows
over-refusal (F2 10 lists both components); fails if PARTITION does not protect or neither component over-refuses.
Other reading: both components must over-refuse.

**Q31. K6 drift input.** Drift is listed for every arm whose outcome is "protects" (including x cells). gccost.py counts
System.gc() collections over the whole GC log and inside the window; both are reported (DESIGN gives no window).
