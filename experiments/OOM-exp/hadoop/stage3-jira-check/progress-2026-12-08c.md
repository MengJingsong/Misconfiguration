# Progress — Hadoop stage 3-a / 3-b for U31 (2026-12-08)

Coordinator: one fresh subagent for 3-a and one for 3-b, each with its own private scratch folder, done as in
[`progress-2026-12-08b.md`](progress-2026-12-08b.md) (commit 49f17c7b3). Read-only JIRA; no confirm runs (no nodes in this
lane; recommended ones listed as owner calls). U31 (filed true positive in 29847f973) is the last unchecked Hadoop true
positive. The parent session commits and refreshes FLOWCHART / PAPER-PLAN.

Setup (pc63), unchanged:
- History clone `~/jira-s3/hadoop-history.git` (not re-fetched: `rel/release-3.4.2` = `eb4aeeff29f`, trunk head
  `4593f374309`, 2026-12-08 +0800).
- Pinned source `~/hadoop-3.4.2` (worktree at `rel/release-3.4.2`).
- JIRA REST reachable (HTTP 200, read only).

Scratch: `.../scratchpad/u31-3a/`, `.../scratchpad/u31-3b/` (private per agent); raw JSON only in `stage3-jira-check/U31/`.
The two agents ran at the same time (3-b told not to wait for the 3-a file).

`_INDEX.md`: at start the only uncommitted change is another session's row move (U12 row placed after B13; content
unchanged). Edit only the JIRA and Client cells of the U31 row, by exact string replacement on the current file.

Baseline `paper/results.py --check` before any edit: "Every row classified." (hadoop: 16 TP, 3-a checked 15, 3-b 15).
Note: results.py's JIRA vocabulary accepts only new / known-open / known-fixed (incomplete) / known-fixed (not in …) /
documented only; stage 1's prior art for U31 says `regression`, which would not classify (the 3-a agent was told to decide
on the merits and, if `regression`, to give the nearest parsed label for the cell as an owner call).

| Case | 3-a | 3-b |
|---|---|---|
| U31 | done: known-fixed (incomplete) (exact HADOOP-8986; `regression` on the merits, owner flag) | done: alone · any user name |

## Collected results
- 3-b: `alone · any user name` (READ on one legal 10,000-block file, own or anyone's; no heap condition; TB shows no `nofile` condition). Confirm recommended: ST-net (stock client over a LAN). Owner calls: ST-net, `nofile`, cross-case notes.
- 3-a: on the merits `regression` (exact HADOOP-8986, fix `12eb3b8abc0` in 3.4.2; HDFS-13665 `e27708c2daf` in 3.4.2 reintroduced it through `rv`; related HDFS-13665, HDFS-13399); 32 queries, 10 issues read, integrity 32/32; not documented. Index cell uses the nearest parsed label `known-fixed (incomplete) (exact: HADOOP-8986 …)`, flagged for the owner.
- `_INDEX.md`: JIRA and Client cells of the U31 row only (other rows checked unchanged against the start-of-session copy). Both READMEs updated.
- `paper/results.py --check` after: "Every row classified." (hadoop: 16 TP, 3-a checked 16, labels new 4 / known-open 4 / known-fixed (incomplete) 8, mentioned 12 = exact 2 + partial 10; 3-b alone 12 = unauthenticated client 3 + any user name 6 + job submitter 3, given 4).
