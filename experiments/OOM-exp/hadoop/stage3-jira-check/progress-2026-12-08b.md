# Progress — Hadoop stage 3-a / 3-b for U11, U12, B13, B30 (started 2026-12-07)

Coordinator: one fresh subagent per case per stage (owner approval 2026-12-07), done as in
[`progress-2026-12-08.md`](progress-2026-12-08.md) (commit f9b080587). Read-only JIRA; no confirm runs (no nodes in this
lane; recommended ones listed as owner calls). The parent session commits and refreshes FLOWCHART / PAPER-PLAN.

Setup (pc63), unchanged from the 2026-12-07 batch:
- History clone `~/jira-s3/hadoop-history.git` (not re-fetched: `rel/release-3.4.2` = `eb4aeeff29f`, trunk head
  `4593f374309`, 2026-12-08 +0800).
- Pinned source `~/hadoop-3.4.2` (worktree at `rel/release-3.4.2`).
- JIRA REST reachable (HTTP 200, read only).

Scratch: every agent gets its own private folder under the session scratchpad
(`.../scratchpad/<id>-3a/`, `.../scratchpad/<id>-3b/`) and writes raw JSON only into its own `stage3-jira-check/<ID>/`.

`_INDEX.md`: at start the only uncommitted change is another session's row move (U12 row placed after B13; content
unchanged). Edit only the JIRA and Client cells of the U11, U12, B13, B30 rows, by exact string replacement on the
current file.

| Case | 3-a | 3-b |
|---|---|---|
| U11 | done: known-open (partial YARN-1551) | done: alone · unauthenticated client (code; job submitter verified) |
| U12 | done: known-fixed (incomplete) (partial YARN-65, YARN-1546) | done: alone · job submitter |
| B13 | done: known-fixed (incomplete) (partial YARN-8609) | done: given NM heap ≤ 2 GiB · job submitter |
| B30 | done: known-fixed (incomplete) (partial HDFS-5788) | done: given NN heap ≤ 16 GiB · any user name |

On resume: a case whose `<ID>.md` exists in `stage3-jira-check/` and ends with its query log is done for 3-a; a case whose
`<ID>.md` exists in `stage3b-client-trigger/` is done for 3-b. Re-launch only the missing ones. 3-b for a case starts
after its 3-a file exists (the 3-b file cites it).

## Collected results
- 2026-12-07: wave 1, four 3-a agents launched in parallel (briefs `scratchpad/p3a-<ID>.txt`, from template
  `brief3a-b.txt`). 3-b briefs ready (`scratchpad/p3b-<ID>.txt`, from the previous batch's `brief3b.txt` plus private
  lowercase scratch dirs and per-case consistency notes); each 3-b starts when its 3-a file is written.
- Baseline `paper/results.py --check` before any edit: "Every row classified." (hadoop: 15 TP, 3-a checked 11, 3-b 11).
- Note: results.py's JIRA vocabulary accepts only new / known-open / known-fixed (incomplete) / known-fixed (not in …) /
  documented only; a `known-wontfix / by design` or `regression` label would not classify (flag if it arises).
- B30 3-a: `known-fixed (incomplete) (partial: HDFS-5788)`; 30 queries, 17 issues read; integrity checked by the agent; not documented. Flags: stage 1 said `new` (HDFS-5788 related); kept partial to match S1/B9 (all three move together); HDFS-13616 could be partial (label unchanged).
  Cell: [known-fixed (incomplete) (partial: HDFS-5788, location budget per listing, in 3.4.2); trunk unchanged; not documented](../stage3-jira-check/B30.md)
  README: | [B30](B30.md) | known-fixed (incomplete) | HDFS-5788 (location budget, fixed 2.3.0, in 3.4.2, per listing not per batched call; partial); related HDFS-13616, HDFS-985, HDFS-202, HDFS-5517, HDFS-16986, HDFS-16044, HADOOP-8942 (open); trunk unchanged; not documented |
- B30 3-b launched (p3b-B30.txt).
- B13 3-a: `known-fixed (incomplete) (partial: YARN-8609)` (Duplicate → YARN-3998 `0f25a1bb52b` and YARN-5576 `e6fcfe28e30`, both in 3.4.2; cap counts characters after the whole message is built); 30 queries, integrity passed; not documented. Flags: if YARN-8609 related for T1 → `new (related only: YARN-8609, YARN-11457, YARN-2934, YARN-499)`; stage 1's `jira/q13–q17.json` in the case folder do not match its query table (look overwritten by a sibling agent; left alone).
  Cell: [known-fixed (incomplete) (partial: YARN-8609 → YARN-3998/YARN-5576 cap in 3.4.2); trunk unchanged; not documented](../stage3-jira-check/B13.md)
  README: | [B13](B13.md) | known-fixed (incomplete) | YARN-8609 (Duplicate → YARN-3998 cap, in 3.4.2; partial, T7S holder); related YARN-11457 (open), YARN-2934, YARN-499, YARN-11703/12009, HADOOP-12502; trunk unchanged; not documented |
