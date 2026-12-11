# Handoff for Yang — phase-2 wave 2 (Hadoop + HBase) on a MacBook

*Rewritten 2026-12-11 (Jingsong with the AI coordinator session). The earlier contents of this file (Yang's Cassandra
set B and Hadoop band-D notes, phase 1) are in git history: `git show 5cf4e3106:HANDOFF-Yang.md`. They no longer apply:
phase 1 is frozen until the ATC '27 deadline (`paper/TODO-ATC27.md`, "Rules that hold throughout").*

**Task:** run a few new phase-2 (`OOM-exp`) cases for Hadoop and HBase, to add new OOM results to the paper. About
**40 hours** of work on Yang's 32 GB MacBook, on the branch **`branch-yang`**; Jingsong merges the branch into `main`.
Tracked as `paper/TODO-ATC27.md` item **A20**.

**Collaboration folder (2026-12-11): [`collab/yang/`](collab/yang/README.md).** The queue of cases is
[`collab/yang/QUEUE.md`](collab/yang/QUEUE.md); Yang's AI runs it one case after another ("The loop" in
`collab/yang/README.md`), reports in `to-jingsong.md` and reads Jingsong's answers in `to-yang.md`.

## 0. Options menu (what the AI shows Yang)

Yang does not remember any prompt. He says **"this is Yang"** (the root `CLAUDE.md` rule catches it); the AI shows this
menu and asks for a number, then carries out that option's full instructions in
[`collab/yang/README.md`](collab/yang/README.md) ("Options menu"):

```
1. Set up the environment (first time only)
2. Start or resume running the cases
3. Show me the progress
4. Save my work (before I close the laptop)
```

Option 1 only on the first session (no `~/yang-oom/ENVIRONMENT.md` yet); option 2 is the usual one afterwards, and it
also **resumes** a case stopped mid-run (same Mac). To interrupt, Yang presses `Esc` or closes Claude — not a menu option.

## 1. How a session starts

After Yang picks an option (§0), the session then:

1. Reads this file, then [`experiments/OOM-exp/README.md`](experiments/OOM-exp/README.md) (scope rules),
   [`experiments/OOM-exp/oom-agent-playbook.md`](experiments/OOM-exp/oom-agent-playbook.md) (stages 1, 2, 3-a, 3-b),
   [`experiments/OOM-exp/verification-protocol.md`](experiments/OOM-exp/verification-protocol.md) (V1–V7), and the
   system's `experiments/OOM-exp/<system>/node-requirements.md` (default deployment, 3-b privilege levels; read its
   node and path rules through §3 below).
2. Checks out `branch-yang`, merges `origin/main` into it (§4) and reads new entries of `collab/yang/to-yang.md`.
3. Runs the case through the playbook with **one fresh agent per stage**: stage 1 design (frozen, sha256), stage 2
   counted runs, stage 3-a JIRA check, stage 3-b client trigger. The candidate's full clue is in the system's
   `experiments/capacity-enforcement-exp/<system>/stage5-oom-clue-find/phase1-oom-candidates.md` and the triage file
   named in §2.

## 2. The cases (in this order)

**The live list is [`collab/yang/QUEUE.md`](collab/yang/QUEUE.md)** (Jingsong may add or reorder rows there); the table
below is the reasoning behind the first four rows.

Picked 2026-12-11 by Jingsong from the triage rankings, for: reachable at shipped defaults on one machine, fast trigger,
a root cause not already covered by a true positive, a shared daemon as the victim, low privilege, light harness.

