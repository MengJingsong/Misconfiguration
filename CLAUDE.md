# Repo instructions for Claude Code

## Agent limits for Jingsong's sessions (2026-12-06)

Applies when the user is Jingsong (Jingsong Meng: says "this is Jingsong", or works from `HANDOFF-Jingsong.md`);
**not** to Yang's sessions.

- At most **4 agents** at once (subagents doing node, stage or case work), counted across all of Jingsong's running
  sessions (the usage limit is per account): before starting agents, check `list_sessions` for another running session
  with agents and leave room for them.
- The session that starts an agent watches usage until its agents finish: as soon as it starts the first one, it
  schedules a self-reminder (`send_later`, every 20–30 min, re-armed while its agents run) that reads this session's
  latest `rate_limit_event` (`list_events` on its own session id; `five_hour` utilization).
- **5-hour ≥ 85%:** message each of its running agents to save its state (runs done, next step, draft amendments,
  detached driver PIDs) to its case's `logs/stage2-session-notes.md` (or the batch's notes file) and end its turn.
  Detached node drivers keep running. Schedule a check just after `resetsAt`; then resume the same agents by message
  and start queued work. Brief every new agent on this pause step.

## Hadoop capacity-enforcement-exp stage 3 and 4 (two people)

`capacity-enforcement-exp` was named `if-check-exp` until 2026-11-11; a request that uses the old
name means this experiment. The `experiments/if-check-exp` symlink was removed on 2026-11-16; a path
under `experiments/if-check-exp/` in an older record means the same path under `experiments/capacity-enforcement-exp/`.

If the user says "this is Yang" or "this is Jingsong" (any case) and asks about Hadoop capacity-enforcement-exp
(or if-check-exp) stage 3/4:

1. Read `HANDOFF.md`, that person's `HANDOFF-<Name>.md`, and
   `experiments/capacity-enforcement-exp/hadoop/PROCEDURE.md`. The Cassandra parts of the handoffs do not apply.
2. "start the next batch of N cases" → follow PROCEDURE.md section "Start the next batch of N" on
   that person's `queue.csv`. Use fresh subagents per unit, one source copy outside the repo.
   Do not touch the other person's folders or `stage2-ai-preprocessing/bands.csv`.
3. "summarize the result status" → run `experiments/capacity-enforcement-exp/hadoop/status.py <name>` and
   report per PROCEDURE.md.
4. Stage 4: **Yang** has a Hadoop stage-4 environment on the local node
   (`experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/yang/environment.md`, set up 2026-11-06).
   For Yang, run stage 4 for each case file of the batch per PROCEDURE.md step 5 (one fresh agent per
   case, run data on `/mydata/yang-s4/`, nothing left running). **First check the node:** if this is
   not the node in that `environment.md`, or `/mydata/yang-s4/hadoop-base` (the built distribution) is
   missing, set the node up per its §1–3 first (install JDK 8 + Maven if absent, `copy-source.sh`,
   full build with `YARN_IGNORE_ENGINES=true`, never resumed with `-rf`) and update its Node table
   (keep one environment, dated). **Jingsong** has a Hadoop stage-4
   environment on nodes `pc41` (the local node, shared with Yang), `pc39`, `pc29`
   (`experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/environment.md`, set up 2026-11-06):
   run stage 4 the same way, run data on `/mydata/jingsong-s4/`, one case per node at a time where possible
   (remote nodes via `ssh pcNN`); a node missing `/mydata/jingsong-s4/hadoop-base` is set up with
   `experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/setup-node.sh` (the Hadoop build;
   the root `setup-node.sh` is the separate SSH/GitHub node setup).
5. **Commit and push automatically** (no need to ask) when a batch finishes (stage 3, plus stage 4
   where it runs), and after any other change to that person's Hadoop files. Commit to `main` only
   the files of this work (that person's folders, their `HANDOFF-<Name>.md`, shared Hadoop docs you
   changed); leave unrelated working-tree changes uncommitted. `git pull --rebase --autostash origin main`
   before `git push origin main` (both people push to `main`). Report the commit hash.
   In the same commit, refresh the result numbers in `experiments/FLOWCHART.md` (arrow labels and §5.1) that the
   batch changed, per `experiments/CLAUDE.md` ("Keep `FLOWCHART.md` current"); a design change updates it too.
