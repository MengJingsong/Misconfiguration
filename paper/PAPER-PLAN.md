# Paper Plan — Throttling / Misconfiguration

Living planning doc for the research paper built on this repo. It records the
target venues, the case-count goals, what is still missing before the paper is
complete, and the framing decisions reached so far, so that experiments can be
designed against a clear target. Dates and counts here are a snapshot — update
them as the work moves.

**Last updated:** 2026-12-08 (HBase phase-1 status, portability logs, stage-4 coverage from `paper/stage4-coverage.py`; result numbers from `paper/results.py`) · **Owner:** Jingsong Meng (OSU)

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

**Decision (owner, 2026-12-07): target ATC '27 (paper due Jan 19, 2027) for now**, as the best fit for this
research. SOSP 2027 stays the fallback if ATC slips.

**Reading of the field (before the decision):** the January dates (ISSTA, ATC, USENIX Security) are
~6 weeks out with Hadoop at 10 true positives (8 still without the 3-a/3-b checks, no combo yet) and HBase
not started — a hard sprint.
**SOSP 2027 (≈April) is the more realistic primary target**: best venue fit, and
it buys the ~3 months needed to do the other two systems properly. Treat a
January submission as a stretch goal, not the plan. Either way, two systems done
solidly beats three done thinly.

---

## 3. Case-count goals

| System | Status | Target for submission |
|---|---|---|
| **Cassandra** | **55 true positives** (Phase 2 stage 2, V1–V7; U18, B30 and B31 added 2026-12-08: forged internode peer, no credentials), broad subsystem coverage | Done; this is the anchor. |
| **Hadoop** | Phase 1 stages 1–5 run for Jingsong's orders 1–65; **Phase 2 started 2026-12-03: 19 true positives** (C1, U2, U3, C5, U6, U4, B8, C7, B9, B10, S1 combo, U11, U12, B30, B13, U31, U34, B32, B33) — see §7 | ~10–15 real, run-confirmed true positives; a few genuinely new. |
| **HBase** | **Phase 1 started 2026-12-07** (HBase 2.6.7): stages 1–2 done (10,441 units; band A 130), stage 3 done for band A — **112 case files, 103 positive / 9 negative** (orders 1–112); stage 4 orders 1–41 run 2026-12-07/08 on `pc75`, `pc99`, `pc72` (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3; orders 42–112 not run); stage 5 (clue find over the 112 files) done 2026-12-08: 459 candidates (`hbase:OC-1..459`), triage applied after the owner rulings of 2026-12-08 (256 open in 30 holders, 203 skipped); Phase 2 not started | ~10–15 real, run-confirmed true positives; a few genuinely new. |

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

## 4. What's still missing before the paper is complete

- [ ] **Hadoop OOM experiments** (Phase 2) — in progress: 19 true positives (as of 2026-12-08),
      all four mechanism classes covered (first combo: S1); stage 3-a/3-b done for all 19 (as of 2026-12-08): 3-a new 4, known-open 5, known-fixed (incomplete) 10 (incl. U31, a regression of HADOOP-8986); 3-b alone 14, given a condition 5.
- [ ] **HBase** — in progress: Phase 1 stages 1–3 done for band A on 2026-12-07
      (112 case files, 103 positive / 9 negative); stage 4 orders 1–41 done (2026-12-08; 42–112 not run)
      and stage 5 done with the triage applied (2026-12-08); then Phase 2. Still the biggest risk.
- [ ] **Portability-cost data** — HBase logged live
      (`experiments/capacity-enforcement-exp/hbase/portability-log.md`, from 2026-12-07);
      Hadoop reconstructed from git history on 2026-12-08
      (`experiments/capacity-enforcement-exp/hadoop/portability-log.md`; **tokens not
      recoverable**, times are commit times). Open: keep the HBase log through stage 4/5
      and Phase 2; decide how the paper reports Hadoop's missing token figure.
