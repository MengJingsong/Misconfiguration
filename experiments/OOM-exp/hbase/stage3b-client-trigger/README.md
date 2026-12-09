# HBase — stage 3-b client trigger check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-b--client-trigger-check); HBase privilege
levels (open default: unauthenticated network client; secured roles in brackets: table reader · table writer · table
creator · admin · RegionServer principal; owner ruling 8, 2026-12-08):
[`../node-requirements.md`](../node-requirements.md#stage-3-b-privilege-levels-for-hbase-owner-ruling-8-2026-12-08).
Analysis by a fresh agent per case; confirm runs only on the owner's word. Vocabulary as in the
[Cassandra README](../../cassandra/stage3b-client-trigger/README.md).

## Counts (2026-12-09)

| Reach · lowest level | Cases |
|---|---|
| True positives / analysed | 2 / 1 (B1 on 2026-12-09; B6 running) |
| **Client-triggerable alone** | 1 — unauthenticated network client 1 (B1; secured: table writer, no READ needed) |
| **Given a condition** | 0 |
| Not client-triggerable | 0 |
| Blast radius | RegionServer killed (all its regions, `hbase:meta` when co-hosted), repeatable on every RegionServer 1 (B1) |
| Confirm runs | 0 run. Recommended, not run 1 (B1: AccessController under `simple` auth, WRITE-only principal expects the OOM, READ-only expects denied; owner call) |

## Per case

| Case | Reach (analysis) | Lowest level (analysis) | Label |
|---|---|---|---|
| [B1](B1.md) | alone | unauthenticated network client [table writer] | alone · unauthenticated network client [table writer]; RegionServer killed (all its regions, `hbase:meta` when co-hosted), repeatable on every RegionServer; no READ needed, own or another tenant's large cell (code; stage 2 ran the open default) |
