# Portability cost log — Cassandra method → Hadoop

> **Reconstructed from git history on 2026-12-08, not recorded live.** Unlike
> [`../hbase/portability-log.md`](../hbase/portability-log.md), nobody logged the Hadoop port while it happened. Every
> row below is rebuilt after the fact from commits (hash given), the files they added or changed, and the run records
> those commits filed (stage READMEs, pilot report, PROCEDURE). Consequences:
> - **Times are commit times (EST, `-0500`), not work times.** A commit files work that ran before it, sometimes days
>   before (stage-4 runs of 2026-11-25 were filed 2026-11-29). Durations are spans between commits, so they are upper
>   bounds that include unrelated Cassandra work done in the same sessions.
> - **Line counts are from `git show --numstat`** of the named commit (insertions / deletions); "changed" lines of a
>   copied file are from `diff` against the Cassandra file it was copied from.
> - **Token counts are not recoverable.** No commit message, README or run record for the Hadoop port gives tokens.
>   Agent counts are given where a run record states them; otherwise "not recorded".
> - Phase-2 (`OOM-exp`) rows are included because the HBase log's scope (prompts, playbooks, queries, scripts) applies
>   to both phases; Hadoop is the only system with both phases ported so far.

Used by PAPER-PLAN §3 ("Portability cost") and §6.0 claim (1), portability.

## Decisions recorded in the history

| Decision | Choice | Where recorded |
|---|---|---|
| Pinned version | **Hadoop 3.4.2** (`apache/hadoop` @ `rel/release-3.4.2`), vendored unmodified at `systems/hadoop/source/` | `295d7138a` (2026-11-04 00:33); the reason for 3.4.2 is not recorded |
| Stage-1 scope | `src/main/java` of the four core projects (common, hdfs, yarn, mapreduce); no tests, no generated code, no hadoop-tools / cloud-storage / maven-plugins (6,754 `.java` files) | `4464a4fe9`, `hadoop/stage1-codeql-preprocessing/README.md` ("Decided 2026-11-04") |
| Work split for stages 3–4 | Jingsong bands A–C (one queue), Yang band D rechecks (triage-ordered queue); merged into one folder 2026-12-07 | `bd784dbaf` (2026-11-06), `e5445d77f` (2026-12-07) |
| Optional daemons | **NFS gateway out of scope** (44 candidates skipped); shuffle service counts as bring-up | owner 2026-12-03, `0f7d5f4b8` |
| Phase-2 deployment | shipped 3.4.2 defaults with `simple` auth, daemon heap set per arm; 3-b levels unauthenticated client / any user name / job submitter / admin | owner 2026-12-03, `84e04e988` (`OOM-exp/hadoop/node-requirements.md`) |

## Log

