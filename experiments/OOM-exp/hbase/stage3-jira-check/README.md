# HBase — stage 3-a JIRA check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-a--jira-check); HBase sources and project
(JIRA project `HBASE`; git history `~/jira-s3/hbase-history.git`, tag `rel/2.6.7`):
[`../node-requirements.md`](../node-requirements.md#stage-3-a-jira-check-for-hbase). Read-only: one fresh agent per case,
each JQL query logged with its hit count in the case's file, raw JSON in `<case>/`; nothing posted to JIRA. Labels and
counts as in the [Cassandra README](../../cassandra/stage3-jira-check/README.md).

## Counts (snapshot 2026-12-09)

| | Cases |
|---|---|
| True positives | 2 (B1, B6) |
| Checked | 1 (B1 on 2026-12-09); pending 1 (B6, running) |
| Mentioned in JIRA (exact or partial) | 0 |
| Not mentioned | 1 — B1 (`new`; related issues only) |
| Documented | 0 |
| Labels | new 1 (B1) |

## Per case

| Case | Label | Matched issues |
|---|---|---|
| [B1](B1.md) | new | related only: HBASE-13073 (Not A Problem 2022; repeated columns in one mutation, traffic only), HBASE-12948 (origin of the last-edit-wins loop, in 2.6.7), HBASE-22274/HBASE-24401/HBASE-18043 (per-cell cap, in 2.6.7), HBASE-30092 (Patch Available, heartbeat render, another holder), HBASE-24024 (rows per multi); master and branch-2 unchanged; not documented |
