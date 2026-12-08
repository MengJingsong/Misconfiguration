# Misconfiguration project: pipeline status, ideal framework and work plan

English | [中文](README.zh.md)

Author: Jingsong Meng · 2026-12-08

> Written on 2026-12-08 from a read-only review of the repo at commit `56edc48` and a discussion with Claude (the original is a Claude doc; this is a translation of [`README.zh.md`](README.zh.md)). Numbers come from `paper/PAPER-PLAN.md`, the experiment READMEs, `hbase/portability-log.md` and the ablation pilot report. **The review in section 7 is simulated by an AI; it is not a real review.**

## 1. Project and pipeline overview

The project uses a pipeline of AI agents with CodeQL preprocessing to find resource-exhaustion (OOM) defects in distributed data systems. Its core claim: documented capacity limits do not actually bound memory under shipped defaults. The method has two phases, one that finds constraints and one that drives nodes to OOM; the three target systems, Cassandra, Hadoop and HBase, share the same method.

The two phases:

1. **Phase 1 — `capacity-enforcement-exp`**: find every capacity constraint (configuration keys, hard-coded constants, type widths and so on), trace the code path through which it limits memory, and verify on real nodes whether memory use follows the constraint when it is changed. It is the source of candidates.
2. **Phase 2 — `OOM-exp`**: take the constraints Phase 1 found and test, under **default configuration**, whether a reachable workload can exhaust a shared memory budget, producing reproducible OOM evidence.

Progress of the three systems (as of 2026-12-08):

| System | Phase 1 | Phase 2 | Status |
| --- | --- | --- | --- |
| Cassandra | done; the anchor | 55 true positives | that half of the paper can be drafted now |
| Hadoop | stages 1-5 run for orders 1-65 | 19 true positives, all four mechanism classes | in progress |
| HBase (2.6.7) | band A done (112 cases); stage 4 run for orders 1-41; stage 5 done | not started | the biggest risk |

Target venue: ATC '27, paper **due 2027-01-19**; SOSP 2027 (around April) is the more realistic primary target in reserve. The paper's weight is about 70% on the findings and the mechanism taxonomy, 30% on a measurable AI pipeline (portability, CodeQL cost savings, the V1-V7 verification protocol).

## 2. capacity-enforcement-exp: current steps and results

This is Phase 1, a standardized five-stage pipeline numbered by strength of evidence rather than by order. One case completes Target 1 (what the constraint is) and Target 2 (how the code enforces it) together.

### The five stages

1. **Stage 1 — CodeQL structural preprocessing**: narrows more than ten thousand code locations to a candidate list by structure (no keyword list). It sees structure only and has a known blind spot: a comparison written as a ternary, an assignment, a `return` or a method argument is invisible to it.
2. **Stage 2 — AI banding (rows only, no source)**: puts each candidate in one of four bands, A to D, A being the most likely real capacity check. **It ranks and never removes**: a wrong rank costs a little reading, a wrong removal is permanent and invisible. Each batch is calibrated with fixed anchor rows.
3. **Stage 3 — AI deep read of the source**: reads candidates in band order, traces where the constraint comes from and the path of the verdict, applies the three rules and the three enforcement patterns, gives an **estimate** of positive / negative / undetermined, and writes a test design. There are two agents: autonomous (given the target only) and guided (the target plus human suggestions).
4. **Stage 4 — runs on real nodes**: audits and freezes the stage-3 design, runs a unit tier and a cluster tier on a real build or cluster, measures physical memory and gives a verdict. Compared with the stage-3 estimate this gives an **outcome class**: true/false positive/negative, or undetermined / weak. No human review at any step.
5. **Stage 5 — OOM clue find**: reads the case files and stage-4 results for clues that could lead to OOM and produces Phase 2's candidate list. It tests nothing itself.

### Results so far

- **Cassandra**: the memory effect of 52 cases was verified by stage 4; stage 4 covered the origin case files of 49 of the 52 true positives.
- **Hadoop**: Phase 1 stages 1-5 run for orders 1-65; nothing outside band A read yet.
- **HBase**: band A (orders 1-112) done, 112 cases (103 positive / 9 negative); stage 4 run for orders 1-41 (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3), orders 42-112 not run; stage 5 produced 459 candidates.
- **Portability**: both ports, to Hadoop and to HBase, **changed 0 lines of CodeQL query logic**; only the system-specific passages of the playbooks were rewritten. This is direct evidence for the "portable method" claim.
- **Local recall**: recall on Cassandra's memtable subsystem falls from 78% at stage 1 to 47% at stage 5, so each later stage loses more.

