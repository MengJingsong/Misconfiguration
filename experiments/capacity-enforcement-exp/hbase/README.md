# capacity-enforcement-exp — HBase

The **HBase** instance of `capacity-enforcement-exp`, the third system (after Cassandra and Hadoop). Started
2026-12-07 (Jingsong, owner).

| Stage | Status |
|---|---|
| 1 — structural (CodeQL) | **done 2026-12-07**: [`stage1-codeql-preprocessing/README.md`](stage1-codeql-preprocessing/README.md) — 12,819 rows → 10,441 units |
| 2 — lexical banding | **done 2026-12-07**: [`stage2-ai-preprocessing/README.md`](stage2-ai-preprocessing/README.md) — A 130 / B 207 / C 549 / D 9,555 |
| 3 — deep read | started 2026-12-07; Jingsong: [`stage3-ai-deep-read/jingsong/`](stage3-ai-deep-read/jingsong/) (bands A, B, C, 886 units); procedure [`PROCEDURE.md`](PROCEDURE.md) |
| 4 — runtime verification | environment ready on pc75 and pc99 (2026-12-07, [`stage4-runtime-verification/jingsong/environment.md`](stage4-runtime-verification/jingsong/environment.md)); no run yet |
| 5 — OOM clue find | not started |

**Owner decisions (2026-12-07):** pin **HBase 2.6.7** (`apache/hbase` @ `rel/2.6.7`, commit `a1fad67`), built
against Hadoop 3 (`-Dhadoop.profile=3.0`, as the official `hadoop3` binaries); the **REST and Thrift gateways are
out of scope** (optional daemons, as Hadoop's NFS gateway).

**Portability cost** (PAPER-PLAN §3) is recorded as the work happens in [`portability-log.md`](portability-log.md).

The method is system-agnostic and documented once at the experiment root ([`../README.md`](../README.md) and the
stage folders). The Hadoop instance under [`../hadoop/`](../hadoop/) is the closest worked example (same Maven/JDK 8
build, same `moduleDir` column, same batching). Source: [`../../../systems/hbase/source/`](../../../systems/hbase/source/)
(vendored unmodified). Every `file:line` citation is pinned to `rel/2.6.7`.
