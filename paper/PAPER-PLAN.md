# Paper Plan — Throttling / Misconfiguration

Living planning doc for the research paper built on this repo. It records the
target venues, the case-count goals, what is still missing before the paper is
complete, and the framing decisions reached so far, so that experiments can be
designed against a clear target. Dates and counts here are a snapshot — update
them as the work moves.

**Last updated:** 2026-12-07 · **Owner:** Jingsong Meng (OSU)

---

## 1. The paper in one paragraph

An empirical study of **resource-exhaustion (OOM) defects in distributed data
systems**, found with an AI-agent pipeline over CodeQL-preprocessed source. The
core finding is that **documented capacity limits do not actually bound memory**:
under *shipped-default* configuration, reachable workloads (convergence of
independently bounded allocations, and bypasses of a single capacity check)
drive nodes out of memory. The paper's weight is on the **verified OOM cases and
what they reveal**, with the agent pipeline as the method that makes the study
scale across systems.

Positioning agreed with advisor: the approach finds **many undocumented, real
OOM cases**.

---

## 2. Target venues (deadlines verified 2026-12-07, AoE)

| Venue | Deadline | Fit | Notes |
|---|---|---|---|
| **ISSTA 2027** | **Jan 11, 2027** (full paper); **mandatory abstract Jan 8** | Program-analysis audience | Tightest overall; the abstract is a hard gate three days before the paper. |
| **ATC '27 (ACM SIGOPS Annual Technical Conference)** | **Jan 19, 2027** (paper; no extensions) | Strong systems fit — real-systems empirical findings | Now run by **ACM SIGOPS** (atc.sigops.org/2027), not USENIX. Conf June 28–Jul 1 2027, Rennes, France. Tightest *systems* target at ~6 weeks out. |
| **USENIX Security '27 — Cycle 2** | **Jan 26, 2027** (paper); mandatory registration Jan 19 | Pre-auth / low-privilege attacker cases | **Requires responsible-disclosure handling** → the upstream-report decision (§5) must be settled first. Frame the client-triggerable cases around the threat model. |
| **SOSP 2027** | **Not yet announced** (historically ~April) | Top systems venue; best overall fit | ~3 extra months would let Hadoop + HBase be done solidly. Strong candidate for the *primary* target once the date posts — watch sigops.org/s/conferences/sosp/2027. |
| **CCS 2027 — Cycle 2** | **Not yet announced** (CFP still in draft) | Security route, alternative to USENIX Security | Confirm dates when the CFP posts; a later security option if the January USENIX window is too tight. |

**Reading of the field:** the January dates (ISSTA, ATC, USENIX Security) are
~6 weeks out with the Hadoop/HBase OOM results not yet produced — a hard sprint.
**SOSP 2027 (≈April) is the more realistic primary target**: best venue fit, and
it buys the ~3 months needed to do the other two systems properly. Treat a
January submission as a stretch goal, not the plan. Either way, two systems done
solidly beats three done thinly.

---

## 3. Case-count goals

| System | Status | Target for submission |
|---|---|---|
| **Cassandra** | **52 true positives** (Phase 2 stage 2, V1–V7), broad subsystem coverage | Done; this is the anchor. |
| **Hadoop** | Phase 1 stages 1–2 complete; **OOM experiments not started** | ~10–15 real, run-confirmed true positives; a few genuinely new. |
| **HBase** | **Not started** (no repo presence yet) | ~10–15 real, run-confirmed true positives; a few genuinely new. |

**More important than raw count:**
- **Mechanism parity** — show that the four mechanism classes (convergence,
  bypass, unprotected accumulation, combo) each appear in the other two systems,
  i.e. the taxonomy is general, not a Cassandra artifact.
- **Portability cost, recorded as it happens** — for Cassandra→Hadoop and
  Cassandra→HBase: how many prompts / CodeQL queries changed, how many days,
  how many tokens. This is the evidence for the "portable method" claim and is
  very hard to reconstruct after the fact.

---

## 4. What's still missing before the paper is complete

- [ ] **Hadoop OOM experiments** (Phase 2) — none yet.
- [ ] **HBase** — entire pipeline from scratch (Phase 1 + Phase 2); biggest risk.
- [ ] **Portability-cost data** — captured during the Hadoop/HBase runs, not after.
- [ ] **CodeQL-preprocessing ablation** — show accuracy/cost with vs. without the
      CodeQL + preprocessing stage, so the method is more than "we used an AI."
