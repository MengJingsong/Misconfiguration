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
| True positives / analysed | 5 / 5 (B1, B6, B3, U5, B2 on 2026-12-09) |
| **Client-triggerable alone** | 4 — unauthenticated network client 4 (B1, secured: table writer, no READ needed; B6, secured: table reader, the header check is the same after SASL; B3, secured: any authenticated principal with no grant, a level below ruling 8's list, owner call; U5, secured: any authenticated principal with no grant against the RegionServer carrying `hbase:meta` (everyone may READ it), table reader elsewhere) |
| **Given a condition** | 1 — B2 (HMaster heap ≤ 6 GiB, ≤ 3 GiB on one connection · unauthenticated network client; secured: any authenticated principal with no grant, the masterregion service ACL ships `*`; ruling 8's "RegionServer principal, out once secured" holds only with a narrowed ACL) |
| Not client-triggerable | 0 |
| Blast radius | HMaster killed (active or backup: master operations, assignment and crash recovery stop, open regions keep serving), repeatable on every master 1 (B2); RegionServer killed (all its regions, `hbase:meta` when co-hosted), repeatable on every RegionServer 4 (B1, B6, B3, U5; B3 also the HMaster, so the whole cluster can be taken down) |
| Confirm runs | 0 run. Recommended, not run 2 (B1: AccessController under `simple` auth, WRITE-only principal expects the OOM, READ-only expects denied; B6 optional: asynchbase `get(List)` careless form at 2 GiB, a Kerberos arm only to mark the bracketed level confirmed; B2 optional: T-2G ×3 as a non-admin user name (stage 2's attacker was the daemon user), ≈ 10 min, and the no-KDC / Kerberos arms only for the bracket; B3 optional: a no-KDC arm with AccessController and the service ACL on and a no-grant user, one frame at 2 GiB × 3, or a Kerberos arm; U5 optional: a no-KDC arm, a no-grant user pipelining `hbase:meta` Gets at 2 GiB × 3, and an `AccessDeniedException` arm only to cover every RegionServer; owner calls) |

## Per case

| Case | Reach (analysis) | Lowest level (analysis) | Label |
|---|---|---|---|
| [B1](B1.md) | alone | unauthenticated network client [table writer] | alone · unauthenticated network client [table writer]; RegionServer killed (all its regions, `hbase:meta` when co-hosted), repeatable on every RegionServer; no READ needed, own or another tenant's large cell (code; stage 2 ran the open default) |
| [B6](B6.md) | alone | unauthenticated network client [table reader] | alone · unauthenticated network client [table reader]; RegionServer killed (2 GiB: one ≈ 24 KB multi; shipped 30 GiB: 30 multis), repeatable on every RegionServer; Kerberos parses the header after SASL with VersionInfo still optional (code); careless form via asynchbase multi-get (code) |
| [B3](B3.md) | alone | unauthenticated network client [any authenticated principal, no grant] | alone · unauthenticated network client [any authenticated principal, no grant]; RegionServer killed (2 GiB: one ≈ 2 MB `GetServerInfo` frame; shipped 30 GiB: 8–32 connections), repeatable on every RegionServer and the HMaster, no table or data; inflation before dispatch, so before every AccessController/quota check; not pre-auth under Kerberos (code); careless form not plausible at the shipped heap |
| [U5](U5.md) | alone | unauthenticated network client [any authenticated principal, no grant (hbase:meta's RegionServer); table reader elsewhere] | alone · unauthenticated network client [any authenticated principal, no grant: Gets on `hbase:meta`, against its RegionServer; table reader for any other RegionServer]; RegionServer killed (2 GiB: ≈ 31.9 k held, 24 s; shipped 30 GiB: ≈ 465 k, 5–6 min), repeatable on every RegionServer (in parallel, or by following meta); responses queued only after SASL; no-grant exception-response path on other RegionServers ≈ 25× smaller (not run); careless form only in aggregate |
| [B2](B2.md) | given HMaster heap ≤ 6 GiB | unauthenticated network client [any authenticated principal, no grant] | given HMaster heap ≤ 6 GiB (4 connections; ≤ 3 GiB on one; 8 GiB 1/5; shipped 30 GiB 0/3) · unauthenticated network client [any authenticated principal, no grant: masterregion ACL `*` as shipped, no AccessController hook (HBASE-19402 open), forged server name never checked, backup masters too]; HMaster killed (one ≈ 256 MiB call at 2 GiB): master operations, assignment and RegionServer crash recovery stop, data path on open regions continues; repeatable on every master; RegionServer principal only with a narrowed ACL under Kerberos; no careless form |