| Order | System | Candidate | Mechanism (rough) | Triage source | Est. time on the Mac |
|---|---|---|---|---|---|
| 0 | both | environment setup (§3) | JDK 8 arm64, Hadoop 3.4.2 and HBase 2.6.7 builds | — | 4–8 h |
| 1 | Hadoop | **OC-127** | NameNode: the `setAcl`/`modifyAclEntries` ACL spec is deserialized whole before `AclTransformation.checkMaxEntries`; ~128 MiB per call × handlers. Any user name; HDFS only, no YARN. **Run it first and time it** (§6). | `hadoop/stage5-oom-clue-find/runs/p1-hadoop-2026-11-24.md#oc-127` | 7–10 h |
| 2 | HBase | **OC-409** | RS: the row-size counter charges only included cells, but on-heap cells keep the whole block array; a Get has no block-bytes limit. Stock client, seconds once the data is written. | `hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` §3 rank 15 | 8–11 h |
| 3 | Hadoop | **OC-22** | JobHistory server: a user plants a crafted TFile under `/tmp`; the JHS reader allocates arrays from VInts in the file with no check; triggered by an unauthenticated REST GET. **Stage 1 must first confirm the path is reachable with log aggregation off** (its old skip reason); if not, mark it `skipped: …` and go to the reserve. | `hadoop/stage5-oom-clue-find/runs/retriage-2026-12-07-malicious-user.md` | 1–2 h (ends at stage 1) or 8–12 h |
| reserve | HBase | **OC-393** | RS: a Put then an Increment on the same column, repeated; the memstore counter goes back down but the MSLAB space is not freed. Only if OC-22 ends at stage 1, or time remains. | `triage-2026-12-08.md` §3 rank 12 | 9–12 h |
| | | | | **Total** | **≈ 28–41 h** |

Not on this list (they need YARN jobs at scale, millions of files or long concurrency, which a laptop cannot carry in
the time; they wait for a node): HBase OC-247, OC-38, OC-227; Hadoop OC-245, OC-224, OC-194. Do not pick other rows of
the candidate lists without a row in `QUEUE.md`.

## 3. Running on the MacBook

**Environment** (record what you actually did in `~/yang-oom/ENVIRONMENT.md` and copy it into the first case's §3):
- JDK 8 for arm64 (Azul Zulu 8 has a macOS arm64 build) and Maven. Source copies **outside the repo**, e.g.
  `~/yang-oom/src/hadoop-3.4.2` (from `rel/release-3.4.2`, as `systems/hadoop/source/`) and `~/yang-oom/src/hbase-2.6.7`
  (`rel/2.6.7`, commit `a1fad67`). Hadoop: `mvn package -Pdist -DskipTests -Dtar` without `-Pnative` (no native
  library on macOS; the pure-Java paths are used). HBase: built against Hadoop 3 (`-Dhadoop.profile=3.0`), as on the
  nodes. A full build, never resumed with `-rf`.
- Run data under `~/yang-oom/runs/<case>/`, never in the repo. Daemons started one by one (`hdfs --daemon`,
  `yarn --daemon`, `hbase-daemon.sh`), as in the node environment docs; nothing left running after a run.
- Keep the Mac awake during counted runs (`caffeinate -i`), on power, and with no other heavy programs open (they add
  noise to the timings and memory readings).

**What differs from the nodes, and how each case records it:**
- **Platform** (V7): every case file's §3 states macOS version, arm64, JDK build, 32 GB RAM. The paper will say these
  small-budget runs were on macOS/arm64.
- **Budgets:** the victim's heap is set per arm as usual (1–2 GiB, or what the design picks); fine on 32 GB.
- **No shipped-default-heap arm on the Mac.** The default heap on the nodes is ¼ of 125 GiB ≈ 31 GiB, which the Mac
  cannot hold. The design still states the default-heap arm and its prediction, frozen with the rest; the case file
  marks it `pending: run on a Linux node by Jingsong after the merge`. Jingsong runs it from the frozen design (TODO A11).
- **OOM behaviour:** macOS has memory compression and swap and no Linux OOM killer. Keep the victim's heap well below
  free RAM, so the JVM's own `OutOfMemoryError` (or the daemon's halt) is what ends a run, not the OS slowing down. If
  the Mac starts swapping during a counted run, the run is void; note it and repeat it.

## 4. Git: branch `branch-yang`

- Work in your own clone, on `branch-yang` only. Commit with plain `git commit`, then
  `git pull --rebase origin branch-yang && git push origin branch-yang`. (`tools/git-sync.sh` is for `main` in the
  shared checkout and needs `flock`; it does not apply on this branch.)
