# Hadoop — stage 3-b client trigger check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-b--client-trigger-check); Hadoop privilege
levels (unauthenticated client / any user name / job submitter / admin, owner 2026-12-03):
[`../node-requirements.md`](../node-requirements.md). Analysis by a fresh agent per case; confirm runs only on the
owner's word. Vocabulary as in the [Cassandra README](../../cassandra/stage3b-client-trigger/README.md).

## Counts (2026-12-06)

| Reach · lowest level | Cases |
|---|---|
| True positives / analysed | 2 / 2 |
| **Client-triggerable alone** | 2 — unauthenticated client 1 (C1), any user name 1 (U2) |
| Confirm runs | 0 run; recommended 1 (C1: a Kerberos arm); not worthwhile 1 (U2: stage 2 already ran as a claimed non-superuser with a separate victim) |

## Per case

| Case | Reach (analysis) | Lowest level (analysis) | Label |
|---|---|---|---|
| [C1](C1.md) | alone | unauthenticated client | alone · unauthenticated client; NameNode exits (all HDFS users), repeatable, same code on the RM (verified) and every IPC server; pre-auth under Kerberos too (code, not run) |
| [U2](U2.md) | alone | any user name | alone · any user name (denied concat to `/`; any principal, no grant, under Kerberos); active NameNode heap pinned for its life, caught handler OOMs, other users' small RPCs slowed (p99 ≈ 5 s at 30 GiB) |

**Owner calls (C1):** approve a Kerberos confirm arm (SASL auth byte −33 with no ticket reaches the same allocation before
authentication — code reading only); whether stage 2 (no identity sent under `simple`) already counts as confirmed.

**Owner calls (U2):** inherits stage 2's open question (is a caught handler OOM, NameNode still serving, a strong enough
endpoint). Note: WebHDFS `op=CONCAT` without `user.name` (runs as `dr.who` under `simple`) reaches the same builders but
the 64 KiB header limit caps it at ≈ 1.5 MiB per handler, so no OOM; the level stays "any user name".
