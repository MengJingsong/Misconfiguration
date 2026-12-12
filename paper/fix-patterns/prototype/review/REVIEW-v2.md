# Second review of `DESIGN-v2.md` (A18 step 2), before the F1 freeze

*Reviewer: independent subagent, 2026-12-12. A light, fast pass. Read: `review/REVIEW.md` (R) and `DESIGN-v2.md` (V; "V:n"
is a line in V). One case line was checked (H-B13 `amendments.md` N3, L27-28). Nothing was run, and nothing in the
repository or on any node was changed. Owner decisions taken as given: (a) if the RS fails feasibility at 2 GiB, the RS
runs at 4 GiB, decided before any HBase ledger run; (b) if the C-U3 probe fails the P_ref ≥ 0.90 floor, the probe is
redesigned before F2, and otherwise C-U3's P cells are exploratory.*

## 1. Are R's blockers and majors resolved in V's text?

| R | Status | Where in V / what is left |
|---|---|---|
| B1 | **partly** | §2.1 PERSITE, §5.3 combined attacks, K1. But PERSITE (cap B per site, each component ≤ 0.95 B) can never refuse, so "PERSITE fails" is guaranteed once STOCK-combined fails. V admits this (V:569-570). Only "D1 holds" can fail. See N4 |
| B2 | **partly** | §3.1 allow-list, freeze, hash, rank/precision/recall, THROWER, completeness number: these resolve it. Left: (i) the reviewer edits the rows toward §3.2, so the scores measure agreement with the author; (ii) the allowed protection-map and Summary lines may name interventions; (iii) both held-out paths reuse the identical hook (V:577-578), so they test that the hook is shared, not the derivation. Edits E7-E8 |
| B3.1 drift | resolved | §5.1 (a)/(b); H-B8 (a) only |
| B3.2 H | resolved | §5.1. Small gap: "not measured" is likely on most protecting runs (the old generation never fills). Edit E9 |
| B3.3 histogram | resolved | §5.1 holder fingerprint |
| B3.4 windows | resolved | §5.0 rule W |
| M1 | resolved | BREAKER arm (§2.1, §4.3, K3). But see N2: the "protects" rule cannot credit BREAKER |
| M2 | **partly** | §2.1 object-graph sizes. C2 folded into C1 (owner P4, accepted). The A9 "reconciliation" double-counts: R0a's f = 2,094 B is (histogram − base) / entries, so it already includes the names (amendments N3 L27-28). V charges 2,094 + 554 (V:165, V:334, and 2.65 KB at V:559). Edit E6 |
| M3 | resolved | §2.1 same `Sizes`; §5.2 C-B19 T SIMPLE+ is x, and H-B8 SIMPLE+ ≈ D1 |
| M4 | resolved | §2.5 the new FIFO reclaimer; §4.2 a refusal removes the inserted entry |
| M5 | resolved | §2.3 transfer plus the feasibility rule. The owner's 4 GiB decision is not yet in the text (N5) |
| M6 | resolved | §2.3 L_base from OFF idle warm-ups |
| M7 | resolved | §2.5 gated assist on its own thread; §5.1 GC cost; D1_NOGC |
| M8 | resolved | §5.0 open-loop runs count only if the load was fully issued; §5.1 goodput |
| M9 | resolved (risk A23) | §5.0 H-B13 probe; §5.1 floor. The C-U3 wording does not match the owner's order yet (E5) |
| M10 | resolved | §6 closed-loop peak, A/A, ×10 rule, 2 GiB RS prediction, A16 check. If the RS goes to 4 GiB, §6's "case heap" for HBase must follow (E4) |
| M11 | resolved | §5.0 voiding rule; C-C6 read. Heap is not a STOCK rerun trigger (E4) |
| M12 | resolved | §5.5 timing and a reconnecting run; §1.3 "on H-C1" only. Not adopting CLIENT_IP is justified (V:760) |
| M13 | **partly** | §8 says ~15 working days, Hadoop first. But library (3 d) followed by Hadoop hooks (3 d) does not fit 12-15..12-19 (5 working days), and the 12-24 checkpoint also needs ~25 node-h. The 12-24 date is already infeasible by V's own estimate. Edit E10 |

## 2. New problems introduced by v2

**N1 (major, contradiction). D10 against scored D1 P cells.** §0 D10 (V:36): "P cells for D1 without D4 are exploratory".
But §5.2 scores D1 P✓ as **l** on C-B19, H-B13, HB-B3 and HB-S8, and §5.3 does the same on Hadoop and HBase. Plan 甲
made D1 the main arm everywhere except H-C1, so D10's reason no longer holds. As written, the scorer cannot tell whether
those cells count. → E1.

**N2 (major, baseline cannot win).** "protects" requires R(attacker) > 0, where R is defined as "refusals **at D1 sites**"
(V:491, V:499). BREAKER charges nothing and refuses at its own check sites, so it can never "protect". The same holds for
SIMPLE+ at moved points and for THROWER where its site is not a D1 site. Drift is vacuous for BREAKER. As a result, the
"honest tie" V promises for gradual accumulation (V:400, V:594-595; BREAKER 0/3 l on H-B8, HB-S8, C-C6) cannot be
recorded: D1 beats BREAKER by construction there. → E2.

**N3 (major, undefined comparator).** K2-K4 use "D1 > X", but V dropped v1's definitions ("D1 beats …", DESIGN.md:474-476),
and §5.1 never defines ">". K4's "HB-S8 goodput" compares against D1's HB-S8 goodput cell, which is **x** (V:529), so
it is unscorable. K2 calls C-U3 a "firm" cell, but its D1 cell is **0/3 l** (V:525). → E3.

