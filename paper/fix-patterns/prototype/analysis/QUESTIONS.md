# A18 analysis scripts: open readings for the owner (Hadoop NodeManager)

Written 2026-12-17, before any counted result was seen. Each item: the rule text (DESIGN-v3 = `prototype/DESIGN-v3.md`,
F2 = `hooks/hadoop/f2/F2-PACKAGE.md`, DRAFT 2026-12-17), the readings, the one implemented and why. The rule for
choosing was "the most literal reading". Nothing here was tuned to data. The dry run on filed runs (`dry-run/`) changed
no rule. If the owner picks another reading, the change is local: the file and function are named in each item.
The owner's rulings of 2026-12-17 are recorded under each item ("Ruling 2026-12-17"). Q32 is new: it came out of
implementing the Q19/Q20 rulings.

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
Ruling 2026-12-17 (owner): (b)-style. A run that reaches the endpoint counts if, up to the endpoint time, the
attacker issued its load on plan (no harness or attacker error, no lateness before E by the attacker's own late counter,
the load still in progress or complete at E). A run with E 0 must still be fully issued. Implemented in `load.py`
(`counts`, `counts_why`, per component `on_plan_to_endpoint`; needs endpoint.json) and used by `decide.py`. Readings
taken inside the ruling: harness error = a run.log `ABORT` line; attacker error = H-B8 `connErr` > 0 at the last
per-second `S` line at or before t_E (5xx answers are the NM's, not attacker errors), H-C1 `connect_fail` /
`frame_fail` before t_E; with only the TOTAL line (no attacker-b8.log), H-B8 counts if TOTAL has late = 0 and
connErr = 0, else "not measured"; H-B13 is on plan iff `B13 MADE` m == N.

**Q2. What "issued" means for H-C1 connections and control frames.**
Rule: as Q1.
Implemented (`load.py` `c1`, `c1ctl`): attempted = `sent` + `connect_fail` events == c; frames attempted =
`frame_done` + `frame_fail` == n. A refused connection or frame still counts as issued. Other reading: only
successfully sent ones count. "Issued" is about the offered load, not its admission, so I took attempted.
Ruling 2026-12-17: owner: literal reading kept.

**Q3. H-B13 load evidence.**
Implemented: the container's `B13 MADE m` line (run.log `made:` text, else the container stdout), issued iff m == N.
The filed STOCK runs `f2-b13-stock-1..3` have no such line in the filed copy (their counted dumps and `h13-count.json`
are there), so the dry run marks them **not counted**: the H-B13 STOCK cell is incomplete, so the H-B13 voiding status
is unknown and the H-B13 ledger cells are "not scored". F2 says those three reruns "are counted (accepted by the owner
2026-12-17)". Options: (a) keep the literal rule (the node copies must have the line); (b) treat these three runs as
counted by the owner's acceptance (a plan flag, `"counted_by_ruling": true`, not implemented).
Ruling 2026-12-17 (owner): keep the MADE line as primary. `plan-hadoop.json counted_by_ruling` lists
f2-b13-stock-1..3 only, with the ruling note. `decide.py` uses it only when the run's load.json shows the MADE line
absent (`made_line_absent`) and nothing else wrong (endpoint measured, other components on plan). The run is then counted,
and verdicts.md prints "counted by owner ruling 2026-12-17 (MADE line absent)" next to the run and in the cell detail.
In the dry run on the filed copies this applies to all three runs. The session looks for the line in the node copies first.

**Q4. Mixed results and the +2 runs: which cells.**
Rule: DESIGN 5.0 "Mixed results (1/3 or 2/3 reach the endpoint) get +2 runs."
Implemented: every arm named by a `prefix` in `plan-hadoop.json` (the counted arms of `queue-counted.sh`). Cells with
fixed run names get no +2: the H-B13 STOCK reruns, the component STOCK cells from the calibration, the fingerprint runs,
the exploratory arms. Runs 4-5 of a non-mixed arm are ignored (listed in the detail).
Ruling 2026-12-17: owner: literal reading kept.

