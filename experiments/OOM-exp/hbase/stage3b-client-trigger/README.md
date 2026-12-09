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
| True positives / analysed | 2 / 2 (B1, B6 on 2026-12-09) |
| **Client-triggerable alone** | 2 — unauthenticated network client 2 (B1, secured: table writer, no READ needed; B6, secured: table reader, the header check is the same after SASL) |
| **Given a condition** | 0 |
| Not client-triggerable | 0 |
| Blast radius | RegionServer killed (all its regions, `hbase:meta` when co-hosted), repeatable on every RegionServer 2 (B1, B6) |
| Confirm runs | 0 run. Recommended, not run 2 (B1: AccessController under `simple` auth, WRITE-only principal expects the OOM, READ-only expects denied; B6 optional: asynchbase `get(List)` careless form at 2 GiB, a Kerberos arm only to mark the bracketed level confirmed; owner calls) |

## Per case

| Case | Reach (analysis) | Lowest level (analysis) | Label |
|---|---|---|---|
| [B1](B1.md) | alone | unauthenticated network client [table writer] | alone · unauthenticated network client [table writer]; RegionServer killed (all its regions, `hbase:meta` when co-hosted), repeatable on every RegionServer; no READ needed, own or another tenant's large cell (code; stage 2 ran the open default) |
| [B6](B6.md) | alone | unauthenticated network client [table reader] | alone · unauthenticated network client [table reader]; RegionServer killed (2 GiB: one ≈ 24 KB multi; shipped 30 GiB: 30 multis), repeatable on every RegionServer; Kerberos parses the header after SASL with VersionInfo still optional (code); careless form via asynchbase multi-get (code) |
