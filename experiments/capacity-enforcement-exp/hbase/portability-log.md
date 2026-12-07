# Portability cost log — Cassandra/Hadoop method → HBase

Recorded **as the work happens** (PAPER-PLAN §3, "Portability cost, recorded as it happens"). One line per step:
what had to change for HBase (prompts, playbooks, CodeQL queries, scripts), wall-clock time, agents and tokens
where known. Times are EST. Started 2026-12-07 (Jingsong; owner decisions in the table below).

## Owner decisions (2026-12-07)

| Decision | Choice | Why |
|---|---|---|
| Pinned version | **HBase 2.6.7** (`apache/hbase` @ `rel/2.6.7`, commit `a1fad67`, tagged 2026-08-14) | latest 2.x release; JDK 8 build like Hadoop; pairs with Hadoop 3.4 (`-Dhadoop.profile=3.0`). Not 2.5.16 (Apache's `stable` pointer, older line) or 3.0.0 (needs JDK 17, few deployments yet) |
| Optional gateways | **REST and Thrift out of scope** | optional daemons, as Hadoop's NFS gateway (owner, 2026-12-03) |

## Log

| When (2026-12-07) | Step | What changed for HBase | Effort |
|---|---|---|---|
| 09:53 | start | — | — |
| 09:53–09:55 | source | cloned `rel/2.6.7`, vendored unmodified at `systems/hbase/source/` (121 MB) | ≈ 2 min |
| 09:55 | CodeQL pack `codeql-queries/hbase/` | **query logic: 0 lines changed** (the 6 `.ql` files are the Hadoop ones with `@id` and one comment word changed); **scope library** `hbase/ifcheck/IfCheck.qll` rewritten (≈ 70 lines: module list, `pkgDir` under `org/apache/hadoop/hbase`); `run-query.sh` +1 target; new `build-hbase-db.sh` (the Hadoop script with the Node fix dropped and `-Dhadoop.profile=3.0` added) | ≈ 10 min, by hand in the session |
| 09:55–10:05 | CodeQL database | traced Maven build, **BUILD SUCCESS first try** (Hadoop needed a Node/Yarn fix); 53 modules; 258 MB | ≈ 10.5 min wall |
| 09:58–10:05 | stage-2 batch builder | `make-stage2-batches.py`: anchors reader generalised (`md_anchors`), `hbase` entry in `SYSTEMS` (≈ 25 lines); recorder unchanged | ≈ 5 min |
| 09:58–10:05 | stage-3 playbook + template | copied from Hadoop's; **only the system-specific passages rewritten**: playbook 14 passages (version/tag, daemons and resources, unit/cluster test infrastructure, config classes and files, build commands, data dirs and stop commands, naming examples, gateways out of scope), template 6 lines (permalinks, tag, test utilities, heap variables). Method text unchanged | ≈ 15 min |
| 10:05–10:20 | stage-1 queries | all six run unchanged: 4,861 narrowed + 1,671 helper rows, 3,635 enforcement + 2,652 capacity-set rows → 10,441 stage-2 units; checks (completeness, rows resolve, known checks present) as for Hadoop | ≈ 14 min wall (queries) + ≈ 10 min checks/README |
| 10:20–10:30 | stage-2 anchors | 18 `if` anchors picked and source-read for HBase (Hadoop: 18, picked by hand); `anchors.md` in Hadoop's format; no HBase extension anchor (Cassandra's 6 carried as text, as for Hadoop) | 1 agent, 8.4 min, 0.23 M tokens |
| 10:30–11:00 | stage-2 banding | **brief: Hadoop's method docs unchanged**; a 1-page HBase brief adds only HBase holder names as reading hints; 53 batches, gate passed on all 53 first time (Hadoop: 7 batches re-run, 1 anchor retired) | 6 agents (≤ 2 at a time), 4–6 min each, 1.16 M tokens |
| 11:00–11:15 | stage-3 setup | queue builder `make-queue.py` (one script for `if` + extension, ≈ 70 lines, from Hadoop's two), `PROCEDURE.md` (Hadoop's, paths changed), `status.py` (Hadoop's, 2 lines), `_INDEX.md` skeleton | ≈ 15 min |
| 11:15–12:30 | stage-3 batch 1 (orders 1–10) | **nothing changed** beyond the HBase playbook/template already written; one fresh agent per unit, given only the playbook, the template and `file:line`; filing script `~/writeup-hbase/file_case.py` (outside the repo, from Hadoop's filing step). 10 case files: 9 positive, 1 negative. Two observations: (1) capacity-set targets point at an assignment, so agents moved to the enforcing check and said so (as Hadoop's extension units did); (2) orders 1 and 2 reached the same check (`AsyncBufferedMutatorImpl.java:207`) and gave opposite estimates (positive vs negative), left for stage 4 | 10 agents (≤ 2 at a time), 5–10 min each, 1.38 M tokens |
| 11:43–12:11 | stage-3 batch 2 (orders 11–20) | **nothing changed** (same playbook, template, prompt and filing script as batch 1). 10 case files: 9 positive, 1 negative (`hbase.ipc.client.write.queueSize`: counts queued calls, not bytes). Seven of the ten targets were capacity-set assignments, and again every agent moved to the enforcing check and said so. Pairs that reached the same check agreed this time: orders 11 and 12 (`SimpleRequestController.java:328`, both positive) and 17 and 19 (`RotateFile.java:163`, both positive). Orders 17–19 each found the same 12-byte gap between `RotateFile`'s write and read checks. Order 20 found the reference guide's default buffer count (1890) differs from the code's (1860) | 10 agents (≤ 3 at a time), 5.6–13.8 min each, 1.50 M tokens |
| 13:17–13:36 | stage-3 batch 3 (orders 21–30) | **nothing changed**. First batch of the band-A run (owner: finish band A); ≤ 4 agents at a time. Helper and verdict targets for the rest of band A resolved by `grep -n` as PROCEDURE step 3 says (9 units). 10 case files: 9 positive, 1 negative (`hbase.master.procedure.threads`: `slotsCache` is an unbounded queue; the procedure-WAL store is only read during migration in 2.6.7). Three groups reached the same check and agreed: orders 24/26/29 (`hbase.lru.max.block.size`, AdaptiveLRU and LRU), 25/30 (`setMaxSize`), 21/22 (dictionary size). Order 21 found a loader defect (a second dictionary path in the same JVM gets the first one's bytes) | 10 agents, 5.8–8.1 min each, 1.43 M tokens |