- [ ] **A local recall / ground-truth check** — pick one subsystem (e.g.
      memtable), enumerate its capacity checks by hand, and report a local recall
      so the paper can speak honestly about false negatives. (Full-codebase
      ground truth is not realistic; a scoped one is.)
- [ ] **Phase 1 stage-4 coverage number** — of the 52 Cassandra true positives,
      how many have an actual stage-4 runtime-verification result vs. only a
      stage-3 paper estimate. Needed to answer "what is your Phase 1 stage-4
      coverage?" (see §6). Not yet counted.
- [ ] **Upstream-report decision** (§5) — gates the Security-venue disclosure story.
- [ ] **Paper draft** — the Cassandra half can be drafted now; it need not wait
      for Hadoop/HBase.

---

## 5. Open decisions

- **Report to upstream? — UNDECIDED.** The repo currently states JIRA is read-only
  and nothing is posted upstream (owner, 2026-11-17), but this is **not finalized**;
  reporting the most severe cases is still on the table. This directly shapes:
  (a) whether the 24 "new" cases can carry developer-confirmed weight or must rest
  entirely on the project's own V1–V7 evidence, and (b) eligibility/story for a
  responsible-disclosure venue like USENIX Security. **Decide early** —
  confirmations take time to obtain.

---

## 6. Framing decisions (how to present the evidence)

These came out of review of the verification protocol and the candidate list;
they keep the paper's claims defensible.

- **Evidence weight sits on Phase 2 stage 2 (V1–V7).** This is the one bar all
  52 Cassandra true positives actually cleared, and it is strong (≥3 failing runs
  per condition, ≥3 matched controls, U measured independently of K, intervention
  ×3 or argued infeasible, defaults only, budget argued acceptable). The paper's
  per-case evidence is this run, not a stacking of two phases.
- **Phase 1 is "candidate discovery + code-path tracing," not independent
  verification.** Phase 1 stage 2 only ranks; it verifies nothing. Stage 4
  (runtime) covers *some* cases and strengthens those, but **not all** true
  positives have a stage-4 run — many (especially the autonomous wave from
  2026-11-17) reached Phase 2 from a stage-3 estimate. **Do not** claim "every
  case was runtime-verified in both phases"; the candidate list would contradict
  it. State the stage-4 coverage honestly (§4 item).
- **What V1–V7 proves is reproducibility + default-config + client reachability —
  not "this is a real-world bug" in the abstract.** Phrase the claim as "a
  stable, reproducible OOM reachable by an ordinary client under shipped
  defaults," which is exactly what stage 3-b (client-trigger) backs up
  (36/53 client-triggerable alone, incl. 4 pre-auth). This is both true and
  harder to rebut than a bare "real bug" claim.
- **Recall is out of scope unless scoped.** The pipeline measures precision and
  reproducibility; it does not measure how many constraints the agent missed at
  the entry (Phase 1 stage 1–3). Either state recall as out of scope, or report a
  scoped local recall for one subsystem (§4 item).
- **"Default constraints only" is a deliberate scope choice** (owner, 2026-11-23):
  OOMs reachable only by changing a capacity setting from its default are false
  positives. This pre-empts the "you just misconfigured it" reviewer objection,
  but it also keeps the custom-regime reproduced-OOMs (R2, R3, R4) out of the
  headline results.

---

## 7. Snapshot of current results (Cassandra, as of 2026-12-07)

From `experiments/OOM-exp/cassandra/cases/_INDEX.md` and the stage-3 READMEs:

- **52 true positives** (Phase 2 stage 2, V1–V7).
- **JIRA check (stage 3-a):** 53 checked (52 + R15-B). 24 **new** (no issue, no
  fix, no doc warning); 23 mentioned in JIRA (11 exact, 12 partial); 7
  fixed-but-incomplete in 5.0.9; 5 fixed-upstream-not-in-5.0.9; 5 documented-only.
- **Client-trigger check (stage 3-b):** 36/53 client-triggerable alone — 4
  pre-auth, 6 login-no-grants, 19 data-role, 7 DDL-role; 16 given an outside
  condition; 1 not client-triggerable.