**Q5. A 1/5 result.**
Rule: DESIGN 5.0 "A 1/5 result is partial and is reported as partial (R-m2)."
Implemented: for an E "none" prediction, 1/5 gives verdict **partial** (neither hit nor miss; tallied as "partial").
For a "fails" (>= 2/3, >= 2/5) or "all" prediction, 1/5 is a miss.
Ruling 2026-12-17: owner: literal reading kept.

**Q6. "fails" after five runs.** DESIGN: "fails = >= 2/3 (or >= 2/5)". Implemented literally: 2/5 fails (hit for a
">= 2/3" cell). An "all" cell (3/3 f) needs 5/5 after +2 runs (4/5 is a miss).
Ruling 2026-12-17: owner: literal reading kept.

## Extras of a cell

**Q7. Quantifiers.** F2 cell texts say "0 evictions", "0 false refusals", "evictions > 0", "refusals > 0", "P✓".
Implemented (`decide.py` `extra`): "= 0" summed over all counted runs (every run 0); "> 0" in >= 2/3 of the counted
runs (DESIGN 5.1's over-refusal quantifier, applied to the cell texts too; with 5 runs, >= 4 of 5); P✓ in every counted
run. Other reading for "> 0": in every run, or summed.
Ruling 2026-12-17: owner: literal reading kept.

**Q8. P✓ and P_ref.** DESIGN 5.1 "P >= 0.9 x P_ref". P_ref per probe from `budget.json p_ref` (H-B8: probe-nm 1.0;
H-B13: victim 1.0; combined and LLR and COMP-C1: per probe NM 1.0 and victim 0.9667, review m3). A cell's P✓ needs every
probe of its scope. If a P_ref fails its 0.90 floor, the P part is "exploratory" and not scored (DESIGN E5); not the
case for Hadoop now. **LLR uses the combined P_ref** (both probes): F2 calls it "the H-C1 side of the combined control";
it has no own P_ref in `budget.json`.
Ruling 2026-12-17: owner: literal reading kept.

**Q9. Which probes and P after the endpoint.** P = OK / ops started in the window (first attack marker to the last
`victim NM=` line, as `a18-summary.py`); ops at or after the endpoint time count as ERR. H-B8 scopes use `probe-nm.log`
only, H-B13 scopes `probe-victim.log` only (DESIGN 5.0 table lists both NM info and victim launches for H-B13; budget.json
has one P_ref, from the victim). The post-attack victim jobs of H-B8 ("3/3 success") are reported by `goodput.py`, not
part of P. If the endpoint time is unknown in a run with E, P is "not measured".
Ruling 2026-12-17: owner: literal reading kept.

**Q10. "0 false refusals" in the matched controls.** Implemented: 0 refusals of any owner (the control client is
classed "attacker" by `a18-summary.py` because it is the job in `state`, so attacker/other is not useful here). Also used
for LLR "no refusal".
Ruling 2026-12-17: owner: literal reading kept.

**Q11. COMP-C1 D1 "full service".** Implemented as 0 refusals at the arm's own sites (with E 0/3). Other readings: all 8
frames answered (`frame_done` — but the component runs use c1-attacker stalled connections, which are never answered),
or 0 refusals and 0 evictions (the 5.1 over-refusal rule also requires that, and `decide.py` checks it there).
Ruling 2026-12-17: owner: literal reading kept.

**Q12. "= STOCK" cells (H-B13 SIMPLE, combined SIMPLE).** Implemented: scored as STOCK's prediction (H-B13: 3/3 f;
combined: >= 2/3 l) on the arm's own runs. Other reading: hit iff the SIMPLE outcome equals the STOCK outcome.
Ruling 2026-12-17: owner: literal reading kept.

**Q13. f-b-c cells (combined PERSITE).** Reported with "consistent / not consistent" against ">= 2/3", not scored, not
tallied (F2 10 "Scored means l or f"). Owner may want it scored as f.
Ruling 2026-12-17: owner: literal reading kept.

