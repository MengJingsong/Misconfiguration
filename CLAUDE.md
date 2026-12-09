# Repo instructions for Claude Code

## Hadoop capacity-enforcement-exp stage 3 and 4 (two people)

`capacity-enforcement-exp` was named `if-check-exp` until 2026-11-11; a request that uses the old
name means this experiment. The `experiments/if-check-exp` symlink was removed on 2026-11-16; a path
under `experiments/if-check-exp/` in an older record means the same path under `experiments/capacity-enforcement-exp/`.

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
   changed); leave unrelated working-tree changes uncommitted. `git pull --rebase --autostash origin main`
   before `git push origin main` (both people push to `main`). Report the commit hash.
   In the same commit, refresh the result numbers in `experiments/FLOWCHART.md` (arrow labels and §5.1) that the
   batch changed, per `experiments/CLAUDE.md` ("Keep `FLOWCHART.md` current"); a design change updates it too.

## Keep `paper/TODO-ATC27.md` current (rule, owner; 2026-12-08)

[`paper/TODO-ATC27.md`](paper/TODO-ATC27.md) is the ATC '27 task list (numbered owner items O1…, AI items A1…) with a
status mark per item. Any session that finishes, advances or blocks one of its items updates that item **in the same
commit** as the work: status mark, ticked sub-items, the item's one "Latest" line (date + commit or file, no result
numbers), the overview table and the "as of" date; and it appends one dated entry to that item's section of
[`paper/TODO-ATC27-log.md`](paper/TODO-ATC27-log.md) (append only; details go there, not in the task list; since 2026-12-09).
Rules at the top of the task list. Edit only the lines of the item you worked on; never renumber.
If a commit touches none of its items, leave the file alone.
