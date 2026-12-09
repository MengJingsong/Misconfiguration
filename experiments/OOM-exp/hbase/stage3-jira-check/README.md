# HBase — stage 3-a JIRA check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-a--jira-check); HBase sources and project
(JIRA project `HBASE`; git history `~/jira-s3/hbase-history.git`, tag `rel/2.6.7`):
[`../node-requirements.md`](../node-requirements.md#stage-3-a-jira-check-for-hbase). Read-only: one fresh agent per case,
each JQL query logged with its hit count in the case's file, raw JSON in `<case>/`; nothing posted to JIRA. Labels and
counts as in the [Cassandra README](../../cassandra/stage3-jira-check/README.md).

## Counts (snapshot 2026-12-09)

| | Cases |
|---|---|
| True positives | 6 (B1, B6, B3, U5, B2, B9) |
| Checked | 6 (B1, B6, B3, U5, B2, B9 on 2026-12-09); pending 0 |
| Mentioned in JIRA (exact or partial) | 3 — exact 3 (B9: HBASE-17433 and HBASE-19715, partial HBASE-17387/17445/17408; B6: HBASE-14946, partial HBASE-17408; U5: HBASE-27947 and HBASE-20303, partial HBASE-16165) |
| — by state of the matching issue | open 1 (B9: HBASE-17433, dedup of per-action exceptions never built; HBASE-19715 closed Cannot Reproduce for test flakiness, its fix never committed); fixed in 2.6.7 without covering the mechanism 2 (U5: HBASE-27947's opt-in watermarks ship 0, count Netty's pending bytes, not the held buffers, and act per channel; its open parent HBASE-20303 never got the global limit; B6: HBASE-14946 caps only clients that report version ≥ 1.2, by design; any client may leave the optional VersionInfo out) |
| Not mentioned | 3 — B1, B3, B2 (`new`; related issues only; B2: HBASE-19402 open, no sender check, no size aspect; B3: 0 hits for any decompression-bomb or decompressed-size issue) |
| Documented | 3, release notes only (B9: `RELEASENOTES.md:6463`, generic; B6: `RELEASENOTES.md:9814`, `:9751`, `:6463`; U5: `RELEASENOTES.md:1180`); not `hbase-default.xml` or the reference guide |
| Labels | new 3 (B1, B3, B2), known-open 1 (B9), known-fixed (incomplete) 2 (B6, U5; U5 owner call: `known-open` instead) |

## Per case

| Case | Label | Matched issues |
|---|---|---|
| [B1](B1.md) | new | related only: HBASE-13073 (Not A Problem 2022; repeated columns in one mutation, traffic only), HBASE-12948 (origin of the last-edit-wins loop, in 2.6.7), HBASE-22274/HBASE-24401/HBASE-18043 (per-cell cap, in 2.6.7), HBASE-30092 (Patch Available, heartbeat render, another holder), HBASE-24024 (rows per multi); master and branch-2 unchanged; not documented |
| [B6](B6.md) | known-fixed (incomplete) | HBASE-14946 (exact; fix 48e217a7db in 2.6.7, cap gated on client version ≥ 1.2 by design), HBASE-17408 (partial; client-side row limit in 2.6.7); related: HBASE-14978 (same gate, blocks), HBASE-15414 (open), HBASE-18023, HBASE-24024 (opt-in count reject), HBASE-26122, HBASE-23158, HBASE-17445; all branch heads unchanged; documented in `RELEASENOTES.md` only (:9814, :9751, :6463) |
| [B3](B3.md) | new | related only: HBASE-15212 (origin of `hbase.ipc.max.request.size`, frame length only, in 2.6.7), HBASE-14598 (2 GiB ByteBufferOutputStream cap, response path, in 2.6.7), HBASE-26604 (same `decompress` method, GC reuse, Won't Fix), HBASE-15177 (origin of the decompression buffer), HBASE-16165, HBASE-27112, HBASE-15545, HBASE-5355/6966/7905/9681 (origin of client-chosen RPC compression); 0 hits for decompression/zip bomb; master, branch-3, branch-2 and branch-2.6 unchanged; not documented (`RELEASENOTES.md:9244` claims the cap rejects "before allocating any resources") |
| [U5](U5.md) | known-fixed (incomplete) | HBASE-27947 (exact; fix 29ecfc50e2 in 2.6.7, opt-in watermarks ship 0, count Netty pending bytes not held buffers, per channel only), HBASE-20303 (exact, open; global limit never built), HBASE-16165 (partial; fix in 2.6.7 nulls only the request param); related: HBASE-13694, HBASE-15525 (origin of the 64 KB heap-overflow buffer, in 2.6.7), HBASE-6728/7379 (pre-0.96 bound reverted, Won't Fix), HBASE-5560, HBASE-28009 (open docs), HBASE-16783, HBASE-13714/17214/25217; all branch heads unchanged; documented in `RELEASENOTES.md:1180` only |
| [B2](B2.md) | new | related only: HBASE-19402 (Open; `reportRSFatalError` not guarded by AccessController, no size aspect), HBASE-4275 (origin of the RPC and the 1 MiB `rsFatals` buffer, "several KB" reports; fix 48560e089c in 2.6.7), HBASE-18517 (origin of `%.1000m`, truncates the written line, not the formatting memory; 40cfb2aa89 in 2.6.7), HBASE-30092 (Patch Available, not merged; TaskMonitor stringification of in-flight requests, B11's holder), HBASE-5190/HBASE-16165 (call-queue bytes ≠ heap), HBASE-13351/12071/20965/29323 (priority routing), HBASE-11747; master, branch-3, branch-2 and branch-2.6 unchanged (HBASE-30337 added `rpcPreCheck` elsewhere only); not documented |
| [B9](B9.md) | known-open | HBASE-17433 (exact, Open; dedup of per-action exception traces never built), HBASE-19715 (exact, Cannot Reproduce; refusal pair rebuilt per action, 2 GB in TestMultiRespectsLimits, cache/no-trace fix never committed); partial: HBASE-17387 (builder reuse only, 1c477b2df9 in 2.6.7), HBASE-17445 (counts exception bytes, 471cf13b1a in 2.6.7, post-trip pairs unbounded), HBASE-17408 (client row limit, not on `Table.get(List)`); related: HBASE-29679 (stackless RpcThrottlingException only, in 2.6.7), HBASE-14946, 14978/27570, 15414, 24024, 18023, 28348; all branch heads unchanged; documented in `RELEASENOTES.md:6463` only (generic) |
