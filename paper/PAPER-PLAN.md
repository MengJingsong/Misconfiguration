# Paper Plan — Throttling / Misconfiguration

Living planning doc for the research paper built on this repo. It records the
target venues, the case-count goals, what is still missing before the paper is
complete, and the framing decisions reached so far, so that experiments can be
designed against a clear target. Dates and counts here are a snapshot — update
them as the work moves.

**Last updated:** 2026-12-09 (§3, §4, §7, §7b: hand-copied numbers and progress replaced by links to `paper/results.py`, FLOWCHART §5 and `TODO-ATC27.md`; old text in Appendix A); 2026-12-08 (venue section collapsed to the ATC decision; tasks moved to `TODO-ATC27.md`; CodeQL reframed; HBase phase-1 status, portability logs, stage-4 coverage from `paper/stage4-coverage.py`; result numbers from `paper/results.py`) · **Owner:** Jingsong Meng (OSU)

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

**Decision (owner, 2026-12-07): target ATC '27** (ACM SIGOPS, atc.sigops.org/2027): paper due **Jan 19, 2027** (AoE, no
extensions); conference June 28–Jul 1 2027, Rennes. **Fallback: SOSP 2027** (not yet announced, historically ~April;
watch sigops.org/s/conferences/sosp/2027). The task list for the ATC push is [`TODO-ATC27.md`](TODO-ATC27.md).

Considered and not pursued (2026-12-07): ISSTA 2027 (Jan 11, abstract Jan 8), USENIX Security '27 cycle 2 (Jan 26;
needs the disclosure decision first), CCS 2027 cycle 2 (CFP not posted).

---

## 3. Case-count goals