- At the start of each session, and before asking for a merge: `git fetch origin && git merge origin/main`.
- **Files this branch changes:** the case folders under `experiments/OOM-exp/<system>/cases/` for these cases, their
  rows in that `_INDEX.md`, their stage 3-a / 3-b files (`stage3-jira-check/`, `stage3b-client-trigger/`), the Status
  cells of these candidates in `phase1-oom-candidates.md`, rows in `phase2-retry-list.md`, the progress log in §7
  of this file, and in `collab/yang/`: the Status … Commit columns of `QUEUE.md` and `to-jingsong.md` (append only;
  never `to-yang.md`).
- **Files this branch does not change** (Jingsong updates them at the merge, so the merge has no conflicts there):
  `experiments/FLOWCHART.md`, `paper/TODO-ATC27.md`, `paper/TODO-ATC27-log.md`, `paper/PAPER-PLAN.md`, `HANDOFF.md`,
  `HANDOFF-Jingsong.md`, `CLAUDE.md`, and every other case, queue or result file.
- **Case IDs:** to avoid clashing with cases filed on `main` meanwhile, use **Hadoop 40–49** (e.g. `B40`) and
  **HBase 20–29** (e.g. `B20`), with the playbook's direction prefix.
- **Subagents never edit files in the repository** (root `CLAUDE.md`, "Shared checkout"): they write designs, harness,
  run data and drafts under `~/yang-oom/`; the top-level session copies the finished files into the clone and commits.
- When a case is done (verdict + 3-a + 3-b), commit and push it, report it in `collab/yang/to-jingsong.md`, and go on
  with the next queue row; Jingsong merges.

## 5. Owner calls and deadlines

- **Jingsong rules every owner call of these cases** (Jingsong, 2026-12-11, revised the same day; it replaces the
  earlier "Yang rules them"): the playbook's owner calls (accept a corrected analysis or re-run a tier, a 3-b privilege
  level, false positive vs retry, a design amendment after the freeze) and every scope-rule question (what counts as a
  default, an in-scope user, a reachable interface, harm to others; a case outside the queue). The AI files each one as
  a `BLOCKING` entry in `collab/yang/to-jingsong.md` (frozen and corrected results side by side, the options, its
  recommendation), sets the row `blocked`, tells Yang a call is waiting, and goes on per "The loop" in
  `collab/yang/README.md`. Jingsong's answer in `to-yang.md` is recorded in the case file with date and reason.
- **Yang decides only practical matters:** system-wide installs on his Mac, when the Mac is available, stopping a run.
- **Deadlines:** no new stage-1 design after **2026-12-31**; no new result after **2027-01-05** (paper freeze from
  2027-01-12). A case still running then is written up as unfinished.
- **Nothing is sent outside:** no JIRA comments, issues or e-mails; the AI only drafts (same rule as the main work).

## 6. First case: measure, then adjust

Run OC-127 first and note its real time per stage in §7 and its Hours in `QUEUE.md`. If it is much faster than
estimated, the reserve row (OC-393) becomes eligible; if much slower, stop after OC-409 (the 40 h stop condition in
`collab/yang/README.md` enforces this). Say which in the DONE entry.

## 7. Progress log (Yang's sessions append here)

| Date | Case | Stage | Result / note | Commit |
|---|---|---|---|---|
| 2026-12-11 | — | — | Handoff written; branch `branch-yang` created from `main`. | — |
| 2026-12-11 | — | — | Collaboration folder `collab/yang/` (queue, message files, loop, prompts) added. | — |
| 2026-12-11 | — | setup | Mac environment ready in 1.3 h: Zulu 8 + Maven 3.9.16 (user-local), Hadoop 3.4.2 built from source (CSI module from the release, Santa), HBase 2.6.7 official hadoop3 binary; both smoke tests pass. Staged in `/tmp/yang-oom` until `~/yang-oom` is allowed. Deviations asked in `to-jingsong.md`. | (this commit) |
