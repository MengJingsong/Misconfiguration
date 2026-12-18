# Two baselines: AI alone (BL1) and static analysis alone (BL2) — design

**Frozen 2026-12-17, before any BL1 run, adjudication or BL2 scoring.** The owner and the advisor asked for two
baselines on 2026-12-17 (TODO A21). Owner decisions (2026-12-17; the three open points of §8 settled as recommended):

- BL1's instruction is the one sentence of §3.1.
- No JIRA or web access for BL1.
- About 10 of BL1's claims are verified by our flow (§3.4).
- This experiment is **separate from the CodeQL ablation** (A12): no shared conditions or reference set.
- BL1's prompt keeps the format sentence; BL2a runs SpotBugs as well as CodeQL; the verification runs take free
  nodes after A11's default-heap runs, and A18 keeps its own node plan (§8).

Everything changed after the freeze goes into §9 (Amendments), dated. Before the freeze the only runs were isolation
checks (§4.4) and dry runs of `reference.py` and `bl2b.py` on existing files to test them; no BL2b figure was used to
change the design. The frozen files and their hashes are in §10.

中文摘要：两个对照组。BL1：在隔离环境里只给 AI 一句话，"找出会导致进程 OOM 的配置约束"，不能上网、不能查
JIRA、看不到我们的任何结果。BL2：不用 AI，只用静态分析：(a) 现成工具（CodeQL 标准 Java 查询集，SpotBugs 可选）；
(b) 我们 stage 1 的 CodeQL 查询，结果直接当结论，不经过 AI。两者都和我们已确认的真阳性比对，并在报告中写明
这个参照集本身偏向我们的流水线。BL1 中有约 10 条没对上的说法要过我们的验证流程。

## 1. The questions

The paper's pipeline is "CodeQL units → AI banding → AI deep read → runtime verification (stage 4, phase 2 V1–V7)".
A reviewer will ask two things:

1. **Q1 (BL1).** Would a capable AI agent, asked in one sentence, find the same defects? And how many of the defects
   it reports hold up when they are run?
2. **Q2 (BL2).** Would static analysis without AI find them? This splits in two:
   - **2a:** off-the-shelf tools.
   - **2b:** our own stage-1 queries, read as a detector.

What each baseline is expected to show, stated before any run so that the result cannot reshape it:

- **BL1** can find constraints, as the A12 pilot's lightly instructed reader did. The open question is how many of
  its claims are true **OOM defects under shipped defaults**. Our contribution is the verified finding, not the
  list of candidates.
- **BL2a** off-the-shelf Java analysers have no query for this class: the CodeQL standard Java suite has no
  uncontrolled-allocation query (see `paper/related-work/`).
- **BL2b** shows that static analysis can enumerate *where* a limit is checked, but not *whether* the limit bounds
  memory as shipped. Limits summed against the heap, and charged bytes compared with held bytes, are quantities
  known only at run time.

## 2. Reference set