- B13 3-b launched.
- U11 3-a: `known-open (partial: YARN-1551)` (open; review asked for a kill-reason hard limit, never committed); arms: YARN-1547 (A-UNREG, Patch Available), YARN-6285 (A-LIST, Patch Available), YARN-6125/6967 in 3.4.2 (length only); 33 queries, 18 issues, integrity passed; not documented. Flags: stage 1 had YARN-1551 related → `new` if related (unless arms count); YARN-6285 could be related.
  Cell: [known-open (partial: YARN-1551 open; arms: YARN-1547, YARN-6285 open; YARN-6125/6967 in 3.4.2, length only); trunk unchanged; not documented](../stage3-jira-check/U11.md)
  README: | [U11](U11.md) | known-open | YARN-1551 (open; partial, review asked for a kill-reason hard limit, never committed), YARN-1547 / YARN-6125/6967 (A-UNREG; open / in 3.4.2, length only), YARN-6285 (A-LIST; open); related YARN-3692, YARN-1545/1546, YARN-65, YARN-4464, YARN-7150; trunk unchanged; not documented |
- U11 3-b launched.
- U12 3-a: `known-fixed (incomplete) (partial: YARN-65, exact for T-done; partial: YARN-1546 open)` (YARN-65 fix `06e5a7b5cf1` in 3.4.2 clears only the PB builder; dup YARN-6524); 31 queries, 19 issues, integrity passed; not documented. Flags: stage 1 said `new`; if judged on the pending arm only (completed-app residue split off as OC-270) and YARN-65 related → `known-open (partial: YARN-1546)`, `new` if YARN-1546 also related; YARN-1546 partial vs related (U3 rated it related).
  Cell: [known-fixed (incomplete) (partial: YARN-65, fix in 3.4.2 clears only the PB builder, exact for T-done; partial: YARN-1546 open); trunk unchanged; not documented](../stage3-jira-check/U12.md)
  README: | [U12](U12.md) | known-fixed (incomplete) | YARN-65 (fixed 2.9.0, in 3.4.2, stale proto keeps AM spec; partial, exact for T-done; dup YARN-6524), YARN-1546 (open; partial); related: YARN-8972 (Router only), YARN-3934, YARN-5006, YARN-7386, YARN-5028; not documented |