**Q14. H-B8 STOCK reused.** No runs; the voiding rule is not re-evaluated (`void_cases.H-B8 = reused`). The H-B8 load
parameter "entry count at OOM" is not measured by these scripts.
Ruling 2026-12-17: owner: literal reading kept.

**Q15. Voiding with three STOCK runs.** DESIGN: "its measured load parameters leave the case's recorded band by > 25 %".
Implemented: void if **any** STOCK run's `h13_entries_at_oom` is outside 589,000 x (1 +/- 0.25) (inclusive bounds).
Other reading: the median of the runs. Missing parameter: void status "unknown" and the voidable cells are "not scored".
Ruling 2026-12-17: owner: literal reading kept.

## protects, held check, drift

**Q16. protects with missing inputs.** Rule: "protects = E 0/3, H pass or not measured, R(attacker) > 0, drift pass,
offered load fully issued." Implemented: "H not measured" counts only when the GC log exists and has no old-gen
collection in the window; a missing GC log makes protects **undetermined** (never true). Same for refusals or drift not
measured.
Ruling 2026-12-17: owner: literal reading kept.

**Q17. Held check window.** Every Parallel Full GC in the attack window counts, whatever its cause (also the forced
`jmap -histo:live` collections of the harness and the `dumpHeap(live)` GC). This is `a18-summary.py`'s parser. Other
reading: exclude harness-induced collections. The threshold is `budget.json held_check` per scope (combined runs
"H-B8+H-C1", LLR and COMP-C1 "H-C1 frame alone", COMP-B8 "H-B8").
Ruling 2026-12-17: owner: literal reading kept.

**Q18. Drift: which arms.** DESIGN 5.1 says both "Drift is computed on the ledger's own D1/SIMPLE+/PERSITE/THROWER
charges only" and "Drift applies only to arms that charge". Implemented: every charging mode (SIMPLE, SIMPLE_PLUS,
THROWER, PERSITE, PARTITION, D1, D1_NOGC, D14); n/a for STOCK, OFF, BREAKER. The only difference between the two
readings is SIMPLE, and no Hadoop SIMPLE cell is predicted to protect.
Ruling 2026-12-17: owner: literal reading kept.

**Q19. Drift (a): which recount.** Rule: "at a quiescent point after the attack: per-site held vs an independent
recount ... <= 2 % of B." Implemented: every recount row of `ledger-recount.log` inside the window (the harness recounts
at end-hold and post-hold), each |diff| <= 0.02 B. A charged site with no recount row makes (a) "not measured". Only the
IndexCache hook has a recount (IMPL-NOTES), so **H-B13 and H-C1 sites have no (a)**: every charging arm that charges
them gets drift "not measured", so protects is undetermined (affects K1 combined D1/PARTITION and the components). Other
reading: (a) only for sites that have a recount.
Ruling 2026-12-17 (owner): for a charged site with no recount hook (H-B13, H-C1 sites) the recount at the
quiescent point is 0 by rule (its holders are released by then by construction), so (a) = that site's ledger held at
the quiescent point <= 0.02 B, reported as "(a) recount=0 by rule (no recount hook)". IndexCache keeps the real
recount (all recount rows in the window, as before). Quiescent points = the run.log `recount:` lines (lib.sh
`recount()`). For a no-hook site, (a) is read at the same point as (b) for its family: the first quiescent point at or
after the family's release marker. The reason: in `run-combined.sh` the end-hold `recount` (line 58) comes **before** the H-C1
close (line 59), so at the end-hold point the frames are still held and the "released by construction" premise does
not hold; the post-hold recount (line 65) is the first point after the release. See Q32 for H-B13.