Counts are **not copied here** (2026-12-09): result numbers come from [`paper/results.py`](results.py), generated from
the `_INDEX.md` files; per-step results are in [`experiments/FLOWCHART.md`](../experiments/FLOWCHART.md) §5.1; task
progress is in [`TODO-ATC27.md`](TODO-ATC27.md). This section's text as of 2026-12-09, with its hand-copied numbers, is
kept in [Appendix A](#appendix-a-archived-snapshots-3-4-7-7b-2026-12-09).

| System | Where it stands (counts in `paper/results.py`) | Target for submission |
|---|---|---|
| **Cassandra** | Phase 2 done; broad subsystem coverage. Cases: [`OOM-exp/cassandra/cases/_INDEX.md`](../experiments/OOM-exp/cassandra/cases/_INDEX.md) | Done; this is the anchor. |
| **Hadoop** | Phase 1 stages 1–5 run; Phase 2 true positives with stage 3-a/3-b done; Kerberos arm done (TODO A7). Cases: [`OOM-exp/hadoop/cases/_INDEX.md`](../experiments/OOM-exp/hadoop/cases/_INDEX.md) | ~10–15 real, run-confirmed true positives; a few genuinely new. |
| **HBase** | Phase 1 stages 1–3 and 5 done, stage 4 partly run and frozen (TODO A1); Phase 2 wave 1 done with stage 3-a/3-b (TODO A5). Cases: [`OOM-exp/hbase/cases/_INDEX.md`](../experiments/OOM-exp/hbase/cases/_INDEX.md); rulings: [`wave1-plan.md`](../experiments/OOM-exp/hbase/wave1-plan.md) | ~10–15 real, run-confirmed true positives; a few genuinely new. |

**More important than raw count:**
- **Mechanism parity** — show that the four mechanism classes (convergence,
  bypass, unprotected accumulation, combo) each appear in the other two systems,
  i.e. the taxonomy is general, not a Cassandra artifact.
- **Portability cost, recorded as it happens** — for Cassandra→Hadoop and
  Cassandra→HBase: how many prompts / CodeQL queries changed, how many days.
  This is the evidence for the "portable method" claim and is
  very hard to reconstruct after the fact. **The paper reports no token counts** (owner, 2026-12-09: Hadoop's were never
  logged and the HBase log recorded final context size, not consumption; TODO O12, A16). Logs: HBase live in
  [`hbase/portability-log.md`](../experiments/capacity-enforcement-exp/hbase/portability-log.md) (from 2026-12-07);
  Hadoop reconstructed from git history in
  [`hadoop/portability-log.md`](../experiments/capacity-enforcement-exp/hadoop/portability-log.md) (no token counts).

---

## 4. What's still missing before the paper is complete

State of each piece of evidence, one line each. Figures live in the linked files; who does what and the progress of
each task is in [`TODO-ATC27.md`](TODO-ATC27.md) (item numbers O… / A…). Text as of 2026-12-09 in
[Appendix A](#appendix-a-archived-snapshots-3-4-7-7b-2026-12-09).

- [ ] **Hadoop OOM experiments** (Phase 2) — true positives filed with stage 3-a/3-b; Kerberos arm and corroboration
      done (TODO A7); default-heap column, dedup and severity columns open (TODO A11).
- [ ] **HBase** — Phase 1 stage 4 partly run, frozen (TODO A1); Phase 2 wave 1 done (TODO O4, A5); HBase's role in the
      paper decided on 2027-01-05 (TODO O12).
- [ ] **Portability-cost data** — logs linked in §3; open: keep the HBase log through Phase 2 (TODO A16). No token
      counts in the paper (owner, 2026-12-09; TODO O12).
- [ ] **CodeQL-preprocessing ablation** — design frozen and pilot run 2026-12-08
      ([`ablation-codeql/`](ablation-codeql/), pilot results in `pilot-2026-12-08.md`); the pilot puts the "CodeQL saves
      cost" claim at risk at subsystem scale. Open: owner decisions D1–D8 (`DESIGN.md` §11), full run (TODO A12),
      relocation blind spot (TODO A13).
- [ ] **A local recall / ground-truth check** — first pass 2026-12-08 on the Cassandra memtable
      ([`recall-memtable/README.md`](recall-memtable/README.md), recall figures there). Open: owner spot-check of the
      borderline items, which can change the denominator (TODO O11).
- [x] **Phase 1 stage-4 coverage number** — [`stage4-coverage.py`](stage4-coverage.py) (2026-12-08). A phase-1 stage-4
      run tests whether the constraint caps, not the OOM, so it is not a second OOM verification (§6.1).
- [ ] **Upstream-report decision** (§5; TODO O1–O2, A3–A4).
- [ ] **Paper draft** — the Cassandra half can be drafted now; it need not wait
      for Hadoop/HBase (TODO O9, O10).

Pipeline review, simulated ATC review and merged remediation list (2026-12-08, English and Chinese):
[`pipeline-review-2026-12-08/`](pipeline-review-2026-12-08/README.en.md).

---

## 5. Open decisions

- **Report to upstream? — DECIDED 2026-12-10** (owner with the advisor; TODO O1): yes, as **OOM issues, not security
  vulnerabilities**, through **public JIRA** from an account without the real name (JIRA shows the user ID, so
  double-blind holds); no embargo for these. **Exception (owner, 2026-12-10):** the five cases that hold with the project's
  own security settings on and no credentials (Cassandra B9, B13, B19; Hadoop C1, B32) go privately to the security lists
  under the ASF process, reproductions private until a fix release. **Venue: ATC '27.** Developer replies to these reports are the W3 evidence.
- **"Shipped defaults" vs "secure configuration" — SETTLED 2026-12-10** (owner with the advisor): with the results
  reported as OOM issues, not vulnerabilities, this is no longer a framing question; the headline stays "shipped
  defaults" (reliability, fits ATC). The main table keeps a "still holds with authentication on" column (evidence type:
  run / by code / does not hold / unknown; TODO A11) to answer W2's realism question. **HBase Kerberos runs are
  optional**: only to complete that column; node time goes first to A18 and A17. The ethics section needs only a
  sentence or two on reporting publicly as OOM issues.
- **Generic solution — DECIDED 2026-12-10** (owner; TODO A18): add a fix-pattern analysis (from every true positive's
  verified intervention) **and a prototype** node-wide memory accountant that charges the actually held bytes, shown on
  2–3 cases per system with overhead measured. It strengthens the paper beyond a bug study; if overhead data are not
  credible by 2027-01-05, the paper reports the fix patterns only and the mechanism as future work.

---

## 6. Framing decisions (how to present the evidence)

These came out of review of the verification protocol and the candidate list;
they keep the paper's claims defensible.

### 6.0 Innovation split — what to lead with (for an ATC-style empirical paper)

For an empirical systems paper, reviewers judge **what new, verified facts about
real systems you found**, not which tool found them. Budget the novelty
accordingly, and write the intro in this order:

- **Core contribution (~70%) = the findings + the taxonomy.** The general
  phenomenon — "documented capacity limits do not actually bound memory under
  shipped defaults" — plus the run-confirmed OOMs (counts from `paper/results.py`, §7;
  as of 2026-12-08 Cassandra 55 and Hadoop 19 true positives, 29 "new" by stage 3-a), **and** the convergence /
  bypass / unprotected-accumulation / combo **mechanism taxonomy** if it holds
  across all three systems. This is the headline and the reason to accept.
- **Supporting contribution (~30%) = the AI pipeline, only when made
  measurable.** "We used AI agents" is not novel on its own by 2027. The pipeline
  earns credit through three *measured* claims: (1) **portability** — one agent
  design carried across three systems, proven with migration-cost numbers
  (§3); (2) **CodeQL preprocessing + banding** — framed as **an enumerable,
  auditable search space**, not as a token saving: the ablation pilot (§4) found plain
  source reading cheaper and more complete at subsystem scale, so the ablation is
  reported as measured, together with the relocated-library blind spot (TODO A12,
  A13); (3) **the V1–V7 verification protocol** — the
  methodological rigor that makes the findings trustworthy.
