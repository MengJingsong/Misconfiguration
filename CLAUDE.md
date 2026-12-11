# Repo instructions for Claude Code

## Hadoop capacity-enforcement-exp stage 3 and 4 (two people)

`capacity-enforcement-exp` was named `if-check-exp` until 2026-11-11; a request that uses the old
name means this experiment. The `experiments/if-check-exp` symlink was removed on 2026-11-16; a path
under `experiments/if-check-exp/` in an older record means the same path under `experiments/capacity-enforcement-exp/`.

**Yang since 2026-12-11:** Yang runs phase-2 (`OOM-exp`) wave 2 for Hadoop and HBase on his MacBook, on the branch
`branch-yang`, per [`HANDOFF-Yang.md`](HANDOFF-Yang.md) (cases, Mac setup, git and owner-call rules there); Jingsong
merges the branch into `main`. For Yang, follow that file; the Yang parts of steps 1–5 below (queue-d, stage 4 on
the local node, commits to `main` with `tools/git-sync.sh`) are paused with phase 1.

**When the user just says "this is Yang"** (any case; with or without "list my options", "what can I do", etc.),
do not start the phase-1 stage-3/4 flow below and do not ask for more detail. Read the **Options menu** at the top of
[`HANDOFF-Yang.md`](HANDOFF-Yang.md) (and the matching full instructions in
[`collab/yang/README.md`](collab/yang/README.md)) and reply with the numbered menu, one short line each, then ask him
to pick a number. When he answers with a number (or the gist of one), carry out that option's full instructions. He
does not need to type or remember any prompt; the number is enough.

If the user says "this is Yang" or "this is Jingsong" (any case) and asks about Hadoop capacity-enforcement-exp
(or if-check-exp) stage 3/4:

1. Read `HANDOFF.md`, that person's `HANDOFF-<Name>.md`, and
   `experiments/capacity-enforcement-exp/hadoop/PROCEDURE.md`. Since 2026-12-07 the Hadoop stage-3 and stage-4 folders
   are one folder each (`stage3-ai-deep-read/`, `stage4-runtime-verification/`; the old `jingsong/` and `yang/`
   paths are links to it). That person's queue is `stage3-ai-deep-read/queue-abc.csv` (Jingsong) or `queue-d.csv` (Yang). The Cassandra parts of the handoffs do not apply.
2. "start the next batch of N cases" → follow PROCEDURE.md section "Start the next batch of N" on
   that person's queue file. Use fresh subagents per unit, one source copy outside the repo.
   Do not touch the other person's queue file, cases or node run data, or `stage2-ai-preprocessing/bands.csv`.
3. "summarize the result status" → run `experiments/capacity-enforcement-exp/hadoop/status.py <name>` and
   report per PROCEDURE.md.
4. Stage 4: **Yang** has a Hadoop stage-4 environment on the local node
   (`experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/environment-yang.md`, set up 2026-11-06).
   For Yang, run stage 4 for each case file of the batch per PROCEDURE.md step 5 (one fresh agent per
   case, run data on `/mydata/yang-s4/`, nothing left running). **First check the node:** if this is
   not the node in that `environment-yang.md`, or `/mydata/yang-s4/hadoop-base` (the built distribution) is
   missing, set the node up per its §1–3 first (install JDK 8 + Maven if absent, `copy-source.sh`,
   full build with `YARN_IGNORE_ENGINES=true`, never resumed with `-rf`) and update its Node table
   (keep one environment, dated). **Jingsong** has a Hadoop stage-4
   environment on nodes `pc41` (the local node, shared with Yang), `pc39`, `pc29`
   (`experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/environment-jingsong.md`, set up 2026-11-06):
   run stage 4 the same way, run data on `/mydata/jingsong-s4/`, one case per node at a time where possible
   (remote nodes via `ssh pcNN`); a node missing `/mydata/jingsong-s4/hadoop-base` is set up with
   `experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/setup-node.sh` (the Hadoop build;
   the root `setup-node.sh` is the separate SSH/GitHub node setup).
5. **Commit and push automatically** (no need to ask) when a batch finishes (stage 3, plus stage 4
   where it runs), and after any other change to that person's Hadoop files. Commit to `main` only
   the files of this work (that person's case, results and queue files in the merged Hadoop folders, their `HANDOFF-<Name>.md`, shared Hadoop docs you
   changed); leave unrelated working-tree changes uncommitted. Commit and push with `tools/git-sync.sh`
   (see "Shared checkout" below; both people push to `main`). Report the commit hash.
   In the same commit, refresh the result numbers in `experiments/FLOWCHART.md` (arrow labels and §5.1) that the
   batch changed, per `experiments/CLAUDE.md` ("Keep `FLOWCHART.md` current"); a design change updates it too.

## Shared checkout: subagents and git (rule, owner; 2026-12-10)

Several sessions and their subagents work in this one checkout at the same time. On 2026-12-10 a `git pull --rebase
--autostash` failed to put its autostash back because a subagent edited a file during the pull; the left-over
`.git/rebase-merge` blocked every session's pull until it was cleared by hand. Two rules:

1. **Subagents never edit files in the repository.** A subagent (worker, reviewer, run agent) writes its harness, run
   data and drafts outside the repo (e.g. `~/<task>/`, the node's `/mydata/...`); the session that launched it copies
   the finished files into the repo just before it commits. Only a session's own top-level conversation edits repo files.
2. **Commit and push only with [`tools/git-sync.sh`](tools/git-sync.sh)**:
   `tools/git-sync.sh -m "subject" -m "body" -- PATH...` commits only PATH..., then pulls with rebase and pushes `main`
   under a lock shared by all sessions; with no arguments it only syncs. It clears a stale rebase left by an
   interrupted pull (saving its autostash to the stash list, never dropping it) and refuses to touch a real rebase in
   progress. Where any older document (HANDOFFs, PROCEDUREs, the TODO rules) says `git pull --rebase ...` before
   `git push`, use this script instead. If it prints a WARNING about an orphaned autostash, tell the user and the
   session that owns those changes.

## Keep `paper/TODO-ATC27.md` current (rule, owner; 2026-12-08)

[`paper/TODO-ATC27.md`](paper/TODO-ATC27.md) is the ATC '27 task list (numbered owner items O1…, AI items A1…) with a
status mark per item. Any session that finishes, advances or blocks one of its items updates that item **in the same
commit** as the work: status mark, ticked sub-items, the item's one "Latest" line (date + commit or file, no result
numbers), the overview table and the "as of" date; and it appends one dated entry to that item's section of
[`paper/TODO-ATC27-log.md`](paper/TODO-ATC27-log.md) (append only; details go there, not in the task list; since 2026-12-09).
Rules at the top of the task list. Edit only the lines of the item you worked on; never renumber.
If a commit touches none of its items, leave the file alone.
