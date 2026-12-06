# Hadoop — stage 3-b client trigger check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-b--client-trigger-check); Hadoop privilege
levels (unauthenticated client / any user name / job submitter / admin, owner 2026-12-03):
[`../node-requirements.md`](../node-requirements.md). Analysis by a fresh agent per case; confirm runs only on the
owner's word. Vocabulary as in the [Cassandra README](../../cassandra/stage3b-client-trigger/README.md).

## Counts (2026-12-06)

| Reach · lowest level | Cases |
|---|---|
| True positives / analysed | 2 / 1 (C1) |
| **Client-triggerable alone** | 1 — unauthenticated client 1 (C1) |
| Confirm runs | 0 run; recommended 1 (C1: a Kerberos arm) |

## Per case

| Case | Reach (analysis) | Lowest level (analysis) | Label |
|---|---|---|---|
| [C1](C1.md) | alone | unauthenticated client | alone · unauthenticated client; NameNode exits (all HDFS users), repeatable, same code on the RM (verified) and every IPC server; pre-auth under Kerberos too (code, not run) |

**Owner calls (C1):** approve a Kerberos confirm arm (SASL auth byte −33 with no ticket reaches the same allocation before
authentication — code reading only); whether stage 2 (no identity sent under `simple`) already counts as confirmed.