- [ ] **CodeQL-preprocessing ablation** — show accuracy/cost with vs. without the
      CodeQL + preprocessing stage, so the method is more than "we used an AI."
      **Design frozen and pilot run 2026-12-08** (`paper/ablation-codeql/`): pilot on
      Hadoop nfs3 — a plain source-reading discovery agent (condition b) found 8/8
      capacity checks, the existing pipeline 3/8 (≤ 5/8 once completed); tokens per
      check found: b 266 k, discovery alone 26 k, pipeline ≥ 713 k (completed). One
      scope only, so rough; **risk to the "CodeQL saves cost" claim at subsystem
      scale**. Found a stage-1 blind spot: relocated Guava cache limits (Hadoop, HBase)
      are never matched. Full run ≈ 95 agents, 14 M tokens, 1.5–2 days. **Open: owner
      decisions D1–D8** (DESIGN.md §11), incl. framing if (b) wins.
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
      borderline items (README there), which can change the denominator.
- [x] **Phase 1 stage-4 coverage number** (`paper/stage4-coverage.py`, 2026-12-08) —
      of the 52 Cassandra true positives, **49** came from a phase-1 case file with a
      stage-4 run (46 with every origin file run; in 47 the run was committed before
      the phase-2 case, 2 the same day) and **3** (U7, U8, U17) only from a stage-3
      estimate (`none`-type files awaiting the owner's stage-4 decision); Hadoop 13 of 13.
      Plain phase-1 coverage: Cassandra 301 / 344 case files, Hadoop 66 / 66, HBase 0 / 112.
      A phase-1 stage-4 run tests whether the constraint caps, not the OOM (origin run:
      caps 32, does not cap 12, both 4, unsettled 1 of the 49).
- [ ] **Upstream-report decision** (§5) — gates the Security-venue disclosure story.
- [ ] **Paper draft** — the Cassandra half can be drafted now; it need not wait
      for Hadoop/HBase.

Pipeline review, simulated ATC review and merged remediation list (2026-12-08, English and Chinese):
[`pipeline-review-2026-12-08/`](pipeline-review-2026-12-08/README.en.md).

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

### 6.0 Innovation split — what to lead with (for an ATC-style empirical paper)

For an empirical systems paper, reviewers judge **what new, verified facts about
real systems you found**, not which tool found them. Budget the novelty
accordingly, and write the intro in this order:

- **Core contribution (~70%) = the findings + the taxonomy.** The general
  phenomenon — "documented capacity limits do not actually bound memory under
  shipped defaults" — plus the run-confirmed OOMs (Cassandra 52, Hadoop growing;
  24 new and 4 pre-auth-triggerable on Cassandra), **and** the convergence /
  bypass / unprotected-accumulation / combo **mechanism taxonomy** if it holds
  across all three systems. This is the headline and the reason to accept.
- **Supporting contribution (~30%) = the AI pipeline, only when made
  measurable.** "We used AI agents" is not novel on its own by 2027. The pipeline
  earns credit through three *measured* claims: (1) **portability** — one agent
  design carried across three systems, proven with migration-cost numbers
  (§3); (2) **CodeQL preprocessing + banding** — token/search-space reduction,
  proven by ablation (§4); (3) **the V1–V7 verification protocol** — the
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
  with the owner-accepted corrections. Rulings of 2026-12-08 (HBase phase-1 stage 4):
  orders 43, 44, 46, 50 accepted (43, 44, 46: weak true positive strict, true
  positive lenient; 50: true positive in both, no band changed); orders 42 and 45
  not accepted as deciding evidence: the affected tiers are re-run with the
  corrected design as attempt 2, so their class comes from new readings.

---

## 7. Snapshot of current results (Cassandra, as of 2026-12-08)

**Source of the numbers in §3, §4, §7 and §7b:** run `paper/results.py` (add `--check` to list rows it cannot
classify). It computes them from `experiments/OOM-exp/<system>/cases/_INDEX.md`; any commit that changes a phase-2
result refreshes these sections from its output (rule in `experiments/CLAUDE.md`). Across systems, as of 2026-12-08:

| System | True positives | Convergence | Bypass | Unprotected accumulation | Combo | Unprotected configuration | 3-a checked | 3-a new | 3-b alone |
|---|---|---|---|---|---|---|---|---|---|
| Cassandra | 55 | 10 | 24 | 14 | 2 | 5 | 56 | 25 | 39 |
| Hadoop | 19 | 3 | 6 | 9 | 1 | 0 | 19 | 4 | 14 |
| HBase | – | – | – | – | – | – | – | – | – |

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

## 7b. Snapshot of current results (Hadoop, as of 2026-12-08)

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
