# Hadoop — stage 3-a JIRA check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-a--jira-check); Hadoop sources and projects
(HADOOP, HDFS, YARN, MAPREDUCE; git history `~/jira-s3/hadoop-history.git`, tag `rel/release-3.4.2`):
[`../node-requirements.md`](../node-requirements.md). Read-only: one fresh agent per case, each JQL query logged with its
hit count in the case's file, raw JSON in `<case>/`; nothing posted to JIRA. Labels and counts as in the
[Cassandra README](../../cassandra/stage3-jira-check/README.md).

## Counts (snapshot 2026-12-07)

| | Cases |
|---|---|
| True positives | 14 (C1, U2, U3, U4, C5, U6, C7, B8, B9, B10, S1, U11, U12, B30) |
| Checked | 11 (C1, U2 on 2026-12-06; U3, U4, C5, U6, C7, B8, B9, B10, S1 on 2026-12-07); pending 3 (U11, U12, B30) |
| Mentioned in JIRA (exact or partial) | 7 — exact 1 (U6), partial 6 (C1, C7, B8, B9, B10, S1) |
| — by state of the matching issue | open 3 (U6: HADOOP-18389; B8, B10: MAPREDUCE-7277 reopened, fix reverted); fixed in 3.4.2 without covering the mechanism 4 (C1: HADOOP-9676; C7: HDFS-2006/8900; B9, S1: HDFS-5788) |
| Not mentioned | 4 — U2, U3, U4, C5 (`new`; related issues only) |
| Documented | 0 (C7 partly: `ExtendedAttributes.md:78` names the per-inode cost, not the total) |
| Labels | new 4 (U2, U3, U4, C5), known-open 3 (U6, B8, B10), known-fixed (incomplete) 4 (C1, C7, B9, S1) |

## Per case

| Case | Label | Matched issues |
|---|---|---|
| [C1](C1.md) | known-fixed (incomplete) | HADOOP-9676 (per-frame cap, in 3.4.2; partial), HADOOP-9441 (open; partial), HDFS-4940 (cannot reproduce; partial) |
| [U2](U2.md) | new | related only: HDFS-1087, HDFS-3535, HDFS-11048, HDFS-15890, HDFS-6888 (the `cmdlist` key that removes the holder); trunk 2026-12-06 unchanged; not documented |
| [U3](U3.md) | new | related only: YARN-2893, YARN-5910 (removed the non-secure submit-time parse), HADOOP-8507/8361/8275 (length caps elsewhere), YARN-1546/1548 (open, payload size); trunk 2026-12-08 unchanged; not documented |
| [U4](U4.md) | new | related only: HDFS-7454 (origin of ACL-name interning), HDFS-4236 (no user-name length limit), HDFS-16798/HDFS-16933 (table counter/race), HDFS-11421 (WebHDFS-only ACL regex, no length bound); trunk 2026-12-08 unchanged; not documented |
| [C5](C5.md) | new | related only: HDFS-47 (stale Not A Problem, 0.16 buffers), HDFS-2452 (Fixed, in 3.4.2, tolerates OOM), HDFS-4475 (Invalid), HDFS-15469/12393/17630 (per-packet cap), HDFS-17973 (open, opt-in other buffer); trunk 2026-12-08 unchanged; not documented |
| [U6](U6.md) | known-open | HADOOP-18389 (open; exact), HADOOP-8942 (open; partial; HADOOP-10233 dup), MAPREDUCE-4730 (MR workaround in 3.4.2, IPC queue untouched; partial); not documented |
| [C7](C7.md) | known-fixed (incomplete) | HDFS-2006 (per-inode limits in 3.4.2; partial), HDFS-8900 (hard limit in 3.4.2; partial); related HDFS-9035 (open), HDFS-6690, HDFS-12051; docs name the per-inode cost only |
| [B8](B8.md) | known-open | MAPREDUCE-7277 (Reopened; fix e2322e1117a reverted by fbb87754306, both in 3.4.2; partial); related: HADOOP-3638, YARN-867, YARN-1593, MAPREDUCE-2168, MAPREDUCE-6197/7237; not documented |
| [B9](B9.md) | known-fixed (incomplete) | HDFS-5788 (location budget, in 3.4.2; partial), HDFS-15392 (open; partial); related: HDFS-4305/5517 (limit enforced on addBlock only), HDFS-15400/15401 (open, warnings only); trunk unchanged; not documented |
| [B10](B10.md) | known-open | MAPREDUCE-7277 (reopened; fix e2322e1117a reverted by fbb87754306, net not in 3.4.2; partial); related only: MAPREDUCE-7455, MAPREDUCE-2541, MAPREDUCE-4384, HADOOP-3638, YARN-867; trunk 2026-12-08 unchanged; not documented |
| [S1](S1.md) | known-fixed (incomplete) | HDFS-5788 (location budget, fixed 2.3.0, in 3.4.2; partial); related HADOOP-8942 (open), HDFS-13616, HDFS-16986; not documented |

**Owner flags (C1):** `known-fixed (incomplete)` (Cassandra R14/B15 precedent) vs `known-open (partial: HADOOP-9441)`;
HADOOP-9441 arguably exact (C1's I2 arm removes the OOM by allocating as bytes arrive, HADOOP-9441's root cause), kept
partial because its trigger is one oversized frame.

**Owner flags (2026-12-07 batch; label borderline calls, from each case file):**
- **U3:** HADOOP-8507 (DelegationTokenIdentifier field caps, in 3.4.2) kept related (different holder); partial would make it `known-fixed (incomplete)`.
- **C5:** HDFS-47 re-rated from stage 1's partial to related (fixed-size 0.16 buffer, not a declared-length one); partial would give `known-wontfix / by design` (stale Not A Problem closure).
- **U6:** HADOOP-18389 rated exact (same holder and root cause; a lossy network instead of a non-reading client); MAPREDUCE-4730 (partial, MR-side workaround in 3.4.2) could point to `known-fixed (incomplete)`, kept `known-open` because an exact issue is open.
- **C7:** stage 1 said `new`; HDFS-2006/HDFS-8900 rated partial (design review raised malicious NN bloat; per-inode and per-xattr limits in 3.4.2). Alternatives: `known-wontfix / by design` (both reviews accepted the total), or `new` if both are related.
- **B8, B10:** MAPREDUCE-7277's stated root cause over-counts (opposite to B8's uncounted keys and B10's counter wrap); rated partial as an OOM reported on the holder with no root cause (as HDFS-4940 for C1); related would make each `new`.
- **B9:** stage 1 said `known-open (partial: HDFS-15392)`; HDFS-5788 re-rated partial → `known-fixed (incomplete)`; if related, `known-open`.
- **S1:** stage 1 said `new`; HDFS-5788 rated partial (its measured holder was the responder queue, not S1's in-handler build); if related, `new`.