- **Do not lead with the pipeline.** Framing the AI workflow as the first
  selling point risks rejection ("methods contribution too thin for a systems
  paper, and the empirical findings are buried"). The pipeline is the
  **enabler and the credibility**, not the headline: it convinces reviewers the
  cases are real and were obtained at scale; acceptance rests on what the cases
  reveal.

### 6.1 Evidence and claims

- **Evidence weight sits on Phase 2 stage 2 (V1–V7).** This is the one bar all
  52 Cassandra true positives actually cleared, and it is strong (≥3 failing runs
  per condition, ≥3 matched controls, U measured independently of K, intervention
  ×3 or argued infeasible, defaults only, budget argued acceptable). The paper's
  per-case evidence is this run, not a stacking of two phases.
- **Phase 1 is "candidate discovery + code-path tracing," not independent
  verification.** Phase 1 stage 2 only ranks; it verifies nothing. Stage 4
  (runtime) ran on the phase-1 case file behind 49 of the 52 Cassandra true
  positives (all 13 Hadoop ones), almost always before Phase 2 took the case;
  3 (U7, U8, U17) reached Phase 2 from a stage-3 estimate alone. But a phase-1
  stage-4 run checks whether the documented constraint caps, not whether the
  OOM happens, so it supports the code-path tracing and is not a second OOM
  verification. **Do not** claim "every case was runtime-verified in both
  phases"; state the stage-4 coverage as counted (§4 item).
- **What V1–V7 proves is reproducibility + default-config + client reachability —
  not "this is a real-world bug" in the abstract.** Phrase the claim as "a
  stable, reproducible OOM reachable by an ordinary client under shipped
  defaults," which is exactly what stage 3-b (client-trigger) backs up
  (39/56 client-triggerable alone, incl. 4 pre-auth and 3 network-peer). This is both true and
  harder to rebut than a bare "real bug" claim.
  *Owner, 2026-12-12:* the paper says "a client", not "an ordinary client": some defects, the introduction's example
  (Hadoop C1) among them, need a crafted client. Who the client is and what it needs is stated with the 3-b counts.
- **Runs are chosen by the sentence that lacks evidence** (*owner, 2026-12-12*). Before adding any run for the paper,
  write the sentence the paper will say and ask which readings it rests on today; run what is missing, and nothing that
  supports no sentence. Do not choose runs by a property of the case (who can trigger it, which system, how easy it is
  to run). Two kinds of claim need different evidence: a *mechanism* claim (the limit does not bound the memory it
  names: U against C, V3) does not depend on the heap; a *severity* claim (the node dies as shipped) needs a run at the
  shipped heap. First applied to the default-heap runs: [`a11-columns/HANDOFF-default-heap.md`](a11-columns/HANDOFF-default-heap.md).
- **Recall is out of scope unless scoped.** The pipeline measures precision and
  reproducibility; it does not measure how many constraints the agent missed at
  the entry (Phase 1 stage 1–3). Either state recall as out of scope, or report a
  scoped local recall for one subsystem (§4 item).
- **"Default constraints only" is a deliberate scope choice** (owner, 2026-11-23):
  OOMs reachable only by changing a capacity setting from its default are false
  positives. This pre-empts the "you just misconfigured it" reviewer objection,
  but it also keeps the custom-regime reproduced-OOMs (R2, R3, R4) out of the
  headline results.
- **Strict and lenient counts for every owner call** (owner, 2026-12-08; review
  remediation item 9, answering W6 "author as judge"). Wherever an outcome rests on
  an owner ruling about a correction made after a reading (an analysis-script fix,
  a runbook fix with a re-run, a changed reading), the paper reports two counts
  side by side: **strict** = the literal result of the frozen design, **lenient** =
  with the correction the call proposes (from 2026-12-09 no owner acceptance is
  needed for the lenient count). Rulings of 2026-12-08 (HBase phase-1 stage 4):
  orders 43, 44, 46, 50 accepted (43, 44, 46: weak true positive strict, true
  positive lenient; 50: true positive in both, no band changed); orders 42 and 45
  not accepted as deciding evidence: the affected tiers are re-run with the
  corrected design as attempt 2, so their class comes from new readings.
  **Phase-1 owner calls are not ruled one by one before the deadline** (owner,
  2026-12-08, widened 2026-12-09): phase 1 of all three systems is frozen
  (Cassandra and Hadoop from 2026-12-08; HBase from 2026-12-09, including the
  stage-4 orders running then and any later HBase phase-1 call), with no further
  stage 4-R retries, and each call is reported as strict and lenient. **Exception:**
  a call that changed a band or the verdict mapping after readings existed (the
  kind of orders 42 and 45) is flagged separately, looked at by the owner, and
  listed separately in the paper. **Phase-2 owner calls are not covered**: the
  owner still rules each one.

---

## 7. Current results

Result numbers are **not copied here** (2026-12-09). Run [`paper/results.py`](results.py) (add `--check` to list rows
it cannot classify): it computes every phase-2 count from `experiments/OOM-exp/<system>/cases/_INDEX.md` (it has no strict/lenient split; phase-2 indexes record none). Strict vs lenient counts for both phases, i.e. the verdicts a human call changed, come from [`paper/human-changes/human-changes.py`](human-changes/human-changes.py) (2026-12-10).
Per-case detail: those `_INDEX.md` files and the case folders; per-step results: [`experiments/FLOWCHART.md`](../experiments/FLOWCHART.md) §5.1.
The Cassandra and Hadoop snapshots that stood here (as of 2026-12-08/09) are kept in
[Appendix A](#appendix-a-archived-snapshots-3-4-7-7b-2026-12-09).

Counting rule: mechanism class = the first class the index's Mechanism cell names (`combo` when it starts with it), so
a mixed case counts once, under its leading class.

---

## Appendix A. Archived snapshots (§3, §4, §7, §7b; 2026-12-09)

The text of §3, §4, §7 and §7b before they were reduced to links (2026-12-09), kept verbatim for the record. **Not maintained:**
its numbers are hand-copied snapshots; current numbers are in [`paper/results.py`](results.py).

### A.3 Case-count goals (as of 2026-12-09)

| System | Status | Target for submission |
|---|---|---|
| **Cassandra** | **55 true positives** (Phase 2 stage 2, V1–V7; U18, B30 and B31 added 2026-12-08: forged internode peer, no credentials), broad subsystem coverage | Done; this is the anchor. |
| **Hadoop** | Phase 1 stages 1–5 run for Jingsong's orders 1–65; **Phase 2 started 2026-12-03: 19 true positives** (C1, U2, U3, C5, U6, U4, B8, C7, B9, B10, S1 combo, U11, U12, B30, B13, U31, U34, B32, B33) — see §7 | ~10–15 real, run-confirmed true positives; a few genuinely new. |
| **HBase** | **Phase 1 started 2026-12-07** (HBase 2.6.7): stages 1–2 done (10,441 units; band A 130), stage 3 done for band A — **112 case files, 103 positive / 9 negative** (orders 1–112); stage 4 orders 1–41 run 2026-12-07/08 on `pc75`, `pc99`, `pc72` (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3; orders 42–112 not run); stage 5 (clue find over the 112 files) done 2026-12-08: 459 candidates (`hbase:OC-1..459`), triage applied after the owner rulings of 2026-12-08 (256 open in 30 holders, 203 skipped; + OC-460–463 from stage-4 findings 2026-12-09, 260 open in 32 holders); **Phase 2 prepared 2026-12-09, wave 1 approved** (triage top 10 + OC-460; `experiments/OOM-exp/hbase/wave1-plan.md`); **wave 1 started 2026-12-09: 11 case files (all designs frozen), 10 true positives** (B1, B6, B3, B2, B9, B4, B11 bypass, U5 unprotected configuration, C7 convergence, S8 combo, `verified-OOM · deployment`; B2's, B9's and B4's heap boundaries below the default (B4: no RS OOM, RS lost 6/6 to GC thrash and an expiry abort, HMaster exit 1/3 there); 1 retry (C10); B11 at the default heap Mixed (memstore and block cache at shipped capacity); B11 3-b alone · unauthenticated network client [table writer; table creator at the shipped heap], 3-a `known-open` (HBASE-30092 exact, fix unmerged); B4 3-b given RS heap ≤ 16 GiB · unauthenticated network client [any authenticated principal, no grant], 3-a `known-fixed (incomplete)` (partial only); 3-a: B1, B3, B2 `new`, B6, U5, B4 `known-fixed (incomplete)`, B9, B11 `known-open`, C7, S8 `known-wontfix / by design`; 3-b alone · unauthenticated network client for B1, B6, B3, U5, B2 given HMaster heap ≤ 6 GiB, B9 given RegionServer heap ≤ 4 GiB, C7, S8 alone) (`paper/results.py`) | ~10–15 real, run-confirmed true positives; a few genuinely new. |

**More important than raw count:**
- **Mechanism parity** — show that the four mechanism classes (convergence,
  bypass, unprotected accumulation, combo) each appear in the other two systems,
  i.e. the taxonomy is general, not a Cassandra artifact.
- **Portability cost, recorded as it happens** — for Cassandra→Hadoop and
  Cassandra→HBase: how many prompts / CodeQL queries changed, how many days,
  how many tokens. This is the evidence for the "portable method" claim and is
  very hard to reconstruct after the fact. **HBase** is logged live in
  `experiments/capacity-enforcement-exp/hbase/portability-log.md` (from 2026-12-07);
  **Hadoop** was not, and is reconstructed from git history in
  `experiments/capacity-enforcement-exp/hadoop/portability-log.md` (2026-12-08:
  commit times as upper bounds, line counts, no token counts). Both ports changed
  **0 lines of CodeQL query logic**; Hadoop rewrote the system-specific passages of
  the stage-3 playbook (+137 / −82 lines) and used every other method doc unchanged.

---

### A.4 What's still missing (as of 2026-12-09)

State of each piece of evidence. **Who does what, in which order, and the progress of each task is in
[`TODO-ATC27.md`](TODO-ATC27.md)** (item numbers O… / A… cited below); this section does not repeat it.

- [ ] **Hadoop OOM experiments** (Phase 2) — in progress: 19 true positives (as of 2026-12-08),
      all four mechanism classes covered (first combo: S1); stage 3-a/3-b done for all 19 (as of 2026-12-08): 3-a new 4, known-open 5, known-fixed (incomplete) 10 (incl. U31, a regression of HADOOP-8986); 3-b alone 14, given a condition 5.
- [ ] **HBase** — in progress: Phase 1 stages 1–3 done for band A on 2026-12-07
      (112 case files, 103 positive / 9 negative); stage 4 starts no new cases from 2026-12-09 (owner; its last
      running orders finish, counts in FLOWCHART §5.1) and stage 5 done with the triage applied (2026-12-08).
      **Phase 2 prepared 2026-12-09 and wave 1 approved** (11 candidates: triage top 10 + OC-460 from stage-4 order
      56; `experiments/OOM-exp/hbase/`), run by a dedicated session with node priority (TODO O4, A5). Still the
      biggest risk; if HBase has no phase-2 true positive by 2027-01-05 it is framed as portability evidence (TODO O12).
      Wave 1 started 2026-12-09: 11 case files, all designs frozen (B1 OC-288, B2 OC-232, B3 OC-219, B4 OC-196, U5 OC-181, B6 OC-314, C7 OC-411, S8 OC-243, B9 OC-309, C10 OC-176, B11 OC-460); wave 1 finished 2026-12-09 and all its owner calls were ruled as recommended (15 duplicate
      candidates closed as covered by B3, S8, B4; confirm runs for B1 and B11 approved);
      **10 true positives** (B1, bypass: one stock-client Append of equal-column deltas on a ≈ 10 MiB cell kills the RS at 2 GiB
      and at the shipped default 30 GiB heap; B6, bypass: a header without VersionInfo skips the multi cap, RS killed at 2 GiB and
      at the default heap; B3, bypass: a client-named compressor makes the RS inflate a ≈ 2 MB request cell block to ≈ 2 GiB,
      charged at its compressed size, RS killed at 2 GiB by one request and at the default heap by 32; U5, unprotected configuration:
      a client that never reads its socket makes the RS keep every response, each pinning a 66,560-B buffer, watermarks ship off,
      RS killed at 2 GiB and at the default heap; B2, bypass: one forged ≈ 256 MiB `reportRSFatalError` is copied ≈ 8× on the
      HMaster heap, HMaster killed at 2 GiB, boundary 3–6 GiB, the default heap survives; B9, bypass: after the multi cap trips,
      every further action gets its own stringified refusal, RS killed at 2 GiB by one stock-client batch Get, boundary 4 GiB,
      GC service loss without OOM at the default heap; C7, convergence: the 1 GiB row-size limit is per call, never summed, so 2
      concurrent stock-client Gets of legal ≈ 1 GiB rows kill a 2 GiB RS and 30 the default heap; S8, combo: each written store
      pins an uncharged 2 MiB MSLAB chunk, one small Put per store kills a 2 GiB RS at ≈ 965 stores and the default heap at
      ≈ 15,076 stores; B4, bypass: repeated empty protobuf sub-messages expand 30× while the event loop parses a request
      param the call-queue cap never sees, one raw-RPC 128 MB `Mutate` kills a 2 GiB RS and a 2 GiB HMaster, RS boundary above 16 GiB,
      at the default heap no RS OOM, but the RS is lost 6/6 to GC thrash and a ZooKeeper-expiry abort, HMaster exit 1/3; B11, bypass: the RS heartbeat renders a running call's param as escaped text, 13.3× a binary Put and
      never counted, one stock-client 96 MiB put kills a 2 GiB RS, 4 concurrent 255 MiB puts the default heap once memstore and
      block cache are full (Mixed)); 1 retry (C10: Netty direct
      memory exhausted with the RS up, but another user unaffected, so ruling 1 not met); B1 3-a `new` (related only, HBASE-13073 Not A Problem the closest), 3-b alone ·
      unauthenticated network client [table writer]; B6 3-a `known-fixed (incomplete)` (HBASE-14946 exact: its cap exempts clients that do not report
      version ≥ 1.2, by design), 3-b alone · unauthenticated network client [table reader]; B3 3-b alone · unauthenticated network client
      [any authenticated principal, no grant], 3-a `new` (0 JIRA hits for a decompression bomb; the release note of
      HBASE-15212 says the request cap rejects "before allocating any resources"); U5 3-b alone · unauthenticated network client [no grant against
      the RegionServer carrying hbase:meta; table reader elsewhere], 3-a `known-fixed (incomplete)` (HBASE-27947 exact: its
      opt-in watermarks ship off and count Netty's pending bytes, not the held buffers); B2 3-b given HMaster heap ≤ 6 GiB · unauthenticated network client [any
      authenticated principal, no grant], 3-a `new` (related only, HBASE-19402 open: no sender check); B9 3-b given RegionServer heap ≤ 4 GiB · unauthenticated network client [any authenticated
      principal, no grant], RegionServer lost without OOM at the default heap, 3-a `known-open` (HBASE-17433 exact, open since 2017); C7 3-b alone · unauthenticated network client [table writer + reader], 3-a `known-wontfix / by design`
      (HBASE-26122 exact: an opt-in Get size limit was committed, reverted and closed in favour of the 1 GiB row cap); S8 3-b alone · unauthenticated network client [table creator], 3-a `known-wontfix / by design`
      (HBASE-21436 exact, closed unfixed; the reference guide warns of the OOME and says to disable MSLAB); B4 3-b given RegionServer heap ≤ 16 GiB · unauthenticated network client [any authenticated principal, no grant],
      RegionServer lost without OOM at the default heap, 3-a `known-fixed (incomplete)` (partial only: HBASE-5190's byte cap charges wire bytes after
      the parse; HBASE-3813 discussed sizing the parsed param and committed only a count limit; no issue on the ≈30× amplification); B11 3-b alone ·
      unauthenticated network client [table writer; table creator at the shipped heap], careless form one wide-row Put at ≤ 2 GiB, 3-a `known-open` (HBASE-30092 exact, Patch Available, the fix unmerged on every branch) (as of 2026-12-09, `paper/results.py`).
- [ ] **Portability-cost data** — HBase logged live
      (`experiments/capacity-enforcement-exp/hbase/portability-log.md`, from 2026-12-07);
      Hadoop reconstructed from git history on 2026-12-08
      (`experiments/capacity-enforcement-exp/hadoop/portability-log.md`; **tokens not
      recoverable**, times are commit times). Open: keep the HBase log through stage 4/5
      and Phase 2 (TODO A16); decide how the paper reports Hadoop's missing token figure (TODO O12).
- [ ] **CodeQL-preprocessing ablation** — show accuracy/cost with vs. without the
      CodeQL + preprocessing stage, so the method is more than "we used an AI."
      **Design frozen and pilot run 2026-12-08** (`paper/ablation-codeql/`): pilot on
      Hadoop nfs3 — a plain source-reading discovery agent (condition b) found 8/8
      capacity checks, the existing pipeline 3/8 (≤ 5/8 once completed); tokens per
      check found: b 266 k, discovery alone 26 k, pipeline ≥ 713 k (completed). One
      scope only, so rough; **risk to the "CodeQL saves cost" claim at subsystem
      scale**. Found a stage-1 blind spot: relocated Guava cache limits (Hadoop, HBase)
      are never matched. Full run ≈ 95 agents, 14 M tokens, 1.5–2 days. **Open: owner
      decisions D1–D8** (DESIGN.md §11), incl. framing if (b) wins. Full run: TODO A12; the relocation
      blind spot is quantified and stated before the deadline, fixed after it (TODO A13).
- [ ] **A local recall / ground-truth check** — pick one subsystem (e.g.
      memtable), enumerate its capacity checks by hand, and report a local recall
      so the paper can speak honestly about false negatives. (Full-codebase
      ground truth is not realistic; a scoped one is.) **First pass done 2026-12-08**
      (`paper/recall-memtable/`): Cassandra memtable + allocators, 30 files; reference
      set 32 checks (21 clear, 11 borderline) from two blind enumerations and a blind
      adjudication. Recall all/clear: stage 1 78 %/90 %, banded A–C 69 %/76 %, read at
      stage 3 56 %/71 % (lenient 72 %/81 %), stage 4 50 %/62 %, stage 5 47 %/57 %.
      Misses: 2 query gaps, 4 by query design (counted loops, null checks), band-D
      cut-off 3, extension band C not yet read 4. **Open: owner spot-check** of the
      borderline items (README there), which can change the denominator (TODO O11).
- [x] **Phase 1 stage-4 coverage number** (`paper/stage4-coverage.py`, 2026-12-08) —
      of the 52 Cassandra true positives, **49** came from a phase-1 case file with a
      stage-4 run (46 with every origin file run; in 47 the run was committed before
      the phase-2 case, 2 the same day) and **3** (U7, U8, U17) only from a stage-3
      estimate (`none`-type files awaiting the owner's stage-4 decision); Hadoop 13 of 13.
      Plain phase-1 coverage: Cassandra 301 / 344 case files, Hadoop 66 / 66, HBase 0 / 112.
      A phase-1 stage-4 run tests whether the constraint caps, not the OOM (origin run:
      caps 32, does not cap 12, both 4, unsettled 1 of the 49).
- [ ] **Upstream-report decision** (§5; TODO O1–O2, A3–A4).
- [ ] **Paper draft** — the Cassandra half can be drafted now; it need not wait
      for Hadoop/HBase (TODO O9, O10).

Pipeline review, simulated ATC review and merged remediation list (2026-12-08, English and Chinese):
[`pipeline-review-2026-12-08/`](pipeline-review-2026-12-08/README.en.md).

### A.7 Snapshot of current results (Cassandra, as of 2026-12-08)

**Source of the numbers in §3, §4, §7 and §7b:** run `paper/results.py` (add `--check` to list rows it cannot
classify). It computes them from `experiments/OOM-exp/<system>/cases/_INDEX.md`; any commit that changes a phase-2
result refreshes these sections from its output (rule in `experiments/CLAUDE.md`). Across systems, as of 2026-12-09:

| System | True positives | Convergence | Bypass | Unprotected accumulation | Combo | Unprotected configuration | 3-a checked | 3-a new | 3-b alone |
|---|---|---|---|---|---|---|---|---|---|
| Cassandra | 55 | 10 | 24 | 14 | 2 | 5 | 56 | 25 | 39 |
| Hadoop | 19 | 3 | 6 | 9 | 1 | 0 | 19 | 4 | 14 |
| HBase | 10 | 1 | 7 | 0 | 1 | 1 | 10 | 3 | 7 |

Mechanism class = the first class the index's Mechanism cell names (`combo` when it starts with it), so a mixed
case counts once, under its leading class.

From `experiments/OOM-exp/cassandra/cases/_INDEX.md` and the stage-3 READMEs:

- **55 true positives** (Phase 2 stage 2, V1–V7): 52 OOM · deployment (incl. U18, B30 and B31, 2026-12-08), 2 OOM · diagnostic (C1, B8), 1 service-loss gap · deployment; 4 false positives, 23 retries.
- **JIRA check (stage 3-a):** 56 checked (55 + R15-B). 25 **new** (no issue, no
  fix, no doc warning); 25 mentioned in JIRA (11 exact, 14 partial); 8
  fixed-but-incomplete in 5.0.9; 5 fixed-upstream-not-in-5.0.9; 5 documented-only.
- **Client-trigger check (stage 3-b):** 39/56 client-triggerable alone — 3 network peer (no credentials; U18, B30, B31), 4
  pre-auth, 6 login-no-grants, 19 data-role, 7 DDL-role; 16 given an outside
  condition; 1 not client-triggerable.

### A.7b Snapshot of current results (Hadoop, as of 2026-12-08)

From `experiments/OOM-exp/hadoop/cases/_INDEX.md` (Hadoop 3.4.2, shipped defaults, `simple` auth):

- **19 true positives** (Phase 2 stage 2, all `verified-OOM · deployment`):
  - **C1** (convergence) — NameNode IPC reader buffers × stalled connections: NameNode exits (k = 15 at 2 GiB, ≈ 206–209 at the default 30 GiB heap); unauthenticated client.
  - **U2** (unprotected accumulation) — per-handler audit `StringBuilder` after denied `concat`s: caught handler OOM, heap pinned for the NameNode's life; any user name.
  - **U3** (unprotected accumulation) — crafted AM token blob claiming a 2³¹−1-byte identifier: ResourceManager halts on the first submission at every heap.
  - **C5** (convergence) — DataNode `PacketReceiver` buffer per trickling write: caught xceiver OOM, DataNode up with buffers pinned.
  - **U6** (unprotected accumulation) — NameNode `responseQueue` × a client that never reads: OOM at ≈ 2,068 queued calls (2 GiB) … ≈ 31,320 (default heap); RPC service dead afterwards, NameNode exit in 2 of 4 2-GiB runs.
  - **U4** (unprotected accumulation) — `setAcl` entry names interned forever: caught handler OOM at 17 calls (2 GiB) … 278–307 (default heap); after a restart, edit replay restores the table and the next call kills the NameNode.
  - **B8** (bypass) — NodeManager shuffle `IndexCache` variant map-ID keys charged 24 B, holding 8,289 B: NodeManager exits at 1–3 GiB; boundary (3, 3.5] GiB, ≈ 3.65 GB pinned at larger heaps.
  - **C7** (convergence) — user xattrs outside every count and quota (≈ 527 KB per file): NameNode OOM at ≈ 3,420 files (2 GiB) … ≈ 46,514 (default heap); quotas and snapshots do not stop it.
  - **B9** (bypass) — a concat-built file of 2^20 blocks bypasses `max-blocks-per-file`; 10 whole-file callers ≈ 1.40 GB each: caught handler OOM at 2–16 GiB (NameNode exit in 1 of 3 2-GiB runs); no OOM at the default heap, boundary (16, 30] GiB.
  - **B10** (bypass) — shuffle index read into the heap before the cache-cap check, plus an `int` counter that wraps: caught OOM per fetch from 2 GiB to the default heap; one 2 GiB entry wraps the counter, eviction stops and the NodeManager exits at 4 GiB (3/3) and 8 GiB.
  - **S1** (combo: convergence + stack + bypass) — 10 handlers × `getBatchedListing` of 100 paths, each with its own `dfs.ls.limit` location budget, × a concat-built 49,152-block file: NameNode OOM (`GC overhead limit exceeded`, caught in handlers) at 453–557 s at the default 30 GiB heap (3/3), no call answered, no recovery; each layer removed (legal file, 1 path per call, 2 calls) gives no OOM (0/9; 2 calls narrowly, old generation 95–97 % after full GC); one location budget per call (I1) fixes it; any user name.
  - **U11** (unprotected accumulation) — a job submitter's kill messages of any length, kept twice per killed app (`RMAppImpl.diagnostics`, the final-saving event) until 1,000 newer apps complete: ResourceManager OOM on the dispatcher → exit 255 at k = 28 kills (2 GiB, 3/3) … 371–446 (default 30 GiB heap, 3/3); also via REST as the unauthenticated `dr.who` (22), the AM unregister path (OC-236) and 16 concurrent app-list calls over 1,000 kept apps (OC-237, halt 3/3); a 64 Ki-character cap (I1) fixes it.
  - **U12** (unprotected accumulation) — each queued app's whole AM launch context kept in `RMAppImpl.submissionContext` (16 MiB of local-resource entries on the wire ≈ 181.5 MB of heap): ResourceManager OOM at k = 8 queued apps (2 GiB, 3/3, caught) … 136–137 (default heap, 3/3; exit or wedged shutdown in 2 of 3); killed apps keep the payload too (YARN-65 incomplete, 3/3 at 2 GiB); the Router's 1 MB context check run in the RM (I1) fixes it.
  - **B30** (bypass) — S1's batched-listing layer alone, no concat: 10 `getBatchedListing` calls × 100 legal 10,000-block files, each path with its own `dfs.ls.limit` location budget (1,000,000 `LocatedBlock`s ≈ 1.37 GB per call): NameNode caught handler OOM at 8 GiB 3/3 (130–160 s, no call answered), also at 2/4/12/16 GiB (one exit at 16 GiB); no OOM at the default 30 GiB heap — boundary (12, 16] GiB for its own holder; one location budget per call fixes it; any user name.
  - **B13** (unprotected accumulation; its bypass part stays candidate) — one container of an ordinary job submitter fills its own log dir with empty `*stderr*`-named files and exits 1; the NodeManager lists them all and joins every name into the exit message before the 10,000-character diagnostics cap: NodeManager OOM at 800k files (2 GiB, 3/3; exit 255 in 2, caught with the container stuck in 1), 400k caught and 600k exit; pattern `stderr` (I3) fixes it; the kept-array bypass (cap counts 10,000, builder keeps 2D + 174 characters) is measured but its trim fix held in 2 of 3 runs.
  - **U31** (unprotected accumulation) — the IPC Responder keeps the whole response of each kept-open connection's last Responder-written call (`RpcCall.rv` on the write-selector key; a regression of HADOOP-8986 through HDFS-13665): `getBlockLocations` on a legal 10,000-block file from a slow-reading client, 7.28 MiB per connection: NameNode caught handler OOM at the default 30 GiB heap 3/3 at ≈ 3,210 connections, other users lose service; `rv = null` after the write fixes it; any user name. Found by S1's post-verdict diagnostic.
  - **U34** (unprotected accumulation) — an fsimage uploaded without credentials to the NameNode's `/imagetransfer` (storage info and txid leaked by a 403 and a 409) whose `SECRET_MANAGER` section declares 2³¹ − 1 keys: every later NameNode start fails with `Requested array size exceeds VM limit` and exit 1, 9/9 starts at 2 GiB and 9/9 at the default 30 GiB heap; validating counts on upload fixes it; 3-a known-open (partial HDFS-3346, owner 2026-12-08), 3-b given NameNode restart · unauthenticated client.
  - **B32** (bypass; was U32, renamed 2026-12-08) — raw TCP connections to the DataNode's port 9866 (no NameNode, no user, no SASL or block token before the parse) trickle never-finished op headers that the DataNode keeps whole: DataNode OOM at k = 15 connections (2 GiB, 3/3; block pool lost, other users' writes fail) … 183–185 (default 30 GiB heap, 3/3), no boundary below the default; a 64 KiB header-length cap fixes it; 3-a known-fixed (incomplete) (partial HDFS-10312, owner 2026-12-08), 3-b alone · unauthenticated client.
  - **B33** (bypass; was U33, renamed 2026-12-08) — U12's holder after completion: each killed or finished app keeps its whole AM launch context in the stale PB `proto` YARN-65's fix does not clear (≈ 181.6 MB per app; the 1,000-app cap counts apps, not bytes); one job submitter alone: ResourceManager OOM at k = 8 completed apps (2 GiB, 3/3, caught) … 137 (default 30 GiB heap, 3/3: two OOM exits, one ≈ 37-min full-GC service loss); rebuilding the proto at completion fixes it; 3-a known-fixed (incomplete) (exact YARN-65), 3-b alone · job submitter.
- **Mechanism coverage so far:** convergence 3, unprotected accumulation 9, bypass 6, combo 1.
- **Stage 3-a / 3-b** (all 19, as of 2026-12-08): 3-a **new 4** (U2, U3, U4, C5), known-open 5 (U6, B8, B10, U11, U34), known-fixed (incomplete) 10 (C1, C7, B9, S1, B30, U12, B13, U31 — a regression of HADOOP-8986, B32, B33); 3-b alone 14 (unauthenticated client 4: C1, C5, U11, B32; any user name 6: U2, U4, U6, C7, S1, U31; job submitter 4: U3, B10, U12, B33), given a condition 5 (B8, B9, B30, B13: heap boundary; U34: NameNode restart). Owner flags on 11 borderline labels in `OOM-exp/hadoop/stage3-jira-check/README.md`.
