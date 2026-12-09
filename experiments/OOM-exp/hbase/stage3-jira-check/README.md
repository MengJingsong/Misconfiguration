# HBase — stage 3-a JIRA check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-a--jira-check); HBase sources and project
(JIRA project `HBASE`; git history `~/jira-s3/hbase-history.git`, tag `rel/2.6.7`):
[`../node-requirements.md`](../node-requirements.md#stage-3-a-jira-check-for-hbase). Read-only: one fresh agent per case,
each JQL query logged with its hit count in the case's file, raw JSON in `<case>/`; nothing posted to JIRA. Labels and
counts as in the [Cassandra README](../../cassandra/stage3-jira-check/README.md).

## Counts (snapshot 2026-12-09)

| | Cases |
|---|---|
| True positives | 3 (B1, B6, B3) |
| Checked | 3 (B1, B6, B3 on 2026-12-09); pending 0 |
| Mentioned in JIRA (exact or partial) | 1 — exact 1 (B6: HBASE-14946; partial HBASE-17408) |
| — by state of the matching issue | fixed in 2.6.7 without covering the mechanism 1 (B6: HBASE-14946 caps only clients that report version ≥ 1.2, by design; any client may leave the optional VersionInfo out) |
| Not mentioned | 2 — B1, B3 (`new`; related issues only; B3: 0 hits for any decompression-bomb or decompressed-size issue) |
| Documented | 1 (B6, release notes only: `RELEASENOTES.md:9814`, `:9751`, `:6463`; not `hbase-default.xml` or the reference guide) |
| Labels | new 2 (B1, B3), known-fixed (incomplete) 1 (B6) |

## Per case

| Case | Label | Matched issues |
|---|---|---|
| [B1](B1.md) | new | related only: HBASE-13073 (Not A Problem 2022; repeated columns in one mutation, traffic only), HBASE-12948 (origin of the last-edit-wins loop, in 2.6.7), HBASE-22274/HBASE-24401/HBASE-18043 (per-cell cap, in 2.6.7), HBASE-30092 (Patch Available, heartbeat render, another holder), HBASE-24024 (rows per multi); master and branch-2 unchanged; not documented |
| [B6](B6.md) | known-fixed (incomplete) | HBASE-14946 (exact; fix 48e217a7db in 2.6.7, cap gated on client version ≥ 1.2 by design), HBASE-17408 (partial; client-side row limit in 2.6.7); related: HBASE-14978 (same gate, blocks), HBASE-15414 (open), HBASE-18023, HBASE-24024 (opt-in count reject), HBASE-26122, HBASE-23158, HBASE-17445; all branch heads unchanged; documented in `RELEASENOTES.md` only (:9814, :9751, :6463) |
| [B3](B3.md) | new | related only: HBASE-15212 (origin of `hbase.ipc.max.request.size`, frame length only, in 2.6.7), HBASE-14598 (2 GiB ByteBufferOutputStream cap, response path, in 2.6.7), HBASE-26604 (same `decompress` method, GC reuse, Won't Fix), HBASE-15177 (origin of the decompression buffer), HBASE-16165, HBASE-27112, HBASE-15545, HBASE-5355/6966/7905/9681 (origin of client-chosen RPC compression); 0 hits for decompression/zip bomb; master, branch-3, branch-2 and branch-2.6 unchanged; not documented (`RELEASENOTES.md:9244` claims the cap rejects "before allocating any resources") |