**N4 (major, rule that must fail). The PERSITE half of K1/C3 is true by construction.** C3 as worded ("one summed
budget, not per-site budgets, closes the classes") claims more than the test can show. PERSITE with cap B per site is
the most generous per-site setting. A partitioned cap (B/2 per site) would also hold the combined attack, and V's
argument against it (V:136-137: it refuses single-site loads that D1 admits) is never tested. → E11 (wording, required);
the PARTITION arm (optional) would make the C3 test two-sided.

**N5 (major, owner decision not wired in).** §2.3, §9 and O1 still present 4 GiB as an open owner choice. Moving the RS
to 4 GiB after F1 also changes every HBase prediction: the 2 GiB HB-B3 bomb, HB-S8 R = 400, combined s, and the reuse of
HB-S8's STOCK (filed at 2 GiB). §5.0 D8 reruns STOCK only on a node, architecture, JDK or workload change. A quick check
at 4 GiB: pool cap ≈ 1,474 MiB + 4 × 7 MiB = 1,502 MiB ≤ B ≈ 3,482 − 1,638 − L_base. That passes only if L_base ≲ 190 MiB,
so 4 GiB is narrow too. → E4.

**Minor.**
- (n1) BREAKER on Parallel/CMS is predicted to give "early refusals" from garbage (V:526, V:529), yet the matched controls
  under BREAKER predict 0 false refusals (l) (V:535-536). These two predictions conflict on Hadoop and HBase. Make those
  control cells x.
- (n2) V:566: 0.95 × 772 MiB = 733 MiB ≈ 0.72 GiB, not 0.69 GiB; 2s + 150 MiB ≈ 1.6 GiB, not 1.5 GiB.
- (n3) The held-out K4 bullet is near-certain (both cells are f on a shared hook). This is fine if it is worded as the
  reuse of a hook (E8).
- No held-out contamination found: the held-out rows are on the forbidden list (V:298) and take precedence over the
  allowed Summary bullet.

## 3. Verdict: **freeze after these small edits** (all are text edits; none needs node data)

- **E1 (§0 D10, V:36):** replace with "**D10 (revised by plan 甲).** P cells under D1 are scored where marked f/l. On
  H-C1 (D4 case), P under D1 stays x."
- **E2 (§5.1 R, V:491):** "refusals at D1 sites" → "refusals **at the arm's own charge or check sites** (for BREAKER, its
  check sites)". Add to "protects" (V:499): "drift applies only to arms that charge; for BREAKER, drift is n/a."
- **E3 (§5.1, after "Per arm"):** add "**D1 > X in a cell:** X fails (E ≥ 2/3) and D1 protects; both cells must be f or
  l. **Tie:** both protect, or both fail." In K2, change "the 3 firm placement cells" to "the 3 placement cells (C-B19 T2
  f, C-U3 l, HB-B3 f)". In K4, change "C-U3 undercount, HB-S8 goodput" to "C-U3 (E); HB-S8 goodput reported, not scored".
- **E4 (O1 decided):** in §2.3 (after V:221), §9 row 1 and V:734, replace the owner-choice text with: "**Decided (owner,
  2026-12-11):** if the RS fails the rule at 2 GiB, the RS runs at 4 GiB. This is decided at HBase F2 from the OFF
  warm-ups, before any HBase ledger run. All HBase STOCK runs are then rerun at 4 GiB (HB-S8 is not reused), the HBase
  rows of §5.2/§5.3/§6 are re-frozen at 4 GiB at HBase F2 with the same rules, and the 2 GiB HBase rows become void. If
  4 GiB also fails the rule, HBase is reported as infeasible under the rule." Add "heap" to the D8 rerun triggers (V:419).
- **E5 (§5.1 floor, V:503-504, and §9 row 3):** "it is redesigned before F2, or every P cell of that case becomes
  exploratory" → "it is redesigned before F2; if the redesigned probe still fails the floor at F2, every P cell of that
  case is exploratory (owner, 2026-12-11)."
- **E6 (A9; V:165, V:334, V:559):** "2,094 B per entry plus 554 B per name, charged once" → "2,094 B per entry, names
  included (R0a: histogram delta / entries)". In §3.2 use "`array(4n)` + n × 2,094". In §5.3 use n = s / 2.1 KB. Keep A9.
- **E7 (§3.1 steps 1 and 8):** add "Allowed case lines that name an intervention (I1, I2, …), a diff, or the words
  'fix'/'patch' are dropped by the allow-list and logged." Add "The §3.2 reference rows are hashed at F1, and the raw
  output is also scored (precision/recall) against them, not only against the reviewed final rows."
- **E8 (§1.2 C1 evidence, V:91, and K4):** "two held-out attack paths not used in the derivation" → "two held-out
  daemons reached through the same derived hook (reuse, not new derivation)".
- **E9 (§5.1 H):** add "In the diagnostic run, H is also measured at the `dumpHeap(live)` full GC."
- **E10 (§8):** "~12-24 first combined-attack pair" → "first combined-attack pair when Hadoop F2 + 25 node-h are done (by
  V's estimate ≈ 12-31)".
- **E11 (§1.2 C3, V:94 and K1):** "One summed node-wide budget, not per-site budgets, closes the classes" → "One summed
  node-wide budget closes a combined attack whose components each stay within independently sized per-site caps (as in
  production practice). PERSITE failing is by construction; the scored half is that D1 holds." *Optional:* add a
  PARTITION arm (cap B/2 per site) on the combined attacks and on each component alone. The prediction: PARTITION holds
  the combined attack but refuses a component alone that STOCK survives.

The other review findings (B3, M1, M3-M12) need no further change before F1.
