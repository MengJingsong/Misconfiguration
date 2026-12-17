# Independent review: A18 Hadoop F2 package (AMENDMENT-A2 revision), 2026-12-17

Scope: `hooks/hadoop/f2/F2-PACKAGE.md` (cited as PKG:line), `budget.json`, `budget.py`, `F2-CALIBRATION.md`, checked against
DESIGN F1, ERRATUM-F1, A1, A2, IMPL-NOTES and the final rows. I did a light review that looked for blocking problems.

**Checked and correct:**
- I recomputed these and they match: B = 1,178,556,620; F = 1,393,331,200; s = 835,998,720 (the 0.6 term binds);
  0.95 B; B/2; K8 = 100,856; c = 7; the steps 1.1 s and 1.2 s (K8 110,942 / 121,027, c 7 / 8); the D1 frame counts
  8 alone and 4 under PARTITION; the H-C1 holding 1,073,741,952; the BREAKER limit; δ and the feasibility check; the
  listing and join thresholds (to ±1); S1's sum.
- L_base is the maximum of the six warm-ups. The P_ref medians match their runs.
- The sha256 values of the F2 files match the package.
- The frozen values use only `f2a2-*` runs. The superseded runs are kept apart in the record.
- Calibration followed the rule: components alone ×3 at s (0/3 each); steps of 10 %; E 3/3 at step 2; below the
  cap. The extra re-check of the components alone at s' (0/3 each) is good practice.

## BLOCKER

**B1. The held check (DESIGN §5.1 "H") was not restated under A2, and its threshold is not frozen.**
- The rule is: old gen after a major GC ≤ (1 − h)·Xmx + cache + δ = 1,825,369,712 B.
- The old gen can hold at most H = 1,431,830,528 B. So on Parallel this check can never fail.
- A2 §2 lists four formulas where H replaces Xmx. The held check is not one of them. Neither `budget.json` nor the
  package states the threshold, yet it is a "protects" condition and a K6 input.
- Fixing it after the results are in would be tuning.
- **Fix:** get an owner ruling now: either 0.85·H + δ = 1,217,064,060 B, or keep Xmx and say the check is vacuous on
  Parallel. Add the value to `budget.json` and PKG §1. Rename one of the two "H"s.

## MAJOR

**M1. The H-B8 BREAKER cell is kept (PKG:150, :354 "A2-F1"), but its reason fails on the A2 numbers.**
- `f2-wu-b8-1/heap-info.txt` shows ParOldGen 1,398,272K and PSYoungGen 672,256K. So the most heap that can be in use
  is about 2.12 GB, and the BREAKER limit is 2.04 GB.
- A refusal therefore needs the old gen above about 94 % and eden nearly full at the same time. After each full GC,
  used heap falls back to the live old gen and the check admits again, so live keys can grow to the old-gen capacity.
- "Early refusals because used heap includes garbage" no longer follows. Under A2 §3 and PKG:139–140 this cell
  becomes **x**.
- A paper reviewer will also see an asymmetry: D1's B got the collector correction, but the baseline kept a limit the
  old gen can never reach.
- **Fix:** mark the cell x. State in PKG §5.3 that BREAKER is kept to match how it ships (ES definition) and that this
  favours D1 on Parallel.

**M2. The combined D1 reason (C2, PKG:310–313) is wrong, and the arm may fail the R > 0 condition.**
- The H-B8 fill finishes before the frames open (`run-combined.sh` order).
- By the package's own numbers, 8 frames fit alone with 103.8 MB to spare. So under node-wide reclaim, D1 evicts the
  cache down to about 12k keys and admits **all 8 frames, with 0 refusals**. "Refuses only after that" is false.
- §5.1 says "protects" needs R(attacker) > 0, and it only counts evictions "next to" refusals. K1 depends on D1
  protecting this attack, and the same applies to D1_NOGC.
- **Fix:** before sign-off, get an owner ruling on whether evicting attacker-owned cache entries counts toward R > 0
  (for combined D1/D1_NOGC and for H-B8 D1). Correct the C2 text.

**M3. Withdrawn cells need an honest reason, and their effect on K1–K3 is not shown.**
- S2 (PKG:340) withdraws the firm H-B13 D1 cell at N = 800k by citing the 296k smoke. But at 800k the listing is
  refused because it is above the threshold.
- The real reason is quantitative. In smoke6, a listing charge of 971.7 MB came with an old-gen peak of 1,309.8 MiB.
  So at the 361,409-entry threshold the old gen may fill before the refusal fires.