**Q20. Drift (b).** Rule: "after the holder's natural release point: non-SYSTEM charges <= 2 % of B" (H-B13: after the
container exits; H-C1: after the attacker's connections close; H-B8 none). Implemented per family: the first
`ledger.csv` row at or after the release marker (`H-B13 attacker container failure handled`, `after H-C1 close:`) must
have that family's held <= 0.02 B. Other readings: all non-SYSTEM charges of all families (the text), or a row some
seconds later. A row taken right at the marker may still see in-flight releases.
Ruling 2026-12-17 (owner): (b) is evaluated at the post-attack quiescent point (the ledger row at or after the
end-hold recount), provided it is after the family's release marker; marker missing: "not measured". Implemented: the
first quiescent point at or after the **last** release marker of the family in the window, with the first ledger row at or
after it. When the end-hold point precedes the marker (combined runs with H-C1, see Q19), the next point (post-hold) is
used. If there is no point after the marker, the result is "not measured" (to confirm: the ruling did not name this case).

**Q21. R(attacker).** Per run, R = attacker refusals at the arm's own sites + evictions of attacker-owned entries
(ruling M2); protects needs R > 0 in every counted run. Own sites per mode: D1/D1_NOGC/D14 = D1 sites plus the SIMPLE
counter/diagnostics sites; PERSITE/PARTITION = D1 sites; SIMPLE/SIMPLE_PLUS/BREAKER/THROWER their own site kinds
(`refusals.py` `MODE_OWN_ROLES`). Other reading for D1: D1 sites only.
Ruling 2026-12-17: owner: literal reading kept.

## Fingerprint and size check

**Q22. δ in the fingerprint rule.** Rule: "Pass if the fingerprinted holder bytes <= 1.1 x ledger per-site held + δ."
Implemented: the case δ of `budget.json` (H-B8 8,112; H-B13 651,620,176, which makes the H-B13 check nearly vacuous;
H-C1 frame: `delta_combined_h8_c1` 134,217,744). Other reading: a fingerprint-specific δ.
Ruling 2026-12-17: owner: literal reading kept.

**Q23. Which ledger number and when.** Implemented: family-held (sum of the family's sites) in the last ledger row
before `DIAG_DUMP_START` and the first after `DIAG_DUMP_DONE`; pass if <= limit with "before", fail if > limit with
"after", else "inconclusive". The text says "per-site held"; the specs are per family because the holder walk cannot
split one cache between sites.
Ruling 2026-12-17: owner: literal reading kept.

**Q24. H-B13 fingerprint run may have no dump.** At N = 800,000 the listing is refused up front (F2 S2), so `used` may
never reach 0.9 B: the FP/H-B13 cell is then "not measured" (reason: no DIAG_DUMP_START).
Ruling 2026-12-17: owner: literal reading kept.

**Q25. Size check sign and scope.** Relative error = (charged - fingerprint) / fingerprint, per family, reported only.
Ruling 2026-12-17: owner: literal reading kept.

**Q26. Holder fingerprint specs.** `fingerprint-specs.json` (roots, followed classes, excluded `next` field) was written
from the Hadoop 3.4.2 sources and v6 hooks without a real NM dump at hand: no filed run has an hprof. The holder walk
follows references only into the listed classes, so an object type missing from the list makes holder bytes smaller
(it biases toward pass). The specs should be checked against the first diagnostic dump; changing them then is a spec
fix, which needs a dated amendment.
Ruling 2026-12-17 (owner): keep the specs. Before freezing, the specs and the held and fingerprint parsers are
checked on one uncounted smoke that has an nm-gc.log and a diagnostic dump (`smoke-check.sh`; README "Parser check
before the freeze"). A spec or parser fix found there is made before the freeze, dated, and disclosed.

Smoke-check fixes (2026-12-17, made before the freeze, after the uncounted smoke `sc-b8-d1-diag-1` on pc91: H-B8 D1,
DIAG_HPROF=1, KEYS=135000, HOLD 60 s, POSTHOLD 30 s; run data read only at `~/a18/smoke-check/`). No rule changed.
1. `smoke-check.sh`: the host check refused to run, because CloudLab names the host `node0`, not `pc91`. It now checks
   the node layout (`$A/hadoop-a18`, `$H/run-b8.sh`) and prints the intended node as a reminder. `A18_BASE` is honoured.
2. `refusals.py`: on the node it could not find `a18-summary.py`, because it looked at `../hooks/hadoop/harness/` next to
   the analysis directory. The lookup order is now: `--summary PATH`, then `$A18_BASE/harness/a18-summary.py`
   (node layout), then the repo / work-copy layout. The first path that exists must have the frozen sha256 38cb32e4...
   (F2-PACKAGE 2); a mismatch is refused ("not measured"), not replaced by another copy. `pipeline.py --summary`
   passes it through. Rerun locally on the smoke: measured, 0 refusals, 0 evictions, consistent with a18-summary
   (KEYS 135k stays under B).
3. `fingerprint.py` / `hprof.py`: the smoke gave holder 1,060,860,912 B against ledger 1,046,345,712 B (size check
   -1.4 %, rule pass), with `unfollowed_refs` = 511,012 (about 4 per entry). Added: a breakdown of unfollowed references by
   referring field and target class, with the shallow bytes of the distinct targets (`unfollowed_by_field`,
   `unfollowed_unexpected_targets`), and `expected_unfollowed_classes` in `fingerprint-specs.json` (reporting only).
   Result on this dump: all 511,012 references come from `IndexCache$A18IndexInformation`:
   - `.entry`, `.spill` and `.lbq` each point to one `a18.ledger.Charge` per entry (3 x 127,752-127,754 objects, 48 B
     each, 18,396,384 B shallow in all);
   - `.owner` points to one shared `a18.ledger.Owner` (48 B).
   These are the ledger's own bookkeeping objects (charge records), not holder data, and they do not exist in STOCK.
   So **no holder class is missing and no spec fix to the holder walk is needed**. Holder bytes are unchanged before
   and after the fix (1,060,860,912; pass; size check -0.0137). If the owner prefers to count the Charge objects as
   held, the holder grows by 18.4 MB (1.7 %) to about 1,079.26 MB, still under the limit of 1,150,988,395 B.
   Ruling 2026-12-17 (owner): the ledger's bookkeeping objects (a18.ledger.Charge, a18.ledger.Owner) are **not**
   counted in holder bytes. fingerprint.json (`fingerprint.ledger_overhead`) and the checklist report them separately
   as "ledger's own memory overhead": shallow bytes of the distinct objects and % of holder. On the smoke this is
   18,396,432 B = 1.734 % of holder. The figure also goes to the overhead section later.
4. `load.py`: the run is "not fully issued" (late = 7,218, lateMaxMs 3,521). The dumpHeap(live) stop-the-world pause
   made the open-loop attacker fall behind (IxFloodOL counts a request more than 1 s late). This is expected for a
   fingerprint run, which is not counted for E; the filed H-B8 runs without a dump have late = 0. No rule change; the
   checklist now says so.
5. `smoke-check-report.py`: an absent `probe-victim.log` in an H-B8 run is reported as "absent, expected when
   VICTIMJOBS=0" instead of CHECK.
Parsers confirmed on real formats by this smoke: `logs/nm.log` and `nm.out` (endpoint); `probe-nm.log`;
`attacker-b8.log` per-second lines; `nm-gc.log` Parallel Full GC (4 in the window, causes Ergonomics, Heap Inspection
Initiated GC, Heap Dump Initiated GC; agrees with summary.json); `ledger.csv`, `ledger.log` and `ledger-recount.log`
(drift (a) diff 0 at both points); `a18-summary.py` refusals; the HPROF walk of a 1.19 GB dump in 25 s. Not covered:
the H-C1.frame spec (the optional `run-c1` smoke was not run), the H-B13 spec, and the System.gc() records (none occurred).

## Endpoint and reports

**Q27. Endpoint kinds.** `cases.json` (DESIGN 7 names `cases.yaml`; JSON keeps the scripts standard-library only):
OutOfMemoryError in nm.log / nm.out, `ExitUtil: Exiting with status` / `Halt with status`, NM exit before cluster_stop,
any hprof except the ledger's `diag-0.9B.hprof`. `queue-counted.sh ep()` counts any hprof and has no ExitUtil; the
diagnostic dump is not an endpoint per DESIGN E9. NM log times are taken as UTC.
Ruling 2026-12-17: owner: literal reading kept.

**Q28. hook-events.log absent** = 0 EVICT and 0 GUARD events (hooks v6 write the file only on an event).
Ruling 2026-12-17: owner: literal reading kept.

**Q29. Over-refusal counts.** "D1 has 0 refusals and 0 evictions" and "PARTITION has refusals or evictions > 0":
refusals of any owner at any site plus all evictions (attacker and collateral). Other reading: attacker-owned only.
Ruling 2026-12-17: owner: literal reading kept.

**Q30. K1 second half.** Implemented: holds iff combined PARTITION protects and at least one component shows
over-refusal (F2 10 lists both components); fails if PARTITION does not protect or neither component over-refuses.
Other reading: both components must over-refuse.
Ruling 2026-12-17: owner: literal reading kept.

**Q31. K6 drift input.** Drift is listed for every arm whose outcome is "protects" (including x cells). gccost.py counts
System.gc() collections over the whole GC log and inside the window; both are reported (DESIGN gives no window).
Ruling 2026-12-17: owner: literal reading kept.

## New after the 2026-12-17 rulings

**Q32. H-B13 runs have no quiescent point.** The Q19/Q20 rulings place drift (a) for no-hook sites and drift (b) at the
post-attack quiescent point, the harness's `recount()`. `run-b8.sh`, `run-combined.sh` and `smoke.sh` call it.
`run-b13.sh` does not (it has `histo base`, the "after handling: ledger:" row and `histo end`). So every H-B13
single-case run whose mode charges an H-B13 site gets drift (a) and (b) "not measured" and protects "undetermined":
H-B13 D1, THROWER and PERSITE (all x cells; SIMPLE charges no H-B13 site, so it is not affected). No scored cell needs
protects on H-B13 (K3's H-B13 comparison is unscored, F2 10), so nothing scored depends on it now.
Readings: (a) keep "not measured" (implemented); (b) take the "after handling: ledger:" row (or the `histo end`
point, 10 s later) of `run-b13.sh` as the H-B13 quiescent point; (c) add `recount` to `run-b13.sh` before `histo end`
(a hooks/harness change, outside these scripts, before the signing).
Ruling 2026-12-17 (owner): (c). The harness gets a `recount` before `histo end` in `run-b13.sh` (another agent edits
the harness). `drift.py` takes that run.log `recount:` line as the H-B13 quiescent point (it comes after the "attacker
container failure handled" marker), with recount = 0 by rule for H-B13 sites (Q19). No code change was needed: the
quiescent points are already the `recount:` lines. Test `test_q32_run_b13_order`.

**Q33. Charged H-B8 sites outside IndexCache.** Some modes charge H-B8-family sites with no recount hook (the filed
smoke3-thrower-1 and smoke-thrower-1 charge `H-B8.thrower@ProcfsBasedProcessTree:486`, IMPL-NOTES site 12: a per-call batch of owner
`OTHER:ContainersMonitor`, released by phantom). The Q19 ruling names H-B13 and
H-C1 sites; H-B8 has no natural release point, so the premise "released by then" has no point to be read at.
Implemented: (a) for such a site is "not measured" (reason "family without a natural release point"), so a THROWER arm on
H-B8 (an x cell) has drift "not measured" and protects "undetermined". Readings: (a) keep; (b) read held at the end-hold
quiescent point against 0.02 B with recount = 0; (c) exclude these sites from (a). Owner to decide.
Ruling 2026-12-17 (owner): (c). `H-B8.thrower@ProcfsBasedProcessTree:486` (owner OTHER:ContainersMonitor) is excluded
from drift (a) and reported as "excluded by ruling Q33: not attacker holder state; per-call batch released by
phantom". The site is listed with this note in `plan-hadoop.json drift_a_excluded_sites`, which `pipeline.py` passes to
`drift.py` (`--plan` on the drift CLI). It is not generalised beyond this one site. Test `test_q33_excluded_site`.
