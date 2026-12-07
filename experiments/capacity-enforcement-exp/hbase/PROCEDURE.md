# HBase capacity-enforcement-exp — stage 3 procedure (Jingsong)

One queue, one method. Created 2026-12-07 from the Hadoop [`../hadoop/PROCEDURE.md`](../hadoop/PROCEDURE.md); the steps
are the same, only paths and the source change.

| | Queue | Units |
|---|---|---|
| **Jingsong** | [`stage3-ai-deep-read/jingsong/queue.csv`](stage3-ai-deep-read/jingsong/queue.csv), bands A, B, C in that order (`if` and extension units together) | 886 (18 anchors) |

Band D (9,555 units) is not queued. Source: `systems/hbase/source/` (`rel/2.6.7`). Method docs:
`../stage3-ai-deep-read/`, and the HBase [`stage3-ai-deep-read/playbook-autonomous.md`](stage3-ai-deep-read/playbook-autonomous.md)
and [`stage3-ai-deep-read/_TEMPLATE-autonomous.md`](stage3-ai-deep-read/_TEMPLATE-autonomous.md) (the Hadoop ones with the
system-specific parts rewritten for HBase 2.6.7).

## "Start the next batch of N" (what the AI does)

1. Read `queue.csv`; take the next **N** units with `case_file` empty, skipping `anchor=yes` rows, in `order`. If the
   next rows are not N, say so. Never skip or reorder rows.
2. **Source copy outside the repo** (so agents cannot read other cases): `rsync -a systems/hbase/source/ ~/hbase-2.6.7/`
   (once per machine).
3. **Stage 3, one fresh agent per unit**, working in that copy: give the agent the HBase playbook and template (copied
   outside the repo) and the target as `file:line` only. For a helper unit, the target is the comparison line inside the
   helper method (found with `grep -n`); for an extension unit (`E:<path>:<line>#n`, `C:<path>:<line>#n`) the uid's
   `file:line`; for a verdict unit (`E:verdict:<Type.method()>`) the method's comparison line, found with `grep -n`.
   Output `cases/<stem>--autonomous.md`; stem `<constraint>-<method>-<operand>`, `-2` if taken. Add the `_INDEX.md`
   row and its sha256 (§2), fill `case_file` and `estimate` in the queue.
4. Stage 3 never changes `bands.csv` (stage 2's record).
5. **Stage 4** needs an HBase stage-4 environment: it now exists,
   [`stage4-runtime-verification/jingsong/environment.md`](stage4-runtime-verification/jingsong/environment.md) (nodes
   `pc75`, `pc99`, set up 2026-12-07; run data on `/mydata/jingsong-s4-hbase/`). **Stage 5** (OOM clue find) follows stage 4 as for Hadoop,
   once an HBase candidate list exists.
   A case left undetermined or weak, or whose verdict hinged on a design defect, goes on an HBase retry list
   (`stage4-runtime-verification/retry-list.md`, created with its first row) per
   [`../stage4-runtime-verification/redesign-playbook.md`](../stage4-runtime-verification/redesign-playbook.md) (added 2026-12-07).
6. Report: units processed, case files created, estimates, what is next. Then **commit and push to `main`** (only this
   work's files; `git pull --rebase --autostash origin main` first) and report the commit hash. The same commit refreshes
   the HBase numbers in `experiments/FLOWCHART.md` (rule in `experiments/CLAUDE.md`), and adds a line to
   [`portability-log.md`](portability-log.md) (time, agents, tokens, anything that had to change for HBase).

## "Summarize the result status"

Run `experiments/capacity-enforcement-exp/hbase/status.py jingsong` and report its output verbatim, then add the latest
case files since the last commit (`git log`), anything blocked, and the next queue position.
