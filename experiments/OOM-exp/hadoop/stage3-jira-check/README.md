# Hadoop — stage 3-a JIRA check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-a--jira-check); Hadoop sources and projects
(HADOOP, HDFS, YARN, MAPREDUCE; git history `~/jira-s3/hadoop-history.git`, tag `rel/release-3.4.2`):
[`../node-requirements.md`](../node-requirements.md). Read-only: one fresh agent per case, each JQL query logged with its
hit count in the case's file, raw JSON in `<case>/`; nothing posted to JIRA. Labels and counts as in the
[Cassandra README](../../cassandra/stage3-jira-check/README.md).

## Counts (snapshot 2026-12-06)

| | Cases |
|---|---|
| True positives | 2 (C1, U2) |
| Checked | 2 (C1, U2) |
| Mentioned in JIRA (exact or partial) | 1 — partial 1 (C1) |
| Not mentioned | 1 — U2 (`new`; related issues only) |
| Labels | known-fixed (incomplete) 1 (C1), new 1 (U2) |

## Per case

| Case | Label | Matched issues |
|---|---|---|
| [C1](C1.md) | known-fixed (incomplete) | HADOOP-9676 (per-frame cap, in 3.4.2; partial), HADOOP-9441 (open; partial), HDFS-4940 (cannot reproduce; partial) |
| [U2](U2.md) | new | related only: HDFS-1087, HDFS-3535, HDFS-11048, HDFS-15890, HDFS-6888 (the `cmdlist` key that removes the holder); trunk 2026-12-06 unchanged; not documented |

**Owner flags (C1):** `known-fixed (incomplete)` (Cassandra R14/B15 precedent) vs `known-open (partial: HADOOP-9441)`;
HADOOP-9441 arguably exact (C1's I2 arm removes the OOM by allocating as bytes arrive, HADOOP-9441's root cause), kept
partial because its trigger is one oversized frame.