| When | Step | What changed for Hadoop | Effort |
|---|---|---|---|
| 2026-11-03 23:39–23:51 | repo layout (`afcc43489`, `ebdd4efca`) | method docs split from system data (`experiments/<exp>/<system>/`), Hadoop scaffold READMEs. This is a one-time restructure the HBase port did not need; it is the main reason the HBase port was cheaper | not recorded (one session) |
| 2026-11-04 00:33 | source (`295d7138a`, `21eb8fb12`) | vendored `rel/release-3.4.2` unmodified; README, `repo_layout.sh`, `environment.sh.example` (+1 `HADOOP_SRC`) | not recorded |
| 2026-11-04 01:22 | CodeQL pack `codeql-queries/hadoop/` + stage 1 (`4464a4fe9`) | **query logic: 0 lines changed.** The four `if` queries are Cassandra's with `@id`, description words and one extra output column (`mavenModule(f) as moduleDir`, also an `order by` key): 4–9 changed lines per file (28–65 lines each). **Scope library** `hadoop/ifcheck/IfCheck.qll` new, 88 lines (Cassandra's: 37), for Maven module paths. New `build-hadoop-db.sh` (65 lines): traced `mvn clean install` (JDK 8), 114 modules, ≈ 10 min on 40 cores, 557 MB; **needed a Node/Yarn version fix** (the release pins Node 12 for the YARN catalog webapp; the script bumps it in the build copy). Stage-1 README 88 lines. Output: 9,269 narrowed + 1,573 helper rows | ≈ 50 min between commits (00:33 → 01:22) |
| 2026-11-04 12:35 | stage-2 anchors and batch builder (`65b521b23`) | 18 calibration anchors picked and source-read by hand for Hadoop (`anchors.md`, 77 lines); `make-stage2-batches.py` generalised to per-system settings (+93 / −32: anchors parsed from `anchors.md`, `--system=`, `moduleDir` prefix); Cassandra behaviour unchanged. 9,684 units → 49 batches | not recorded (overnight gap after stage 1) |
| 2026-11-04 12:46 | stage-2 banding (`d2310fdb7`) | brief: row text only, Cassandra's method; `record-stage2-bands.py` +9 / −1 (`--exempt=` for a retired anchor). **Gate failures:** batches 01–07 re-run after anchor `Limits:100` came back B; anchor `FSDirectory:1272` retired (3 of 6 agents read it B). Re-run agreed with the first run on 98.9 % of units. A 90 / B 170 / C 489 / D 8,935 | 7 parallel agents (7 batches each) + 1 re-run agent; tokens not recorded |
| 2026-11-06 10:31 | stage-3/4 setup (`bd784dbaf`) | new for Hadoop (Cassandra had none): `PROCEDURE.md` 84 lines, `status.py` 25, queue builders `make-abc-queue.py` 42 and `make-d-queue.py` 118 (band-D triage score), per-person READMEs; `CLAUDE.md` routing +16; handoff sections +31 / +33 | not recorded |
| 2026-11-06 13:16 | stage-3 playbook + template (`7ef2f07d8`) | copied from Cassandra's autonomous playbook and template; **only the system-specific parts rewritten** (version, tag, permalinks, configuration, build, environment, naming; "same method, same output format", per its header). Playbook 160 lines vs Cassandra's 105: +137 / −82 by `diff`; template 120 vs 112: +36 / −28. The guided playbook was not ported (Hadoop uses the autonomous agent only) | not recorded |
| 2026-11-06 13:16–15:34 | stage-4 environments (`7ef2f07d8`, `a9e4b6cc5`, `21233a747`) | Yang: `environment.md` 101 (+14) lines, `copy-source.sh` 20, `case-notes.md`; Jingsong: `environment.md` 97 lines on `pc41`/`pc39`/`pc29`, `setup-node.sh` 21, `copy-source.sh` 20. Each node needs a full JDK 8 Hadoop build (`hadoop-base`); the stage-4 method doc is unchanged ("read Cassandra there as Hadoop"). First Hadoop stage-3/4 cases filed: Yang order 2 (true negative), Jingsong orders 1–5 (2 TP, 2 TN, 1 undetermined) | one fresh agent per unit and per case; tokens not recorded |
| 2026-11-11 17:25 | stage-1 extension queries (`5354f5d14`) | `EnforcementPlaces.ql` and `CapacitySetPlaces.ql` copied from Cassandra's of the same day (`b303cd3ac`) **plus `moduleDir` only** (4 changed lines each, 83 and 50 lines). Enforcement query ≈ 10 min (Cassandra: 2), capacity-set 1 min. `pilot_report.py` takes `--system` (+21 / −7). Pilot report 104 lines | not recorded |
| 2026-11-11 20:57 | extension banding (`af9abffc3`) | `make-stage2-batches.py` +31 / −1 (2 Hadoop extension anchors + Cassandra's extension anchors as cross-system calibration rows); `append-ext-to-queue.py` 57 lines; stage-2 README +26. 9,990 units, 50 batches, all 26 anchors A in every batch: A 110 / B 272 / C 615 / D 8,993 | 17 fresh agents (stage-2 README); tokens not recorded |
| 2026-11-17 22:17 | stage 5 (`9b3a2d2ea`) | stage-5 playbooks written **once for both systems** (shared `stage5-oom-clue-find/`); Hadoop got only its data files (candidate list stub 9 lines, `coverage.csv`, JIRA report stub) and `PROCEDURE.md` +10 / −6 (stage 5 per batch) | not recorded |
| 2026-11-18 02:52 | Hadoop JIRA OOM survey (`b037b4fb2`) | survey of HADOOP, HDFS, YARN, MAPREDUCE: 961 issues (`jira-oom-survey.csv`), report 335 lines; two new clue patterns from it (CP-15 managed-entity state with no cap, CP-16 allocation sized by an unchecked setting; `oom-clue-patterns.md` +3 / −1). The only Hadoop-driven change to a shared method file in phase 1 | not recorded |
| 2026-11-24 – 2026-12-06 | stage-3/4/5 batches (`cd9e1cded` … `bbe360805`) | **nothing changed** in playbooks, template or queries; orders 6–65 filed in three batches. Only operational fixes: node changes in `environment-jingsong.md` | one agent per unit / case; tokens not recorded |
| 2026-12-03 12:38–12:54 | phase 2 setup (`84e04e988`, `0f7d5f4b8`) | **OOM-agent playbook, case template and verification protocol unchanged**; one Hadoop brief `OOM-exp/hadoop/node-requirements.md` (57 + 7 lines: nodes reused from phase 1, default deployment, 3-b levels for Hadoop, 3-a JIRA projects). Earlier, `ae39d1b81` (2026-11-23) had added the Hadoop JIRA projects to the shared stage 3-a instructions (1 line) | not recorded |
| 2026-12-03 12:51 | candidate triage (`052287fae`) | advisory triage of 187 Hadoop candidates (188 lines); same procedure as Cassandra's triages | not recorded |
| 2026-12-03 13:31 – 2026-12-05 16:31 | first phase-2 cases (`63ca9fa92` … `4c5eb8a95`) | C1 design filed 13:31; first Hadoop true positive (C1) filed 2026-12-05 16:31. No playbook change | one agent per case and stage; tokens not recorded |
| 2026-12-07 18:45 | folder merge (`e5445d77f`) | the per-person stage-3/4 folders merged into one (`jingsong/`, `yang/` kept as links); `status.py` +8 / −6, `PROCEDURE.md` +13 / −10. Bookkeeping, not a method change | not recorded |

## Summary (for PAPER-PLAN §3)

- **CodeQL query logic changed: 0 lines** in all six queries (only `@id`, description text and one `moduleDir` output
  column). System-specific code: a new scope library (88 lines vs Cassandra's 37) and a database build script (65
  lines, with one build fix).
- **Prompts / playbooks:** the stage-3 autonomous playbook and template were copied and their system-specific
  passages rewritten (+137 / −82 and +36 / −28 lines); stage-2, stage-4, stage-5 and all phase-2 method docs were used
  unchanged, plus a 64-line Hadoop node brief for phase 2. One method addition came from Hadoop data (clue patterns
  CP-15, CP-16).
- **Scripts:** stage-2 batch builder generalised once (+93 / −32, then +31 / −1); new per-system PROCEDURE, status and
  queue scripts (326 lines: 84 + 25 + 42 + 118 + 57); stage-4 node setup and environment notes (273 lines:
  101 + 14 + 20 + 97 + 21 + 20).
- **Calendar time** (commit times, upper bounds): repo restructure to stage 2 done ≈ 13 h (2026-11-03 23:39 →
  2026-11-04 12:46, overnight); to first stage-3/4 cases ≈ 2.7 days (2026-11-06 15:34); phase-2 brief to first
  verified true positive ≈ 2.2 days (2026-12-03 12:38 → 2026-12-05 16:31).
- **Tokens: not recoverable.** Agent counts are known only for stage 2 (8 agents for the `if` corpus, 17 for the
  extension).
- For comparison, the live HBase log records stage 1 to the end of stage-3 band A in one day (2026-12-07), with
  0 changed query lines and the playbook copied with 14 passages rewritten — after the Hadoop port had already
  generalised the scripts and the layout.