- As written, it reads as a firm cell withdrawn after a smoke failure.
- Withdrawing it also removes one of K3's three firm cells, so K3 now needs both C-B19 T2 and HB-B3.
- **Fix:**
  - State the quantitative reason in S2.
  - Add a rule: every cell made x by A1/A2 is reported in the paper with its F1 text, the reason and the outcome.
  - Add a short table of which K1–K3 inputs are still scored.

**M4. The H-B8 + H-B13 pair is called "not constructible" on the F1 s only (PKG:422–425, "A2 does not reopen it").**
- At the A2 s, N13 = 174,308. That is below CA1's 200k files, which STOCK handled with E 0/3. So the
  component-alone condition would probably pass now.
- No ruling is cited for "A2 does not reopen it".
- **Fix:** record an owner ruling that A1 stands. Report the pair as "not constructible at the F1 sizing; not retested
  under A2", and word the paper the same way.

## MINOR

- **m1. The H-B8 D1 holdings count only the entry charge of 8,112 B** (`budget.py`:40, :391, :420). They leave out
  the spill charge (≥ 168 B for P = 1) and the queue charge (24 B) per key.
  - Per key that is about 8,304 B. The holding at K8' becomes about 1,005.0 MB, not 981.8 MB (PKG:241, :284, :293,
    :312). The key threshold becomes about 141,800, not 145,156.
  - No conclusion changes, because the holding is still ≤ B − margin.
  - **Fix:** recompute from the sum over the D1 sites, after checking P.
- **m2. C3 (PKG:315–321) makes two cells x whose reasons the A2 numbers confirm**: 8 of 8 frames are admitted alone,
  and 4 of 8 are refused under PARTITION.
  - In F1, "attack payload" did not make the HB-B3 or C-B19 cells x.
  - This breaks the package's own rule at PKG:140. It does no harm to the scoring, but **fix:** keep the cells (l)
    or give a reason that actually fails.
- **m3. P_ref(combined) pools both probes (P_all)** (`budget.py`:256). The NM probe has about 1,020 ops and the victim
  probe 30, so the victim probe (0.967) carries about 3 % of the weight. This choice is not recorded as a ruling.
  - **Fix:** get an owner ruling: P✓ checked per probe, or P_all.
- **m4. The estimates do not match the scripts.**
  - PKG:186 says "H-B13 arms 6 × 3", but `queue-counted.sh b13` runs 5 arms (15 runs).
  - The exploratory arm's cost is given as 1–2 h (PKG:199), 2.2 h (the script) and 1.5 h (PKG §6).
- **m5. `queue-counted.sh` does not pin nodes for `comb` and `comp`.** Step 2 was calibrated on pc91, and the base jars
  differ per node (d16).
  - **Fix:** pin `comb` to pc91.
  - Also state how the §5.0 rule "+2 runs on a mixed result" will be carried out. The script does not do it.
- **m6. Hooks against the final rows:** they match. These changes are recorded: joincopy (IMPL §10, PKG §7.7), the
  listing size (R2), the H-B13 THROWER size (Q-N4), the frame's +16 B (§7.9), and the H-B8 THROWER
  (`THROWER-H-B8.md`). Two gaps:
  - `H-C1.breaker@Server:2542` is named in no ruling, not even A1. It follows from the §4.2 definition. **Fix:** add
    one owner line.
  - IMPL-NOTES §2, hook 1 still shows the 2,094 B size that R2 superseded.
- **m7. Two cells have no counted run here.**
  - There is no fingerprint or size-check run for `H-C1.frame` on the NM.
  - The "large legitimate request" is marked "unchanged" (PKG:175), but the combined control runs only in STOCK.
  - **Fix:** name the package that runs them (the NN), or add one D1 run of the combined control.
- **m8. The ⌈s / frame⌉ rounding should be stated in PKG §5.1.** At step 1, c stays 7, so only H-B8 grew. At s', the
  H-C1 component holds 1.07 s'.
- **m9.** N13 recomputes to 174,308, not 174,307. It is informational only.

## Exposure to "tuned after seeing results" (item 6)

These points are defensible: H is a constant reported by the JVM, nothing is fitted, every run so far is STOCK, OFF
or a smoke, and every counted script refuses to run without `F2-SIGNED`. The paper must still disclose them:
- **A2 lowered B after a D1 smoke failed.** The v4 smoke at 296k ran out of memory, and the A2 smoke at the same N
  then passed.
- **Joincopy was added after the STOCK OOM stack was seen.**
- **A2 corrected only D1** (M1).
- **Most Hadoop D1 cells are now x** (M3). The only scored D1 cells left are the H-B8 CA control and the H-B8
  component alone.

If B1 and M1–M4 are fixed, the main remaining risk a paper reviewer could raise is the BREAKER asymmetry.

**Verdict: sign after fixes.** First fix B1 and get the owner rulings for M1–M4. The minor items can be fixed in the
same edit.
