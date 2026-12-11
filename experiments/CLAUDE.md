# Rules for work under `experiments/`

## Keep `FLOWCHART.md` current: design and result numbers (rule, owner; 2026-11-17, widened 2026-11-23)

[`FLOWCHART.md`](FLOWCHART.md) is the map of what `capacity-enforcement-exp` (phase 1) and `OOM-exp`
(phase 2) do, how they hand work to each other, and **what each step has produced so far**. It applies to **both
experiments and both systems** (Cassandra, Hadoop), whoever does the work (owner, Yang, Jingsong, any agent or
workflow). **Whenever a commit under `experiments/` changes the design or changes a result number, update
`FLOWCHART.md` in the same commit.**

**1. Design change** → update the affected rows in sections 2–4, the Mermaid chart in section 5 (nodes and arrows;
**step name** in each chart node, plus, where work is left at that step, one second line `left: …` after `<br/>` with the open count as Cassandra/Hadoop, taken from the 5.1 "+ left" terms and never an in-progress count (owner, 2026-11-24); descriptions go in sections 2–4), and add one dated line to the change log
(section 6).
- *Counts as a design change:* a step, stage, agent, playbook, template section, mode, option or rule added,
  removed, renamed or rerouted; a list or table that one step writes and another reads (lead lists, queues, link
  tables, indexes); a status or label vocabulary; who decides or who queues; a hand-off between the experiments; a
  lead source.
- *Does not count:* typo or wording fixes that leave the method the same.

**2. Result-number change** → refresh the affected arrow labels and box `left:` lines in the chart, the results snapshot (section 5.1) and the open work (section 5.2),
with the "as of" date. No change-log line is needed.
- *Counts:* anything the chart or 5.1 counts — new case files or verdicts at any stage (phase-1 stages 1–5, a
  Yang/Jingsong batch, a phase-2 wave, stage 3-a/3-b labels), stage-4 outcome classes, candidate or retry-list status
  counts, JIRA report or clue-pattern counts.
- *How:* recompute from the data files (`_INDEX.md`, set CSVs, `bands.csv`, `coverage.csv`, candidate and retry lists,
  `hadoop/status.py`), not from READMEs or handoffs. Arrow labels are written **Cassandra/Hadoop** (`–` = not
  started).

If nothing in the page needs to change, say so in the commit message. After editing the chart, check that it still
parses (every node ID defined once, labels quoted, no `<`/`>` in labels except the `<br/>` before a box's `left:` line, arrows use `-->`, `-.->` or `-->|label|`).

## Paper result numbers come only from `paper/results.py` (rule, owner; 2026-12-07, changed 2026-12-09)

When a commit changes a **phase-2 (`OOM-exp`) result number** (a verdict, a stage 3-a label, a stage 3-b level, a new
`_INDEX.md` row), run [`paper/results.py --check`](../paper/results.py) in the same commit: it computes the paper's
tables from the `_INDEX.md` files and exits non-zero, listing any row it cannot classify (fix the row's wording to the
index vocabulary, not the script). Since 2026-12-09 **PAPER-PLAN holds no copied numbers** (§3, §4, §7 link to
`results.py`; the old snapshots are archived in its Appendix A, not maintained), so do not refresh or re-add numbers
there; progress goes to [`paper/TODO-ATC27.md`](../paper/TODO-ATC27.md) and FLOWCHART §5 per their own rules.
**The paper draft takes these numbers as macros** (owner, 2026-12-11): once such a commit is pushed (`tools/git-sync.sh`),
run [`paper/draft/overleaf-sync.sh`](../paper/draft/overleaf-sync.sh); it regenerates `numbers.tex` and pushes it to the
paper repository (`atc27-paper`, edited in Overleaf), and does nothing when no macro changed. Tell the owner to click
"Pull GitHub changes into Overleaf". Results on `branch-yang` count only after the merge into `main`; from the A14
freeze (2027-01-12) on, sync only when the owner decides. Details: [`paper/draft/README.md`](../paper/draft/README.md).