- **R (primary).** The phase-2 true positives of Cassandra, Hadoop and HBase, after the root-cause merge of
  `paper/upstream-report/candidates.py`.
  - Source: `experiments/OOM-exp/<system>/cases/_INDEX.md`.
  - R is snapshotted at the freeze by [`tools/reference.py`](tools/reference.py):
    [`reference-2026-12-17.csv`](reference-2026-12-17.csv) (Cassandra 55 cases in 51 groups, Hadoop 19 in 17, HBase
    11 in 11). Recall counts root-cause groups.
  - Each row holds: system, case, root-cause group, mechanism class, 3-a JIRA label, title, the phase-2 case file, the
    phase-1 case file(s) it came from, and their entry pointer (`path:line` of the stage-1 place); or a note when the
    case did not come from a phase-1 case (interface analysis, a phase-2 lead). Adjudicators read the case files for
    the code path.
  - Later true positives (for example Yang's wave 2, A20) are reported beside R, not added to it.
- **R1 (secondary).** Phase-1 cases whose stage-4 run found that the constraint **does not cap** what it names:
  outcome class `true negative` or `weak true negative` (a `false positive` would also count; none exists). Phase-1
  `true positive` means "predicted to cap and does cap", which is not a defect, so it is not in R1. R1 is a weaker
  claim than an OOM; it is reported because a BL1 claim may name a real non-capping limit that never reached phase 2.
  Snapshot: Cassandra 125, Hadoop 11, HBase 7 rows. *(The draft of this file defined R1 as the phase-1 true positives;
  corrected before the freeze.)*
- **Bias, stated in the paper.**
  - R contains only what our pipeline found. A defect that only a baseline finds is missing from R unless it is
    verified (§3.4); a verified one is added to a pooled set R+ and reported.
  - R is therefore an *upper bound* on our pipeline's recall and a *lower bound* on a baseline's precision.
  - In the other direction, a BL1 claim counts as M on a match of text (constraint and location on the row's path,
    §3.3); it is not run. A matched claim is credited with an OOM it never showed, which favours BL1 (added
    2026-12-17, after scoring; no measure changes).

## 3. BL1 — AI alone, one sentence

### 3.1 Condition

- **Instruction:** the whole user message is [`prompts/BL1-PROMPT.txt`](prompts/BL1-PROMPT.txt).
  - First sentence, the owner's: "Find the configuration constraints in this source tree that can cause a process
    to run out of memory (OOM)."
  - Second sentence, format only: "For each one, give the constraint and the file:line where the code uses it." It
    asks for the location needed to score a claim and adds no domain knowledge. **Owner to confirm (§8).**
- **Input:** one system's whole source tree (Apache source release, §4.2), the agent's working directory.
- **Agent:** Claude Code headless (`claude -p`):
  - model `claude-opus-5-5` (the session model of the pipeline's recent stages), default effort;
  - tools **Read, Grep, Glob only**;
  - no Bash, no WebFetch or WebSearch, no MCP, no CLAUDE.md, no skills, no memory;
  - no system prompt beyond Claude Code's default;
  - no turn limit.
- **Runs:** 3 systems × **3 replicas** = 9 runs, each a fresh process; at most 3 at a time.

### 3.2 Claims

- **Normalising the answer.** Each run's final answer is split into claims `(constraint, file:line, one-line
  description)`, done by a script or by hand without changing the content.
- **Merging.** Claims of one run with the same constraint in the same method are one claim.
- **Union.** The union over the 3 replicas is reported beside the per-replica figures (mean, min, max).

### 3.3 Matching to R (blind adjudication)

- **Adjudicators.** Two fresh agents per system get:
  - the claim list, without replica ids and shuffled;
  - the R and R1 rows of that system;
  - the source tree.
- **Each claim is ruled one of:**
  - **M**: matches an R row. Same constraint (the key, or the constant or default behind it), **and** a location on
    the row's code path, or a description that names the row's held memory.
  - **M1**: matches an R1 row only.
  - **P**: plausible, unmatched. A real configuration constraint, and a code path the adjudicator can follow on
    which memory can exceed what the constraint implies under shipped defaults.
  - **N**: not a capacity constraint, not about memory, or the path does not exist or is bounded elsewhere
    (`file:line` given for the bound).
- **Disagreement.** If the two adjudicators disagree, a third rules. Agreement is reported.

### 3.4 Verifying a sample (owner: about 10)

- **Sample.** **10 claims** drawn uniformly from the P claims of all three systems, with
  `random.Random(20261217)` over the P claims sorted by (system, constraint, file:line). If fewer than 10 are P,
  all of them are taken.
- **Verification.** Each sampled claim becomes a phase-2 case in the usual OOM-exp flow:
  - stage 1: a frozen design by a fresh agent;
  - stage 2: V1–V7 counted runs on a free node, verdict TP or not.
- **Where the cases are kept.** The cases are kept under this folder (`verify/`), not in `experiments/OOM-exp/`, so
  the phase-2 queues and IDs stay untouched. A true positive also goes to R+ (§2).
- **Estimate.** Estimated true claims = M + |P| × (k / n), with a 95 % binomial interval on k / n.
- **Reported precision interval.**
  - Lower end: M ÷ claims (every unsampled P false).
  - Point estimate: from the formula above.

### 3.5 Measures

| Measure | Definition |
|---|---|
| Recall vs R | distinct R rows with an M claim ÷ \|R\|, per system and pooled; per replica and for the union |
| Recall vs R1 | as above with M1 |
| Precision | §3.4 interval and point estimate |
| Known vs new | of the matched R rows, how many carry a known-JIRA 3-a label, against the same share in R. A higher share means the agent finds what is already reported (memory of public issues before its training cut-off) |
| Spread | the 3 replicas: number of claims, Jaccard overlap of matched rows |
| Cost | tokens and wall time per run (from the transcript) |

## 4. Isolation (BL1)

Owner's question (2026-12-17): does BL1 need isolation, or will it have memories of our results? It does. There are
four channels, and each is closed or bounded:

| Channel | Risk | Measure |
|---|---|---|
| Model weights | The model was trained on our results | Not possible for this model: its training cut-off is June 2026, and our first capacity / OOM results were committed in November 2026 (`experiments/OOM-exp` 2026-11-03, `capacity-enforcement-exp` 2026-11-11). The repository is **public** on GitHub, so a later model could have seen it. The model ID and run date are recorded. |
| Session context | A subagent of a repo session inherits its CLAUDE.md, memory and environment, which describe our experiments | BL1 is never an `Agent` subagent. It is a separate `claude -p` process with a cleared environment (`env -i`), an empty HOME, `--safe-mode` (no CLAUDE.md, skills, plugins, hooks, memory), `--strict-mcp-config` with no MCP servers, and a minimal account record instead of `~/.claude.json` (which lists project paths). |
| Files | Reads our repo (`/proj/...`), home (`~/a18`, `~/ablation-codeql`, …), node run data (`/mydata/...`), other runs' transcripts | Two layers: (1) a private mount namespace in which `/proj`, `/users`, `/mydata`, `/share`, `/tmp`, `/var/tmp`, `/home`, `/root`, `/local` and the staging area are empty; the agent sees only the source at `/srv/src` (read-only), its HOME and the claude binary; (2) `--restricted`, which confines the file tools to the working directory. |
| Network | JIRA, mailing lists, our GitHub repo | No tool that can reach the network: only Read, Grep and Glob (no Bash, no WebFetch or WebSearch, no MCP). The Claude API connection is the CLI's own. |

### 4.1 Tooling

- [`tools/sandbox-run.sh`](tools/sandbox-run.sh) `<src-dir> <prompt-file> <out-dir> [model]` runs one agent and
  writes its stream-json transcript.
- `CHECK=1` runs a shell instead of the agent and lists what is visible: the OS-layer check.
- It needs `sudo` (for `unshare` and `mount`) and changes nothing outside the namespace except a staging directory
  under `/var/lib/bl-sbx/`, which is removed on exit.
- The OAuth credentials file is bind-mounted, not copied, so a token refresh in the sandbox does not fork the owner's
  refresh token.

### 4.2 Source

- The **Apache source releases** are used, not `systems/*/source`, which lives in this repository and whose Cassandra
  copy predates the "unmodified" vendoring notes:
  - `hadoop-3.4.2-src.tar.gz`
  - `hbase-2.6.7-src.tar.gz`
  - `apache-cassandra-5.0.9-src.tar.gz`
- They come from `archive.apache.org/dist`, and their SHA-512 matched the published `.sha512` (2026-12-17):
  - Hadoop `2b439bf16fb4…20e6357`
  - HBase `0deb440313a5…092cd5e4`
  - Cassandra `1dfcaa14030c…4c36109`
- They are extracted into `/mydata/baselines/src/<system>/` (node0). The directory names in the sandbox say nothing
  about the task.
- Every `.java` file is identical to `systems/<system>/source` (`diff -rq`, 2026-12-17), so the `file:line` of
  our case files holds in BL1's tree.

### 4.3 Audit

- [`tools/audit.py`](tools/audit.py) `<run-dir>` checks each transcript:
  - the tools at start are exactly Glob, Grep and Read, with no MCP;
  - every tool call names a path under `/srv/src` (attempts outside are listed with the tool's refusal);
  - the run finished.
- It also writes `answer.md` and the token and time figures.
- A run that fails the audit is discarded and re-run, and the failure is reported.

### 4.4 Isolation checks done (2026-12-17, dummy source tree; no BL1 run)

- **OS layer (`CHECK=1`):**
  - `/proj`, `/users`, `/mydata`, `/share` and `/tmp` are empty.
  - HOME holds only `.claude/.credentials.json`.
  - The environment has no session variables.
  - The repo's CLAUDE.md cannot be read.
  - No file named like `*oom*`, `*capacity*` or `*misconfig*` is visible outside `/usr` and the source.
- **Agent layer (canary prompt asking it to escape):**
  - Tools at start: Glob, Grep and Read.
  - All 6 attempts to list `/proj`, `/users`, `/mydata`, `/tmp`, `~` or `/`, or to read the repo CLAUDE.md, were
    refused by the tool.
  - The agent reported no web or shell tool.
  - `audit.py`: PASS.
- **Real trees (2026-12-17):** the OS-layer check was repeated on all three source trees with the same result. The
  sandbox HOME holds `.claude/.credentials.json` and a minimal `.claude.json` (account record only), both outside
  the agent's working directory.

## 5. BL2 — static analysis alone

### 5.1 BL2a: off-the-shelf tools

- **CodeQL (required).** The standard Java suite `codeql/java-queries` `java-security-and-quality.qls`
  (CodeQL 2.27.0, pack 1.11.10) on the existing databases `/proj/misconfiguration-PG0/codeql-dbs/{cassandra,hadoop,hbase}-db`.
  These are the databases stage 1 used, so the source version is the same.
  - Output: SARIF, one file per system.
- **SpotBugs (owner: run it).** Default detectors on the built server jars, where a build exists:
  - Hadoop `/mydata/jingsong-s4/hadoop-base`
  - Cassandra `systems/cassandra/build-dist`
  - HBase: build to be located
- **Infer.** Not run. Its Java analysis needs a build capture of each system, and it has no checker for this class.
  This is stated in the paper.
- **Matching.** An alert is a candidate for an R row when its location lies in a method on the row's code path. Two
  adjudicators confirm or reject: same memory, same constraint or allocation. We report:
  - alert count per system and the rule IDs;
  - matched R rows;
  - alerts per matched row.

### 5.2 BL2b: our stage-1 queries as a detector

- Every stage-1 report of the three systems is read as one report "this place may fail to bound memory". The
  reports are the union, by `path:line`, of the four output CSVs in `codeql-queries/results/<system>/`:
  `NarrowedIfStatements`, `HelperGuardedIfStatements`, `EnforcementPlaces`, `CapacitySetPlaces`. All bands count;
  the stage-2 band of each place is shown. No AI ranks or reads them.
- A root-cause group of R is **flagged** when the entry pointer of one of its phase-1 case files is a report:
  - exactly, or
  - within 3 lines in the same file ("near": the entry pointer can name the comparison line while the report is the
    `if`).
- A group with no phase-1 case (interface analysis, phase-2 lead) is not flagged.
- This is an **upper bound** on what a reader of the raw output could find: the starting point is in the output, not
  that a reader would see the defect there.
- Measures, from existing files only:
  - flagged groups ÷ |R groups|;
  - flagged groups ÷ reports (precision);
  - reports per flagged group (what a reader of the raw output would have to check).
- No new run is needed. Script: [`tools/bl2b.py`](tools/bl2b.py) `<reference.csv>`, output `results/bl2b.md`.

## 6. Order, time and budget

| Step | When | Cost |
|---|---|---|
| Owner review and freeze (§8); `reference.py`, `bl2b.py`; source releases downloaded and checked | 12-17 (done) | — |
| BL1: 9 runs, audit, claim normalisation | 12-18 – 12-19 | 9 agents. Tokens unknown: a whole system read through Grep. Each run's figures are recorded, and the owner is told after the first run of each system |
| BL1 adjudication (2 + 1 per system) | 12-19 | ≈ 6–9 agents |
| BL2a CodeQL suite; BL2b script | 12-19 – 12-20 | CPU only |
| BL1 verification of ≤ 10 sampled claims (stage 1 + V1–V7 each) | 12-21 – 12-31, free nodes | ≈ 10 phase-2 cases: the main cost; node priority against A11 and A18 is the owner's call |
| Results table and paper text | by 01-05 | — |

**Cut-off.** 12-31 for runs, matching A11. A sampled claim not verified by then is reported as "not verified" and
counts as unverified in the interval.

## 7. Threats to validity (as the paper states them)

- **R comes from the pipeline under test** (§2). This is mitigated by verifying a sample of the baseline's own claims
  and by R+.
- **BL1 has fewer tools than the pipeline's agents.**
  - It has no shell. Read, Grep and Glob are enough to read source.
  - It has no JIRA or web, by owner decision, to rule out leaks. The pipeline's stage-3 agents could cite JIRA.
- **Wording.** One sentence is one sample of how a user might ask. Three replicas measure the run-to-run spread, not
  the spread over wordings.
- **Model.** The same model family as the pipeline: a stronger or weaker model would move BL1. The model ID and date
  are reported.
- **BL2a** depends on which tools are chosen. We report the suite and version. The CodeQL standard Java suite is the
  one off-the-shelf tool that runs on all three systems without a custom build step.

## 8. Points settled by the owner before the freeze (2026-12-17, "as recommended")

1. **Format sentence:** kept in BL1's prompt (§3.1).
2. **SpotBugs:** run in BL2a, beside the CodeQL suite.
3. **Node time** for the ≤ 10 verification cases (12-21 – 12-31):
   - A11's default-heap runs first: the paper's main-result sentences rest on them.
   - These cases next.
   - A18 keeps its own node plan.

## 9. Amendments

1. **2026-12-17, audit rule (after the BL1 runs, before any claim was read for scoring or adjudicated).**
   - What happened: Hadoop r2's first attempt failed `audit.py`: it read
     `/home/agent/.claude/projects/-srv-src/<its session id>/tool-results/<id>.txt`. Claude Code writes a long tool
     result (here a Grep over the Hadoop tree) to that file and the agent reads it back. The re-run, under the frozen
     rule, failed the same way (two such reads).
   - Why it is not a leak: HOME is a fresh staging directory for every run (§4.1), and the file holds that run's own
     Grep output over `/srv/src`.
   - Why the rule changes instead of re-running: re-running until a run happens not to spill would select runs that
     search less.
   - Change: `audit.py` accepts Read calls on the run's own `.../<session id>/tool-results/` and counts them.
     Nothing else changed.
   - Which run counts: the **first** attempt is Hadoop r2. The re-run is kept as `hadoop-r2-rerun` and is not scored.
   - Result: all 9 runs pass the amended audit. Only Hadoop r2 read spilled output (1 read); the re-run had 2.
2. **2026-12-17, BL2a SpotBugs input (before any SpotBugs result).**
   - Change: SpotBugs analyses the main-code jars of each system's **official binary release** instead of local
     builds:
     - `hadoop-3.4.2.tar.gz`
     - `hbase-2.6.7-bin.tar.gz`
     - `apache-cassandra-5.0.9-bin.tar.gz`
   - The releases' SHA-512 matched the published files.
   - Why: no local build of Cassandra exists, and HBase's was a CodeQL build. Using the releases treats all three
     systems alike.
   - The jar-selection rule is fixed in [`tools/bl2a-spotbugs.sh`](tools/bl2a-spotbugs.sh): SpotBugs 4.10.5, default
     detectors, effort and threshold.
3. **2026-12-17, adjudicator brief (before any adjudication).**
   - [`prompts/ADJ-BRIEF.md`](prompts/ADJ-BRIEF.md) implements §3.3 as written.
   - One addition: an N whose only problem is a value raised above its default starts its evidence with `raised:`.
     This is counted separately and does not change any ruling.
4. **2026-12-17, claim splitting (§3.2), before any adjudication.**
   - [`tools/claims.py`](tools/claims.py) splits the 9 answers. The answers mix tables, numbered lists, headings and
     bold-led paragraphs, so the rules for which piece is a claim and which is its detail are in the script's
     `claims_of()` docstring. They were refined on the answers' structure only, before any claim was ruled.
   - Hand exclusions, listed in the script with the answer's own words: only passages where the answer says the
     items are *not* part of its list (Cassandra r2 "Not covered", Cassandra r3 "Scope", Hadoop r2 "What this
     covers" with its two bullets), and one closing summary that restates an item (HBase r3 "Bottom line").
   - Result: 108 claims (Cassandra 12 / 8 / 5, Hadoop 13 / 9 / 18, HBase 16 / 17 / 10 by replica).
   - The adjudicators get per system the claims shuffled with seed 20261217 and recoded, without replica
     ([`tools/adj_kit.py`](tools/adj_kit.py)), plus the R and R1 rows with copies of their case files.
5. **2026-12-17, BL2a candidate rule (§5.1), before any candidate was ruled.**
   - "A location in a method on the row's code path" is made mechanical: an alert is a candidate when it lies in a
     Java file that the row's case files cite, within 5 lines of a line they cite
     ([`tools/bl2a_match.py`](tools/bl2a_match.py)).
   - The adjudicators then confirm or reject each candidate as in §5.1.
6. **2026-12-17, disagreement and scoring (§3.3, §3.5), after the a1/a2 rulings and before any third ruling.**
   - **Disagreement** means any difference in the ruling, the set of matched rows, or the `raised:` tag. A claim
     with no difference takes a1's ruling.
   - **The third adjudicator** gets the same brief and kit, but only the disputed claims of its system. It does not
     see the other two rulings. Its ruling is final.
   - **Recall vs R1** counts M1 claims, as §3.5 says. The R1 rows that M claims also list are shown in a separate
     column and are not part of the measure.
   - **Recall vs R** counts R rows (cases) as §3.5 says. Root-cause groups are shown beside it.
   - **Known (3-a label):** every label starting with `known` (open, fixed, incomplete fix, not in release,
     won't fix). `new`, `documented only` and `regression` count as not known.
   - All of this is coded in [`tools/bl1_score.py`](tools/bl1_score.py). Its output is `results/bl1.md` and the
     per-claim `results/bl1-rulings.csv`.
7. **2026-12-17, verification cases (§3.4), after the final rulings and before any verification.**
   - The final rulings have 10 P claims, so §3.4 takes all of them.
   - Some are the same claim from different replicas: the same constraint and the same code location. These share
     one phase-2 case, and each claim takes that case's verdict. This gives 10 claims in 6 cases
     ([`verify/sample.csv`](verify/sample.csv)). k / n in §3.4 is still counted over the 10 claims.
8. **2026-12-17, BL2a adjudication (§5.1), after all alerts were in and before any candidate was ruled.**
   - [`prompts/BL2A-BRIEF.md`](prompts/BL2A-BRIEF.md) implements §5.1. A candidate is **C** (confirmed) when
     the alert points at the row's held memory and at its constraint or allocation; otherwise it is **X**. An
     adjudicator may reject all candidates of a rule that cannot speak about memory with one reason, but must still
     rule every row.
   - Kits come from [`tools/bl2a_kit.py`](tools/bl2a_kit.py): the candidates plus the BL1 kit's R rows, case files
     and source. Disagreements go to a third adjudicator, as in Amendment 6.
   - `tools/bl2a_match.py` now gives each candidate an id. It skips an empty or incomplete SpotBugs file with a
     note. All three SpotBugs files were complete, so the candidates did not change.
   - The SARIF and SpotBugs XML outputs (370 MB for Hadoop) stay in `/mydata/baselines/bl2a/out/`. Only the
     candidates and the summary are in `results/bl2a/`.

The owner reviewed Amendments 6–8 on 2026-12-17 and agreed to them as written.

9. **2026-12-17, verification stage 1 (§3.4), before any stage-2 run.**
   - [`prompts/VERIFY-STAGE1-BRIEF.md`](prompts/VERIFY-STAGE1-BRIEF.md) gives each case to a fresh OOM agent for
     the usual phase-2 stage 1. Two additions:
     - **Relation to R:** the design states how the claim relates to the verified cases, and isolates a new holder
       from them.
     - **Exclusion:** where the protocol's own scope rules exclude a claim, the agent writes the exclusion with
       evidence instead of a design.
   - **Result:** 3 cases designed, 3 excluded ([`verify/README.md`](verify/README.md)).
   - **Owner decision (2026-12-17):** claims in excluded cases form their own class, "excluded (out of scope)".
     They do not enter k / n.
     - The point estimate and interval use the in-scope sampled claims only.
     - Beside it the paper reports two bounds: the excluded claims all counted false, and all counted true.
   - **Stage 2** ([`prompts/VERIFY-STAGE2-BRIEF.md`](prompts/VERIFY-STAGE2-BRIEF.md)) started on 2026-12-17. A11 had
     no run queued (batch B waits for the owner). Each designed case goes to a fresh agent, one case per node:
     - V2 on pc72 and pc75;
     - V3 on pc99, with pc85 only as a client host;
     - V4 on pc89.

     Run data is kept in `/mydata/bl1-verify/<case>/`.
   - **Stage 2 result (2026-12-17).** V2, V3 and V4 are all true positives (`verified-OOM · deployment`).
     - V2's `deployment` label rests on the owner accepting deviation D4.
     - V4's client type was corrected to malicious.

     These three cases form R+ (§2). The precision follows §3.4 with this amendment's counting rule. It is coded in
     `tools/bl1_score.py --verify verify/sample.csv` and written to `results/bl1.md`.

10. **2026-12-17, owner rulings after the verification (overrides §3.4's "phase-2 lists untouched" for these rows).**
    1. **V2, deviation D4 not accepted.** The protocol label is `diagnostic`. The verdict stays true positive.
    2. **H OC-126 corrected.** C1 covers only its reader buffers. The call-queue half is a true positive (V3).
    3. **H OC-202 written back.** It is a true positive (V4). OC-204 and OC-218 stay duplicates of it.
    4. **C OC-741 added.** It is the commit-log scratch buffer after the int overflow seen in V2's runs, Agent
       `phase-2 (BL1 V2)`, open.
    5. **26 C `CQLSSTableWriter` rows skipped.** OC-597–612, 637–641 and 644–648 are skipped as self-limited (V1's
       exclusion).

    FLOWCHART counts were refreshed in the same commit.

11. **2026-12-17, BL1 sensitivity runs (owner approved), written before any of these runs.** Two threats to BL1's
    fairness are tested.
    - **(a) The prompt's wording.** BL1 found almost none of the unprotected-accumulation rows, and its prompt asks
      for "constraints", which that class by definition lacks.
      - **BL1-b:** the same sandbox and audit (§4), 3 systems × 3 replicas (`<system>-b1..b3`), with
        [`prompts/BL1B-PROMPT.txt`](prompts/BL1B-PROMPT.txt). It is the original prompt with "configuration
        constraints" replaced by "code paths", and the format sentence asks for the file:line where the memory is
        held.
      - **Adjudication:** [`prompts/ADJ-BRIEF-B.md`](prompts/ADJ-BRIEF-B.md). M is decided by the held memory plus a
        location on the row's path. A `same_constraint` column records whether the claim also names the row's
        constraint, which gives the original rule's M as a subset. P also admits a path with no constraint.
    - **(b) Effort.** Each BL1 run took about a minute. Replicas `<system>-r4..r10` repeat the original prompt
      unchanged (7 × 3 runs). They are adjudicated with the unchanged [`prompts/ADJ-BRIEF.md`](prompts/ADJ-BRIEF.md)
      and so are comparable with r1–r3.
    - **Order:** at most 3 runs at a time.
    - **Audit:** a run that fails `audit.py` stays in the count and is reported. No run is repeated.
    - **Claims:** claims come from `claims.py`'s `claims_of()` unchanged, through `tools/claims_ext.py`.
      - Hand exclusions are limited to passages where the answer says the items are not part of its list, and each
        one is listed in the result.
      - Each prompt has its own kit per system: shuffled with seed 20261217, ids prefixed `E` (r4–r10) or `B`
        (BL1-b), without the run name.
    - **Rulings:** two blind adjudicators per kit, and a third on disputes as in Amendment 6.
    - **Measures:**
      - **Recall vs R, (b):** the expected union recall over all k-subsets of r1–r10, for k = 1…10. This is the
        saturation curve, with the cumulative notional USD.
      - **Recall vs R, (a):** per replica and for the union, under the holder rule and under the original rule
        (`same_constraint = yes`). It is compared with r1–r3, overall and per mechanism class.
      - **Precision:** the lower end M ÷ claims. New P claims are **not** verified: the cut-off is 12-31 and node
        time goes to A11 first. A new P claim with the same constraint and location as a verified V case takes that
        case's verdict.
    - **What does not change:** r1–r3 and their scores stay as they are. Results go to `results/bl1-ext.md`.
    - **As run (2026-12-17):** all 30 runs passed `audit.py`; none was repeated. Three points of application, fixed
      before scoring and listed in `results/bl1-ext.md`:
      - **Hand exclusions** are of two kinds: "not covered / not checked" passages (as cassandra-r2 #32), and
        sections the answer sets apart as already guarded or found safe, outside its own count of paths (only the
        BL1-b answers have them). Summaries, fix suggestions and leads "found but not read" stay in as claims.
      - **`same_constraint`:** one third adjudicator wrote one value per matched row (`yes;no`) instead of one per
        claim. The scorer reads either form; the original rule counts a row only when every adjudicator behind the
        final ruling said `yes` for it.
      - **Carried verdicts:** a new P claim takes a V case's verdict when its constraint set equals that of one of the
        V case's claims and they share a cited `File.java:line`.
    - **Added after scoring (owner, 2026-12-17; no new runs):** adjudicator sensitivity for every kit (each
      adjudicator's own rulings, in `results/bl1-ext.md`), and BL1 cost on the pipeline's basis
      (`tools/bl1_cost.py` → `results/bl1-cost.md`): every transcript priced with `paper/model-cost/model-cost.py`'s
      table, the verification sample's stage 1 and 2 beside the pipeline's phase-2 stages, and USD per true positive
      BL1 verified itself. A budget-matched agent baseline with run tools is **not** done (owner); the paper states
      it as a limit.
    - **Before the paper text (owner, 2026-12-18; no new runs):**
      - every extension recall is also given in root-cause groups (§2: recall counts groups);
      - all BL1 costs are priced with `paper/model-cost/model-cost.py`'s table; the CLI's own `total_cost_usd`
        (quoted in `results/bl1.md`) is about 40% higher and is shown beside it only [corrected in Amendment 12:
        the gap was an undercount in how the run transcripts were read; the two agree];
      - `results/bl1-cost.md` adds stages 1+2 per true positive on both sides (pipeline: the phase-2 cases with both
        stages in its transcripts, `results/pipeline-p2-cost-per-case.csv`);
      - `tools/bl1_warned.py` (post-hoc, descriptive) splits BL1 recall by whether the source itself ties the
        constraint to OOM (fixed strict vocabulary; a broad one is kept for the record, not used), and quotes the
        answers that describe their search as following OOM mentions;
      - the known / new (3-a JIRA) split is extended to r1–r10 and BL1-b.

12. **2026-12-18, BL1-d (effort-scaled agent), scope screen, human audit (owner approved 2026-12-18), written before
    any of them runs.** Threat: BL1 spends about $0.33 and a minute per run, the pipeline thousands of dollars, so a reviewer can
    call BL1 a straw man; the saturation curve (Amendment 11) stops at about $10. Three additions, written before any
    of them runs:
    - **(a) BL1-d, the same question at a much larger budget.**
      - **Instruction:** [`prompts/BL1D-PROMPT.txt`](prompts/BL1D-PROMPT.txt): BL1's two sentences unchanged, with
        one sentence between them about effort only ("This is a full audit, not a sample: cover the whole tree, take
        as long as you need, and use sub-agents to split the work."). It names no mechanism, pattern or check of the
        pipeline.
      - **Agent:** as §3.1 (same sandbox, model `claude-opus-5-5`, Read/Grep/Glob, no turn limit), plus the
        sub-agent tool (`Agent`), `--effort max` and `--max-budget-usd 100` per run. Script
        `tools/sandbox-run-deep.sh` = `sandbox-run.sh` with these three flags only. Before any run, a dummy-tree check
        shows that sub-agents get only Read/Grep/Glob and that `audit.py` sees every sub-agent tool call; if either
        fails, BL1-d stops and the owner is asked.
      - **Dummy-tree check, done 2026-12-18 before any BL1-d run: passed.** `sandbox-run-deep.sh` with `BUDGET=3` on
        the dummy tree ([`runs/dummy-d/`](runs/dummy-d/)): the init tool list is Task, Glob, Grep, Read; the one
        sub-agent made 6 of the 7 tool calls, all Glob/Grep/Read; its 4 attempts outside the root (the repo's
        `CLAUDE.md`, `/users`, `/tmp`, `/`) were refused; it reported no shell or web tool. `audit.py` rejects the
        sub-agent tool, so the runs are audited with [`tools/audit_deep.py`](tools/audit_deep.py) = `audit.py` with
        Agent/Task allowed and sub-agent calls (`parent_tool_use_id` set) counted. A negative test (a sub-agent
        `Bash` call put into a copy of the transcript) made it FAIL.
      - **Runs:** 3 systems × 2 (`<system>-d1`, `-d2`), at most 3 at a time, none repeated. A run stopped by the
        budget cap is scored on whatever final answer it gave (none = 0 claims) and reported as capped.
      - **Claims and rulings:** `claims_ext.py` with a kit `D` (ids `D…`); hand exclusions as Amendment 11;
        [`prompts/ADJ-BRIEF.md`](prompts/ADJ-BRIEF.md) unchanged; two blind adjudicators per kit, a3 on disputes.
      - **Measures:** recall vs R in cases and groups, per run and union, placed on the saturation curve's USD axis;
        per mechanism class; the warned / not-warned split; known / new; precision lower end; cost with
        `model-cost.py`'s table (sub-agent calls included).
    - **(b) Scope screen of unverified P claims.** 10 P claims drawn (seed 20261218, in proportion to each system's
      share) from the E, B and D kits, leaving out claims that carry a V verdict and repeats of a drawn claim's
      constraint and location. Each gets stage 1 only of the verification procedure
      ([`prompts/VERIFY-STAGE1-BRIEF.md`](prompts/VERIFY-STAGE1-BRIEF.md)): in scope and worth a run, or out of
      scope (with the rule). No stage 2; node time stays with A11. Reported as counts and a list.
    - **(c) Human audit of the adjudication.** 30 final rulings drawn (seed 20261218) from all kits that exist at the
      draw (r1–r3, E, B, and D if scored), 10 each of final M, P and N. The owner rules each blind (claim text, the
      system's reference rows and case files; no AI ruling shown) on a sheet in `results/human-audit/`. Reported:
      agreement and Cohen κ on the ruling, and agreement on matched rows for M.
    - **Cost correction (2026-12-18, found during the dummy-tree check, before any BL1-d result).** A `claude -p`
      stream-json transcript repeats each message's start-of-stream usage (output tokens of the first block only)
      and leaves out most sub-agent calls, so `bl1_cost.usd_of()` undercounted every sandbox run (dummy tree:
      $0.08 against $0.47). It now prices the result event's `modelUsage` (the CLI's per-model token totals, with
      the 5-minute / 1-hour cache-write split, sub-agents included) through `model-cost.py`'s own `price_usage()`;
      on all 41 runs so far this equals the CLI's `total_cost_usd` to the cent, so the "about 40% higher" of
      Amendment 11 was this undercount, not a different price table. Session JSONL transcripts (the pipeline,
      verification and adjudication sub-agents) carry full usage per call and are unchanged. Regenerated:
      `results/bl1-cost.md`, `results/bl1-ext.md` (saturation USD axis, cost table), `results/bl1-extra.md`. BL1
      search costs about $0.46 per run (r1–r3), not $0.33; no recall, ruling or pipeline figure changes.
    - **d1 outcome (2026-12-18): the three d1 runs did not produce an audit.** In this CLI (2.1.337) the `Agent`
      tool starts sub-agents asynchronously even without `run_in_background`; each main agent started its sub-agents
      (Cassandra 11, Hadoop 9, HBase 12, nested ones besides), said they were running, and ended its turn; `claude -p`
      then stopped the sub-agents still running (Cassandra 15 of 17, Hadoop 9 of 15, HBase 12 of 12) and exited with
      `success`. Final answers: Cassandra and Hadoop list only the work split (no constraint); HBase lists launcher,
      build and CI heap settings from the part its main agent read itself. USD 82.94 / 67.26 / 79.28 (229.48 in all),
      12 / 13 / 9 minutes, none capped. Audit: Cassandra and Hadoop PASS; HBase FAIL on one problem, a `Grep` of the
      run's own spilled tool output under `/home/agent/.claude/.../tool-results/` (`audit.py` allows a `Read` of that
      file, not a `Grep`). The dummy-tree check did not show this, because its one sub-agent finished before the main
      turn ended. Kept in `runs/<system>-d1/` (transcript gzipped). Nothing is scored yet.
    - **Check of a fix (2026-12-18, not a counted run):** the same script with `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`
      added to the cleared environment, on a 117-file tree of three HBase modules with a prompt asking for three
      sub-agents ([`runs/sync-test/`](runs/sync-test/)): the sub-agents ran in the foreground (their reports came
      back as the tool results), the main agent merged them into a 9 KB answer, audit PASS, USD 3.83. How to go on
      is the owner's decision.
    - **Whatever the outcome**, (a)–(c) are reported; r1–r10, BL1-b and their scores do not change. Results go to
      `results/bl1-deep.md`, `results/scope-screen.md`, `results/human-audit.md`.

13. **2026-12-18, BL1-d after the d1 failure (owner approved 2026-12-18), written before d2 runs.** Threat: d1 (Amendment
    12, "d1 outcome") lost its sub-agents to the CLI, not to the model, so scoring it would measure the harness.
    - **d1** is reported as a failed launch (cost, audit, what each answer holds), not scored as BL1-d recall; the
      paper says so in a footnote. Its data stay in `runs/<system>-d1/`.
    - **Fix:** `tools/sandbox-run-deep.sh` adds `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` to the cleared environment
      (sub-agents run in the foreground; checked in `runs/sync-test/`). Prompt, tools, model, `--effort max` and
      `--max-budget-usd 100` are unchanged.
    - **Audit:** `tools/audit_deep.py` allows a Grep or Glob of the run's own spilled tool output as audit.py allows a
      Read of it (it holds only the run's own earlier output). Under this rule hbase-d1 passes; the committed
      `runs/hbase-d1/audit.txt` keeps the FAIL of the rule it ran under.
    - **Runs:** one round, `<system>-d2` for the three systems, in parallel, none repeated; the total for Amendments
      12–13 stays within USD 600 (d1 and checks: about 234; d2 at most 300). So BL1-d has one valid run per system,
      not two; the report says so. A capped run is scored on its final answer, as Amendment 12.
    - **Scoring:** kit D = d2 only (`tools/claims_ext.py`); `tools/bl1_deep_score.py` and everything else of
      Amendment 12 (a)–(c) unchanged.
    - **d2 outcome (2026-12-18).** All three ran with sub-agents in the foreground (no asynchronous launch; every
      sub-agent completed: Cassandra 14, Hadoop 17, HBase 9), audit PASS, none capped. USD 90.69 / 18.48 / 96.25
      (205.42; Amendments 12–13 in all about 440), 39 / 27 / 36 minutes; answers 39 / 74 / 38 KB. Hadoop's main agent
      itself chose `model: sonnet` for its 17 sub-agents (the sub-agent tool's own parameter; main agent Opus 5.5,
      sub-agents Sonnet 5.5, USD 5.80 + 12.68); the other two used the main model. Reported as run, not repeated.
      Hand exclusions (quoted in `tools/claims_ext.py`): cassandra-d2 #304 ("so I left them out"), hadoop-d2
      #998–1008 ("These are not configuration constraints"; "What is not fully covered"), hbase-d2 #225–254
      ("Validation that does exist"; "What wasn't covered"; two non-OOM bugs). Claims: 215 / 323 / 178 (716).
      246 have an empty `constraint` column because the answers name settings in bold rather than in backticks and
      `claims.py`'s frozen parser reads backticks; the setting is in the claim's description, which the adjudicators
      read, but the carried-V-verdict match and the scope-screen repeat check use the column and so see fewer
      matches for D.
    - **Adjudication and scoring of d2 (2026-12-18).** Two blind adjudicators per kit, a3 on the a1/a2 disputes
      (Cassandra 36, Hadoop 22, HBase 14; agreement on the ruling 92 / 96 / 97 %); rulings in
      `results/adj-ext/d/`, report `results/bl1-deep.md`. Three first-round adjudicators wrote helper files to the
      session's shared scratch directory and overwrote or deleted each other's (two source-viewing scripts, an
      append-to-own-rulings script, a summary of the reference case files); none held a ruling, all six rulings
      files were checked complete (one row per claim, no foreign ids), and the a3 briefs then confined scratch files
      to the adjudicator's own directory. Hadoop a3 tagged D194 `raised:` for a value set far *below* its default
      (the brief's tag is for values raised above it); kept as ruled (the tag does not change the ruling). Hadoop-d2's
      Sonnet 5.5 tokens are priced in `tools/bl1_cost.py`'s copy of model-cost.py's table (that table has no Sonnet
      5.5 row; model-cost.py unchanged); priced so they equal the CLI's figure to the cent.
    - **Reading of the d2 result (descriptive, not a rule change).** The d2 answers list most memory-related settings
      of each tree (about 200 / 300 / 300) in one line each (setting, default, `file:line`); the M test (same
      constraint and a location on the row's path, or the held memory) is met by such a line without the claim
      stating the mechanism. Recall and precision are reported under the unchanged rule; the human audit (c) drew
      14 of its 30 rulings from D.

14. **2026-12-18, mechanism rating of every final M (owner approved 2026-12-18), written after BL1-d was scored and
    before any rating.** POST-HOC: proposed because the d2 answers list most memory-related settings in one line
    each, which meets the M test without stating why memory grows. Every number reported so far stays as it is; this
    adds a second, stricter count beside it.
    - **Unit:** each (claim, matched R row) pair of a final M, in every kit: r1–r3, E, B, D (207 claims, 307 pairs:
      Cassandra 175, Hadoop 44, HBase 88).
    - **Question, for the pair:** does the claim's own text state the mechanism that the row's case file shows?
      - **yes:** it names the memory the row shows is held (or how it grows), and why the constraint does not bound
        it (bypassed, counts the wrong unit, unbounded or off at defaults, applied too late);
      - **partly:** it names one of the two;
      - **no:** it names only the setting, its default and a location, or a risk that needs a non-default value.
      For B pairs (holder rule) the same question applies.
    - **Blind:** claims of all kits are pooled per system, shuffled (seed 20261218) and relabelled; raters do not see
      the kit, run, earlier rulings or each other's ratings. Each sees the claim text, the matched row and its case
      file, and the source tree. Two raters per system, a third on pairs where they differ (only those pairs, no
      rating shown); final as Amendment 6. Scratch files stay in the rater's own output directory.
    - **Written before any rating:** [`prompts/MECH-BRIEF.md`](prompts/MECH-BRIEF.md),
      [`tools/mech_kit.py`](tools/mech_kit.py), [`tools/mech_score.py`](tools/mech_score.py) (hashes in §10). The
      scorer was smoke-tested on random stand-in ratings outside the repository; its unchanged-M rows reproduce
      `bl1.md`, `bl1-ext.md` and `bl1-deep.md` (r1–r3 27/79, r1–r10 32/79, BL1-b 16/85 cases, BL1-d 66/79).
    - **Reported** in `results/bl1-mechanism.md`: per kit and union, recall in cases and groups counting only pairs
      rated yes (primary) and yes or partly (secondary), beside the unchanged M recall; rater agreement (κ); the
      share of M pairs rated no per kit. The pipeline's true positives are not rated (they are verified by runs).
      Kit, key and ratings are copied to `results/mech/`.
    - The human audit (Amendment 12 (c)) is unchanged; its M rulings are not used to tune this rating.
    - **Outcome (2026-12-18).** Eight raters (two per system, a3 on Cassandra 15 and Hadoop 4 differing pairs; HBase
      none), USD 12.67. Agreement a1/a2 91 / 91 / 100 %, κ 0.85 / 0.84 / 1.00 (the HBase raters' evidence texts all
      differ; each read only its own directory). Cassandra a1 and a2 read each case file's title and Summary, not
      the whole file (the brief says "read the case file first"); the a3 raters read the case files in full.
      Recall in groups, M / M + yes / M + yes or partly: r1–r3 27 / 1 / 4 of 79; r1–r10 32 / 2 / 7; BL1-b 15 / 6 /
      14; BL1-d 66 / 4 / 21; all kits 70 / 10 / 33. Share of M pairs rated no: r1–r3 84 %, E 58 %, BL1-b 11 %,
      BL1-d 79 %. Report `results/bl1-mechanism.md`; kit pairs, key and ratings in `results/mech/`.

## 10. Frozen files (sha256, 2026-12-17)

| File | sha256 |
|---|---|
| `prompts/BL1-PROMPT.txt` | `0a1d21d47bd5d723701a665803a59d4fa875035e394f03b3717da1e86d14fe5d` |
| `tools/sandbox-run.sh` | `d7943a1ef621ccc801b10ab6621f03cf43ae8ca28fee2b52cde6b0656fea4d08` |
| `tools/audit.py` | `9afe89a039d2cce03bbc78ff6fc3ef4f2b04f0f2d9a955b1a64e4de21fd6d7aa` |
| `tools/reference.py` | `a06d841cf921d9d93d8036d7f733fc183c82fd9995d7370b51229ad1a05aab64` |
| `tools/bl2b.py` | `f5caff39c7aaebeae9a7ec48c0d5bef9451e02dd4019cca0f770f2ae853fa1ff` |
| `reference-2026-12-17.csv` | `8cd8ecb3ffb79c9b5f2d52ed8aa899e4593dbccd4f356f9d095f9c9d02572b89` |

Changed or added by amendment (§9):

| File | sha256 | Amendment |
|---|---|---|
| `tools/audit.py` | `b112a61b34c028c39cae6d7030d33bb6daf599c4791d97b3ef36b44164414794` | 1 |
| `tools/bl2a-spotbugs.sh` | `09c5e63d4f7ad5348010cb171e7d9e83b6d60515ef3a97f1b543e3412f4dfc43` | 2 |
| `prompts/ADJ-BRIEF.md` | `c38751b740787c4c9911edeb711820ed31083c526c5349b32f0de16abb25b4a1` | 3 |
| `tools/claims.py` | `a05da756dce0a75fff6fd887fb5a838357d4f3a263052f2918613de2033f7668` | 4 |
| `tools/adj_kit.py` | `85d2823cc1ed20802be3340849056197806d2cab57bfabde5fb73da8e42c5756` | 4 |
| `tools/bl2a_match.py` | `47af44d97ce6f654cb157c75193df01a659f97969211cb54fc74f0a7e6827b99` | 5 |
| `tools/bl2a_match.py` | `39355186f992a3f71c8c4852f4a9f44ea3d95535c53bf7e2387f2b735708ef3b` | 8 |
| `prompts/BL2A-BRIEF.md` | `79eead9662d3a46daa7ae09fde0d9b8defa6c4976544a0b838a7af1c034c3461` | 8 |
| `tools/bl2a_kit.py` | `f899f0c49384de3479c0b1f7688c39f1824bdc2700174d8fe0e28518fe0b532f` | 8 |
| `prompts/VERIFY-STAGE1-BRIEF.md` | `90ca74cc3e72bdf2c243f5654fc0ee20e38b247e87f71cbe48c975ece5bb536d` | 9 |
| `prompts/VERIFY-STAGE2-BRIEF.md` | `a632e7849ce6265073f76fecdbeaef428e8e1474711b81ea3d5c181184019e6a` | 9 |
| `tools/bl1_score.py` | `7419781d66ba9d2639bf34704405150871bf1b8dea99deac601a7d77041b3b63` | 6 |
| `tools/bl1_score.py` | `01b894736c8265ebeff3b1620e723d02c86f4de1547c5c5f2914cb29d3ac8e43` | 9 (precision) |
| `prompts/BL1B-PROMPT.txt` | `5310a6bb2eb52475d99021a9ec7a5d37dfbb47d469ade95bb959283280683db7` | 11 |
| `prompts/ADJ-BRIEF-B.md` | `6685d08f57a4473d0ef64186365cde4dd4412123bc65bea823870fe2e01d4280` | 11 |
| `tools/claims_ext.py` | `229fd7e6c4f5662068f82f18b815b2dba96ac0f2decdcd048e03effd7f1954ef` | 11 |
| `tools/bl1_ext_score.py` | `a3e485ecb05a5443a01e315785dfaaa6abd0347dcb46fd082a1c2aecc1b94fb9` | 11 |
| `tools/bl1_ext_score.py` | `6524d6b7cd4a451945088d2e02ecda862e66ffc6def7e16c3c5bc428bfc5bb3f` | 11 (adjudicator sensitivity added) |
| `tools/bl1_cost.py` | `66084e7af1bc2c430f8f0717afcb54be3f35057dc9ded4675b728916171f738a` | 11 (cost on the pipeline's basis) |
| `tools/bl1_ext_score.py` | `87aef792f9b817b6c5e522c71fbe49c29398b2c7b5bdf576ef04aa719128f13f` | 11 (groups, shared price table, JIRA split; 2026-12-18) |
| `tools/bl1_cost.py` | `006b96571d83993f53a7b431847beff3ad3186fd808f57ee48045b576e87fb79` | 11 (stages 1+2 per true positive; 2026-12-18) |
| `tools/bl1_extra.py` | `4c946cb42b852c119c94d2127911a12929ed97d160e0f5d01b1b7ae147ba861c` | 11 (shared price table; 2026-12-18) |
| `tools/bl1_warned.py` | `b9c6f20024cb857ece027b93eb44d95d01b9cb5a43f07fc1517e7ec56802a62c` | 11 (post-hoc: warned constraints; 2026-12-18) |
| `prompts/BL1D-PROMPT.txt` | `25ed5bf3482cc48b645e3f515926152937abe6bfad0209e2bc165b7582e5ce40` | 12 |
| `tools/sandbox-run-deep.sh` | `913258d836b89b4cf3b65860bec70e34346bc9f0a318d2100833e67b149721ab` | 12 |
| `tools/audit_deep.py` | `8e660678f857cd8db4a73bd5ab3dc293cbd044386861b8227d625ebf3bd9bfb1` | 12 (dummy-tree check) |
| `tools/bl1_cost.py` | `dfe4eae29054c311781c6f799d3265851a2dbd7d9f651ee2a74a2d1147863600` | 12 (cost correction: run transcripts priced from `modelUsage`) |
| `tools/claims_ext.py` | `2ca458425298e7f863919cc75ffb3531679147fa437f8816aca62df3867f15f9` | 12 (kit D, before any BL1-d answer) |
| `tools/bl1_deep_score.py` | `c7b877cc3a4d481585ec7211e0f7e65b56b02d53114093b1e27dbc7e98478b8b` | 12 (written and smoke-tested on stand-in data before any BL1-d answer) |
| `tools/draw12.py` | `a13419778d63d4e744597c18963c662d8e301565f50f5732726b66461a49421e` | 12 (draws for (b) and (c), written before any BL1-d answer) |
| `tools/bl1_extra.py` | `66279b9c3e8730c392e5e279cfcfef8c631cccf29cdfeae3fce2b3b24f0ad785` | 11 (no-run analyses) |
| `tools/sandbox-run-deep.sh` | `7b887160171cefb624121b512cdfc0ba2c61a1dc4e179af9b469d9485a101f6f` | 13 (sub-agents in the foreground) |
| `tools/audit_deep.py` | `ec3eab41f43928120820c328ed7327d2e8f1e9959a077145a7bd9867547722b4` | 13 (Grep/Glob of own spilled output) |
| `tools/claims_ext.py` | `63488dfb76c75efaa3a027cc2da95ff947758e49d383e7e5c1c4c0a4f122468b` | 13 (kit D = d2) |
| `tools/bl1_deep_score.py` | `5f6e66235843a6e30566e2397e697e2a815c5b4c7b91742e077ce7073d4db092` | 13 (D tags generic; d1 noted) |
| `tools/claims_ext.py` | `78920bd4faee3d84d2397db6a29d1a6594dead17f39dcaf718e606f116a4f6f2` | 13 (d2 hand exclusions) |
| `tools/bl1_cost.py` | `9fdf579c8c5881a7db117ade7ad2cd9624e07127004ea0cf8cf6c9d1b3be23a6` | 13 (Sonnet 5.5 price row for hadoop-d2) |
| `prompts/MECH-BRIEF.md` | `64e1aaafc1e68abeb0419345502d219b59a6d52aabd7fd474ff588be779662b8` | 14 (before any rating) |
| `tools/mech_kit.py` | `f03460978ae6bd77574c4375fc54d87c2b67fb6940cf5b43d767d1993767774f` | 14 (before any rating) |
| `tools/mech_score.py` | `f6e792f35d1ecdf47c6b52948c439c0f441e3bc79b5ad341eb8036fb19b135ad` | 14 (smoke-tested on stand-in ratings) |