- U12 3-b launched. All four 3-a done.
- 3-a README updated (15 checked; new 4, known-open 4, known-fixed (incomplete) 7; mentioned 11 = exact 1 + partial 10; documented 0; owner flags for the batch). Coordinator integrity check: all q<N>.json totals in U11/U12/B13/B30 match their query-log rows; no foreign files.
- B30 3-b: given NameNode heap ≤ 16 GiB · any user name (12 GiB for the holder alone; attacker cannot scale: ≤ 10,000 blocks/file, 100 paths/call, 10 handlers; anyone's traversable 10,000-block file suffices, no READ check on a file path, `FSDirStatAndListingOp.java:57,76-79`; no HTTP route). Confirm: not worthwhile for the level; optional R3-def (default heap, replication 3 on 3 DNs; could make it `alone`) and RO-8G (another user's mode-600 file). Owner calls: ≤ 16 vs ≤ 12 GiB; given vs alone; block locations of unreadable files exposed (outside OOM-exp).
  Cell: [given NameNode heap ≤ 16 GiB (12 GiB for B30's holder alone) · any user name (one legal 10,000-block file, own or anyone's traversable, 10 batched calls; any principal, no grant, under Kerberos); active NameNode: all HDFS users lose RPC service during and mostly after the attack, exit 1/3 at 16 GiB; file persists, repeatable after restart or failover](../stage3b-client-trigger/B30.md)
  README: | [B30](B30.md) | given NameNode heap ≤ 16 GiB | any user name | given NameNode heap ≤ 16 GiB (≤ 12 GiB for B30's holder alone) · any user name; active NameNode, service lost during and mostly after the attack, exit 1/3 at 16 GiB; anyone's traversable 10,000-block file suffices (no READ check), file persists so repeatable |
- (after the early hand-back) B13 3-b: given NodeManager heap ≤ 2 GiB · job submitter (T1 ran at 2 GiB only; B8/B9 precedent; nothing caps the holder, 7 simultaneous failures might pass the 30 GiB default by arithmetic, not run). Confirm recommended: T1-2G with a victim user's long job on the same NM; optional T1 at 4 GiB (1.6 M files) or 7 simultaneous failures at the default heap. Owner calls: heap as condition vs budget (→ `alone · job submitter`); victim run; no-userInfo fallback follows U6's call; OC-245 (anonymous REST listing) stays open.
  Cell: [given NodeManager heap ≤ 2 GiB · job submitter; NodeManager exits (halt -1) 2/3, its node's containers and shuffle outputs lost for all tenants, else caught OOM after ≈ 2 min GC stall; repeatable per NM; untested above 2 GiB](../stage3b-client-trigger/B13.md)
  README: | [B13](B13.md) | given NodeManager heap ≤ 2 GiB | job submitter | given NodeManager heap ≤ 2 GiB · job submitter; NodeManager exits (halt -1) 2/3 at 2 GiB, every tenant's containers and shuffle outputs on the node lost; else caught launcher OOM after ≈ 2 min GC stall; repeatable per NM; untested above 2 GiB |
- Parent asked to continue and finish (after the early hand-back).
- U11 3-b: alone · unauthenticated client (REST as dr.who: kill verified in A-REST, submit by code `RMWebServices.java:345-358,1862,1887`; T arms verified as job submitter). Confirm recommended: A-REST-full (T-2G with new-application, unmanaged-AM submit and kill all over REST as dr.who, plus victim probe; ≈ 5 min). Owner calls: accept the code-based level or keep job submitter until A-REST-full (as C5); do T arms count as (confirmed) at job submitter (as U3); nameless-RPC fallback applies on the RM too; A-REC crash loop inferred.
  Cell: [alone · unauthenticated client (REST as dr.who: kill verified in A-REST, submit by code; T arms ran as job submitter); RM exits (YARN down, every user's applications forgotten with recovery off), repeatable per restart; any principal, no grant, under Kerberos](../stage3b-client-trigger/U11.md)
  README: | [U11](U11.md) | alone | unauthenticated client (REST as dr.who; kill verified in A-REST, submit by code; job submitter verified) | alone · unauthenticated client; RM exits (YARN down, every user's applications forgotten with recovery off), repeatable per restart; A-LIST (OC-237) unauthenticated over REST (verified), A-UNREG job submitter; any principal, no grant, under Kerberos |
- U12 3-b: alone · job submitter (own submit-and-kill, T-done-2G 3/3, needs no queueing, `ApplicationACLsManager.java:105-107,127-131`; AM share counts the whole queue, `AbstractLeafQueue.java:862-891`, so the attacker's own app can hold it). Confirm recommended: (a) T-self-def (submit-and-kill at the shipped default heap, no other user's app); (b) A-REST as dr.who at 2 GiB. Owner calls: lower to unauthenticated client (REST dr.who by code; a killed REST app keeps only its decoded env); U6 no-userInfo fallback applies.
  Cell: [alone · job submitter (any claimed name under simple, ACLs off; own submit-and-kill, no other user needed); RM heap filled by 8 (2 GiB) to 137 (30 GiB) apps, RM stops serving or exits, restart forgets every app, repeatable; any principal under Kerberos; REST as dr.who lower by code, not run](../stage3b-client-trigger/U12.md)
  README: | [U12](U12.md) | alone | job submitter | alone · job submitter; RM heap filled by the attacker's own retained launch contexts (8 apps at 2 GiB, 136–137 at 30 GiB), RM stops serving or exits, restart forgets every app, repeatable; any principal under Kerberos; unauthenticated (REST dr.who) by code only |
- All four 3-b done. Next: 3-b README, `_INDEX.md` cells (4 rows), results.py --check.
- DONE 2026-12-07: 3-b README (15/15; alone 11 = unauthenticated client 3, any user name 5, job submitter 3; given 4; recommended confirms 8), `_INDEX.md` JIRA and Client cells on U11, U12, B13, B30 only (checked against a snapshot: only cells 9-10 of those 4 rows changed; the other session's U12 row move left as is), `paper/results.py --check`: "Every row classified." (hadoop 15 TP, 3-a 15, 3-b 15).