## 3. OOM-exp: current steps and results

This is Phase 2: one OOM agent role, four steps.

### The four steps

1. **Stage 1 — pick and design**: reads Phase 1's candidate list and the retry list, picks candidates and writes a case for each: the matching Phase 1 case, a frozen design that should lead to OOM, and a conclusion left `pending`.
2. **Stage 2 — verify**: a fresh session follows the frozen design on real nodes and gives a verdict: **true positive** (leads to OOM, V1-V7 met), **false positive**, or **retry**.
3. **Stage 3-a — JIRA check**: checks each true positive against Apache JIRA (read only): match level, issue state, whether a fix is in the pinned version, whether the docs already warn. A case with no related issue, fix or documentation warning is labelled **new**.
4. **Stage 3-b — client trigger check**: checks against a client threat model the lowest privilege that triggers it (pre-auth / data role / DDL role / admin), conditions outside the client's control, and the effect on other users.

### Verification rule V1-V7

A case is *verified* only when all seven hold under one fixed condition: V1 at least 3 reproductions, V2 at least 3 matched controls, V3 physical memory measured independently of the control's counter, V4 a causal intervention removes the failure, V5 the first error and a heap snapshot are kept, V6 every constraint involved is at its default, V7 the memory budget is one a deployment could run (at least 512 MiB, 2 GiB ideal). "Default constraints only" is a scope rule: a failure that needs a changed constraint is a false positive.

### Results so far (as of 2026-12-08)

| System | True positives | Convergence | Bypass | Unprotected accumulation | Combo | Unprotected configuration |
| --- | --- | --- | --- | --- | --- | --- |
| Cassandra | 55 | 10 | 24 | 14 | 2 | 5 |
| Hadoop | 19 | 3 | 6 | 9 | 1 | 0 |
| HBase | — | — | — | — | — | — |

- Of Cassandra's 55, stage 3-a labels **25 as new** (no issue, no fix, no documentation warning); of Hadoop's 19, **4 are new**. These 29 are the paper's central selling point.
- Hadoop already covers all four mechanism classes (its first combo is S1), so the taxonomy is general, not a Cassandra artifact.
- **Whether to report upstream is undecided** (owner, 2026-11-17): JIRA is read only and nothing is posted. This decides whether the new cases can get developer confirmation, and whether a venue that requires responsible disclosure, such as USENIX Security, is open.

## 4. The ideal pipeline

The ideal framework does not start over; it adds three kinds of change to the current five stages. The figure shows the ideal Phase 1 data flow with the triage layer added (the highlighted box is the new step; the others are current stages).

```mermaid
flowchart LR
  n1["① Discover<br/>CodeQL ∪ direct source reading"] --> n2["② Band<br/>A–D, rank only"] --> n3["③ Triage + dedup<br/>new | local context"]
  n3 --> n4["④ Deep read<br/>one representative per constraint"] --> n5["⑤ Run and verify<br/>shared measurement | frozen scripts"] --> n6["⑥ OOM clues<br/>→ Phase 2"]
  classDef added fill:#e6f1fb,stroke:#378add,stroke-width:2px
  class n3 added
```

1. **Discovery**: take the union of stage 1's CodeQL output and a per-subsystem direct reading of the source, covering CodeQL's blind spot for relocated libraries (Guava, Netty); both sources feed stage 2.
2. **Triage and dedup (new, between stage 2 and stage 3)**: give each unit one cheap structured triage call on a local context extracted by CodeQL; it ranks and never removes (keeping stage 2's rule), and it merges units that point at the same check, keyed by constraint × method. Only the representatives go to the stage-3 deep read.
3. **Verification**: stage-4 measurement uses one shared library per system; analysis scripts are frozen and hashed with the design and tested on known answers before the run; the chain, which has no human review, gets a human spot audit and a few independent re-runs.

In one line: more complete discovery (union plus the blind-spot fix), cheaper deep reading (triage plus dedup), firmer conclusions (shared measurement, frozen scripts, independent checks).

## 5. What can still change before the deadline

About six weeks remain before the ATC deadline (2027-01-19). The table is ordered by whether a change affects reviewers' trust and whether it affects current progress. The first three protect trust; item 7 protects progress.

| # | Change | Why | Cost | Do before the deadline? |
| --- | --- | --- | --- | --- |
| 1 | Human spot audit + independent re-runs | No human reviews any step; reviewers will ask who checked the AI's conclusions | about half a day (rough estimate) | yes |
| 2 | Second check of the 29 "new" labels | The paper's central selling point; one wrong label damages the rest | 29 searches, small | yes |
| 3 | Freeze analysis scripts with the design | In HBase stage 4 at least 5 cases changed a script after the freeze, 2 of them after seeing the readings | a few minutes per case | yes |
| 4 | Dedup before stage 3 | Several units point at the same check; repeated deep reads and runs waste tokens and node time | one script and a light prompt | yes (helps the remaining HBase cases) |
| 5 | Add direct source reading as a discovery source + fix the CodeQL blind spot | In the pilot CodeQL could not see 3 items; Guava/Netty relocation hides whole classes of library calls | about 36k tokens per kLOC for the reading | **fix after the ablation run** |
| 6 | Reframe CodeQL in the paper | The pilot numbers point the other way; "saves tokens" does not hold at subsystem scale | wording only | yes |
| 7 | Shared measurement library | 7 of HBase's 41 stage-4 cases are unsettled, almost all from instrument problems | half a day to a day | **yes; the most useful for current progress** |

The merged list, with the matching review comments and severity, is in section 7.

Two clarifications:

- **The real risk from analysis scripts is not in those 5 cases.** All 5 were scripts that wrongly said "fail", which is why they were found. A script that wrongly says "pass" is never checked; that asymmetry is the problem.
- **These are Phase 1 verdicts (whether a constraint caps memory). They affect Phase 1's accuracy numbers, not the 74 OOMs directly.** Whether Phase 2's analysis scripts have the same problem has not been checked.

## 6. Recommended work plan

Rule: exploratory heavy work stays on the Claude Code subscription; well-scoped, scriptable evaluations and comparisons use the API credit (the Ultra plan includes $200 a month, which must be claimed first).

### Batch 1: this week, no nodes needed

1. **Shared measurement library** (change 7). One small library per system: a TLAB-independent live-heap reading, a direct-memory reading, a wait-for-ready, a leftover-process check and a JMX read that bypasses caching. Validate it on known answers first. It lowers the retry rate of HBase's remaining 71 cases directly.
2. **Triage-layer pilot** (change 4 and the first half of 5, on the API credit). On the ablation pilot scope (165 units), try a light triage: CodeQL extracts the context of the check's method and its operand declarations, and one call returns a structured judgement. Two things to check: whether the 5 reachable checks all rank near the top, and how far the number sent to deep reading falls from 24. About $4.

### Batch 2: firming up trust before the deadline

3. **Second check of the 29 "new" labels** (change 2). A fresh session re-checks each without seeing the first verdict; you rule on any disagreement.
4. **Human spot audit** (change 1). Sample about 10 of the 74 true positives by system and mechanism class; you or the advisor check the logs cited in V1-V7, the stack of the first error and the configuration diff; then sample 3-5 for a fresh session to re-run from the commands alone.
5. **Freeze analysis scripts** (change 3). Hash each script with its design and test it before the run on three hand-built inputs with known answers; for the cases already changed, a fresh session re-derives the verdict from the raw files.

### Batch 3: the ablation run and wrap-up

6. **Ablation full run.** Whether it runs on the API credit depends on Batch 1's cost calibration; if it does, submit a small batch first and watch the balance before scaling up. If the frozen design is to stay untouched, this step stays on the subscription.
7. **Fix the CodeQL relocation blind spot after the run** (second half of change 5), and report this fixed blind spot honestly in the paper.

### Division of work

| Step | Subscription / API | What Claude can do |
| --- | --- | --- |
| Claim the credit, create an API key | — | you do it; do not send the key |
| Shared measurement library | subscription | write the library and known-answer tests on a new branch |
| Triage-layer pilot | API | write the context-extraction query and the prompt, run them on the pilot scope |
| Second check of "new", re-deriving script verdicts | API or subscription | start fresh sessions and summarize the results |
| Human audit | — | list the cases and the check steps; you and the advisor carry it out |

The recommended next step is the **shared measurement library**: it helps the HBase stage 4 now in progress and does not wait on the credit.

## 7. Simulated ATC review and remediation list

From the point of view of a fairly strict ATC reviewer, the score is **weak reject**: the findings have value, but realism, developer confirmation and independence of the evaluation fall short, and the method contribution conflicts with the ablation data. Three serious flaws (W3, W1, W2) decide acceptance.

> **Three serious flaws**: **W3** no developer confirmation; **W1** no results at the default heap; **W2** a weak threat model (every Hadoop case judged under `simple` authentication). Closing them in six weeks is hard, which is the main reason SOSP 2027 is more realistic.

### Review comments (major weaknesses)

1. **W1 [serious] "Default configuration" is qualified**: constraints are at defaults, but most budgets are 2 GiB. Hadoop's default heap is about 30 GiB; C1 needs about 200 connections at the default heap, and B9 and B30 do not OOM at it; production NameNodes often run heaps of tens of GB.
2. **W2 [serious] Weak threat model**: all 19 Hadoop cases are judged under `simple` authentication and all are labelled malicious; Hadoop's documentation states that simple mode provides no security. Which still hold with Kerberos on is unknown.
3. **W3 [serious] No developer confirmation of the "new" findings**: the 29 new cases rest on an AI's JIRA search alone and none was reported, so a real defect cannot be told from "by design". The most likely ground for a reject.
4. **W4 The case count may be inflated by variants**: B30/B31/U18 all use a forged internode peer; U12 and B33 are two states of one holder; S1 and B30 share the batched-listing layer.
5. **W5 Severity is not quantified**: no trigger cost per case (connections, bytes, time) and no required privilege.
6. **W6 One model judges everything**: design, run, verdict, JIRA match, mechanism class and the ablation reference set are all done by AI; many outcomes depend on owner calls, with the author as judge.
7. **W7 The method contribution is not shown**: in the ablation pilot, direct source reading had higher recall and lower cost per item; Hadoop has no token data; recall is estimated for one subsystem only.
8. **W8 The third system is unfinished**: HBase has no Phase 2, so generality rests on two systems.
9. **W9 No systematic comparison with prior work**: resource-leak detection, DoS analysis, misconfiguration studies.

### Merged remediation list

This table merges the seven changes of section 5 with the new items the review raises, each with its matching comment. "Change n" is the number in section 5's table.

| # | Remediation | Review comment | Severity | Feasible before the deadline |
| --- | --- | --- | --- | --- |
| 1 | Report the most severe cases upstream for developer confirmation; add an ethics and disclosure section | W3 | serious | partly: confirmation takes time, but reporting can start now |
| 2 | Report results at both the shipped default heap and 2 GiB in the main table; group cases that hold only under a tightened budget separately | W1 | serious | yes, needs node time |
| 3 | Re-run representative Hadoop cases with Kerberos, SASL and block tokens on; find production incidents or user reports as support | W2 | serious | partly |
| 4 | Independent second check of the 29 "new" labels (change 2) | W3 | important | yes |
| 5 | Report the case count deduplicated by root cause, variants in an appendix | W4 | important | yes |
| 6 | Add three columns per case: trigger cost, lowest privilege, OOM at the default heap or not | W5, W1 | important | yes |
| 7 | Human spot audit of about 10 + independent re-runs of 3-5 (change 1) | W6 | important | yes |
| 8 | Freeze analysis scripts with the design and test them on known answers (change 3) | W6 | important | yes |
| 9 | Record the strict literal outcome of every owner call and report strict and lenient counts; have two independent sessions label mechanism class, client type and JIRA match, and report agreement | W6 | important | yes |
| 10 | Reframe CodeQL as "an enumerable search space" and report the ablation honestly (change 6); fix the relocation blind spot after the ablation (change 5) | W7 | important | yes; the blind spot after the ablation |
| 11 | Add a systematic comparison with related work | W9 | important | yes |
| 12 | If HBase Phase 2 cannot be done in time, present HBase as portability evidence | W8 | minor | yes |
| 13 | Triage layer and dedup before stage 3 (change 4) | W7 | minor | yes |
| 14 | Shared measurement library (change 7), supporting the extra experiments of items 2 and 3 | W1, W2 | minor | yes; do it first |

Suggested order: item 14 first (it supports the extra experiments), item 1 as early as possible (waiting for confirmation takes longest), then items 2 and 3 on the nodes.
