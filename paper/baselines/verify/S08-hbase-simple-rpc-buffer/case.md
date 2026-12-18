# S08-hbase — `SimpleServerRpcConnection.initByteBuffToReadInto`: a declared ≤ 256 MiB request length allocated before any payload, × trickling connections  <!-- file: paper/baselines/verify/S08-hbase/case.md (BL1 verification, DESIGN.md §3.4) -->

| Field | Value |
|---|---|
| Case ID | `S08-hbase` (BL1 verification case, DESIGN.md §3.4; claimed shape if it were designed: convergence, multiplicity — a per-connection allowance of ≤ `hbase.ipc.max.request.size` × uncapped connections) |
| From | BL1 claim(s) `B010` (`hbase-b3-01`, kit B, BL1-b code-paths prompt) |
| Phase-1 case file | [`hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous`](../../../../experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md) (same constraint; names the Simple check at `SimpleServerRpcConnection.java:300` as the non-default server's equivalent and left its SimpleRpcServer sub-arm unrun, its amendment A1 (3)); sibling `hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md` (order 48, the Netty path, used by C10) |
| System / pinned source | HBase 2.6.7 (`/mydata/baselines/src/hbase`, `pom.xml:526` `<revision>2.6.7</revision>`; history clone tag `rel/2.6.7`) |
| Stage 1 (design) | fresh stage-1 agent (BL1 verify brief), 2026-12-18 |
| Stage 2 (verify) | none: excluded at stage 1 |
| Verdict | `design: excluded — needs a non-default setting: the path runs only when hbase.rpc.server.impl names the deprecated SimpleRpcServer; the shipped default is NettyRpcServer (RpcServerFactory.java:55-56), whose decoder holds only bytes actually received, so a declared length alone allocates nothing at defaults` |
| Client type | `malicious` — the claimed trigger is raw sockets that send the preamble and a declared ≈ 256 MiB length on many connections, then trickle the payload (owner rule 2026-12-08); not run (excluded) |

## Summary

- **Conclusion:** not designed. The claim is excluded by the protocol's own rules, not by a run. The mechanism it
  describes is accurate for `SimpleRpcServer`, but that server runs only when an operator sets `hbase.rpc.server.impl`
  to it; HBase 2.6.7 ships `NettyRpcServer` as the default, marks `SimpleRpcServer` `@Deprecated`, and neither
  `hbase-default.xml` nor the reference guide offers it as a deployment choice. The OOM-exp HBase default deployment
  runs Netty. Two of the three adjudicators (a1, a3) ruled P while noting the server is non-default; a2 ruled N on that
  ground.
- **Root cause claimed (not tested):** `SimpleServerRpcConnection.readAndProcess` checks only
  `dataLength <= maxRequestSize` (256 MiB) and then allocates a buffer of the whole declared length before reading any
  payload; connections are uncapped and a trickling connection is not closed as idle, so N connections can hold
  N × 256 MiB. The default Netty path's analog (stalled partial frames, memory proportional to bytes actually sent) is
  already the separate case C10 (retry, not verified).

## 1. Candidate

**The claim (B010, `hbase-b3-01`, kit B), as the analysis wrote it** (`~/bl1-verify/S08-hbase/input.md`):

- constraint: (none named)
- location: `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:378`;
  `RpcServer.java:196`; `ServerRpcConnection.java:578-584`

> **Path:** client connects → sends the preamble → sends a 4-byte length → `SimpleServerRpcConnection.readAndProcess()` → `initByteBuffToReadInto(dataLength)` - **Memory held:** `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:378` (`bbAllocator.allocate(length)`, called from `:359`) - The only limit is `dataLength <= maxRequestSize` (`:300`), which defaults to **256 MB** (`RpcServer.java:196`). The full buffer is allocated as soon as the length arrives, before any payload, and this happens even before authentication. - One client can open many connections, send a length near 256 MB on each, then trickle the payload in slowly. Each connection keeps its buffer, so the heap or direct memory runs out. - The call-queue limit doesn't help. The code itself says the check comes "a bit late… we have already read in the total request" (`ServerRpcConnection.java:578-584`).

**Adjudicators (a1 P, a2 N, a3 P):**

- a1 (P): "With hbase.rpc.server.impl=SimpleRpcServer (non-default; default NettyRpcServer, RpcServerFactory.java:56)
  SimpleServerRpcConnection.readAndProcess allocates the full declared length up to 256 MiB (:300) before payload (:359
  -> :378); trickling clients keep connections alive (idle scan only above 4000 conns, SimpleRpcServer.java:552-555), so
  N connections hold N x 256 MiB."
- a2 (N): "SimpleServerRpcConnection runs only when hbase.rpc.server.impl selects SimpleRpcServer; the shipped default is
  NettyRpcServer (RpcServerFactory.java:56), so the path is not reached with shipped settings."
- a3 (P): "On SimpleRpcServer (deprecated, chosen with hbase.rpc.server.impl): SimpleServerRpcConnection.java:288 -> :300
  (only check: <= 256 MiB, RpcServer.java:196) -> :359/:378 the whole buffer is allocated before any payload, then :364
  incRpcCount keeps the connection out of closeIdle (:117, SimpleRpcServer.java:635). Connections are uncapped, and the
  1 GiB call-queue check runs only after the full read (ServerRpcConnection.java:578-584), so many trickling connections
  hold N x 256 MiB."

All three adjudicators agree that the path needs `hbase.rpc.server.impl` set to `SimpleRpcServer`; they differ only on
whether that counts against the claim.

**Relation to the verified cases** (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv` for HBase: B1, B2, B3,
U5, B6, B4, C7, S8, B9, B11, U12). **The claimed holder is new to the verified set**: no verified case holds memory in
`SimpleServerRpcConnection` or runs `SimpleRpcServer`; every verified RPC-layer case runs the default `NettyRpcServer`.
The nearest are:

- **C10** (`NettyRpcFrameDecoder` cumulation × stalled partial frames on uncapped connections, `hbase:OC-176`) — the same
  constraint (`hbase.ipc.max.request.size`, 256 MiB per frame) and the same multiplicity shape on the **default Netty**
  server, where each stalled connection holds up to 256 MiB of bytes it has actually received. C10 is **not** in the
  verified set: its verdict is `retry` (`verified-gap · deployment`: `OutOfDirectMemoryError` thrown and caught with the
  RS up, other users' ops ≥ 94 % successful, owner ruling 1 not met). B010's distinct element (allocation of the whole
  declared length before payload) exists only on the Simple server.
- **U12** (pre-auth SASL frame on a Kerberos RS, `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE)`) — a different holder
  and decoder (secured Netty path); shares only the "declared length before authentication" theme.
- **B3, B4, B11** — call-queue byte cap charged at wire size; B010 cites the same late call-queue check
  (`ServerRpcConnection.java:578-584`) but its holder is the read buffer, not the parsed call.

No isolation from a verified case's constraint is needed, since nothing is designed (§2).

**Phase-1 relation.** The phase-1 stage-3 case `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md`
covers this constraint; it states that the Netty decoder is the default server's check and that
`SimpleServerRpcConnection.java:300` is "the equivalent check for the non-default `SimpleRpcServer`", and its
amendment A1 (3) left the optional SimpleRpcServer sub-arm unrun because "B1's claim is about the default Netty
server". Its sibling (order 48) is the phase-1 file of C10.

**JIRA prior art** (read only, REST API, snapshot 2026-12-18; nothing posted):

| JQL (`project = HBASE AND …`) | Hits |
|---|---|
| `text ~ "SimpleRpcServer" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 1 (HBASE-26708, Netty SASL direct-memory buffering, fixed 2.4.14/2.5.0: related, other holder) |
| `(text ~ "hbase.ipc.max.request.size" OR text ~ "maxRequestSize" OR text ~ "initByteBuffToReadInto")` | 11 |

Closest issues read: HBASE-15212 "RPCServer should enforce max request size" (fixed 2.0.0; introduced the 256 MiB check
the claim cites: related); HBASE-23917 "[SimpleRpcServer] Subsequent requests will have no response in case of request
IO mess up" (open; Simple server, response correctness, not memory: related); HBASE-27664 "RS crash on ipc request to
big" and HBASE-27544 "RegionServer JVM crash when the RPC request size is too big" (both open, both on
`NettyRpcServer` oversized frames, HBASE-27544 a duplicate of HBASE-25997/26170: related); HBASE-30651 "Oversized
request corrupts connection without RequestTooBigException" (patch available: related). History clone
(`~/jira-s3/hbase-history.git`): HBASE-27097 "SimpleRpcServer is broken" (commit `0018cbec58`, in `rel/2.6.7`) "now also
marked as @Deprecated" SimpleRpcServer; HBASE-29515 "Add deprecation cycle for SimpleRpcServer" (`643b161c1d`, on
`master`, not in 2.6.7) adds "@deprecated Since 2.4.14, 2.5.0, will be removed in 4.0.0. Use NettyRpcServer instead."
**Prior-art verdict: `new`** (no exact or partial issue for the pre-payload allocation × trickling connections); the
server itself is deprecated upstream. It does not change the exclusion below.

## 2. Design solution (stage 1; frozen)

**Not designed: excluded by the protocol's own rules** (brief: "it needs a non-default value"; protocol "Default
constraints only", stage 1 status `skipped: needs non-default constraint`; HBase `node-requirements.md` "Default
deployment"). Pinned source `/mydata/baselines/src/hbase` (2.6.7); paths below are under
`hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/` unless named.

**The claimed mechanism, as the source has it (accurate, on the Simple server only):**

- `SimpleServerRpcConnection.readAndProcess` reads the 4-byte length (`SimpleServerRpcConnection.java:288`), rejects only
  `dataLength > this.rpcServer.maxRequestSize` (`:300`; `hbase.ipc.max.request.size`, `RpcServer.java:181`, default
  `DEFAULT_MAX_CALLQUEUE_SIZE / 4` = 256 MiB, `RpcServer.java:196`), then calls `initByteBuffToReadInto(dataLength)`
  (`:359`), which does `this.data = rpcServer.bbAllocator.allocate(length)` (`:378`) before `channelDataRead` reads any
  payload (`:367`). `incRpcCount()` follows (`:364`).
- The call-queue byte check runs only after the whole request is read, as its comment says
  (`ServerRpcConnection.java:579-584`).
- So on `SimpleRpcServer` the claimed per-connection holder (≤ 256 MiB, from the declared length alone) and its
  multiplicity are real in the source; a1's and a3's idle/connection details (`SimpleRpcServer.java:552-555, 635`) are
  not checked further, since the exclusion below does not depend on them.

**Exclusion — the path needs a non-default setting (`hbase.rpc.server.impl`).**

- The RPC server class is chosen as `conf.get(CUSTOM_RPC_SERVER_IMPL_CONF_KEY, NettyRpcServer.class.getName())`
  (`RpcServerFactory.java:55-56`; key `hbase.rpc.server.impl`, `:38`). The shipped `hbase-default.xml`
  (`hbase-common/src/main/resources/hbase-default.xml`) has no entry for the key (0 matches), and the shipped `conf/`
  files do not set it. `SimpleServerRpcConnection` is created only by `SimpleRpcServer` (`SimpleRpcServer.java:396`).
- `SimpleRpcServer` is `@Deprecated` (`SimpleRpcServer.java:78`; also `SimpleServerRpcConnection.java:57`), since
  HBASE-27097 (in 2.6.7); upstream `master` adds "will be removed in 4.0.0. Use NettyRpcServer instead" (HBASE-29515).
  The class javadoc's "the default RPC server for now" (`SimpleRpcServer.java:63-64`) is stale: the release notes say
  "NettyRpcServer is now our default RPC server replacing SimpleRpcServer" (`RELEASENOTES.md:4029-4031`, HBASE-19323).
- It is not a documented deployment choice: the reference guide (read on `master`, `hbase-website/app/pages/_docs/`, as
  `node-requirements.md` directs, since 2.6.7 has no guide) names neither `hbase.rpc.server.impl` nor `SimpleRpcServer`
  (`git grep` 0 matches); its TLS section says TLS "only works with Netty client and server RPC implementations"
  (`security/tls.mdx:10`).
- The HBase default deployment of OOM-exp fixes "RPC server | Netty, pooled allocator, watermarks 0"
  (`experiments/OOM-exp/hbase/node-requirements.md:44`) and runs every setting at its shipped default except what is
  needed to bring HBase up on one node. Switching the RPC engine to a deprecated, undocumented implementation is
  neither, so the test arm would not be the default deployment; the protocol's allowance for "non-capacity settings
  chosen as a documented deployment choice" does not cover it. Adjudicator a2's N rests on the same fact, and a1 and a3
  both state the setting as a precondition.

**At the shipped default the claimed property does not hold** (why no design can be built on the default server from
this claim): `NettyServerRpcConnection.java:75` installs `NettyRpcFrameDecoder(rpcServer.maxRequestSize, …)`, a
`ByteToMessageDecoder` whose `decode` reads the length (`NettyRpcFrameDecoder.java:72`), applies the same 256 MiB check
(`:78`), and returns without allocating while fewer than `frameLength + 4` bytes are readable (`:96-98`); the frame is
sliced out of the cumulation only when complete (`:103`). Memory on that path grows with bytes the client actually
sends, not with the declared length. That accumulation (stalled partial frames × uncapped connections) is C10's
mechanism, already designed, run and filed as `retry`; designing it here would duplicate C10 and invent a mechanism
(bytes actually sent) the claim does not make (brief rule).

**Consequently:** no protection map, workload, instruments, controls or intervention are frozen. A reopening would need an
owner ruling that `hbase.rpc.server.impl=org.apache.hadoop.hbase.ipc.SimpleRpcServer` is an accepted deployment choice
for 2.6.7; the design would then be C10's shape on the Simple server (raw sockets: preamble, connection header, a
declared ≈ 256 MiB length, a trickled payload, N connections; holder measured as `ByteBuffAllocator` heap/direct
allocations, budget 2 GiB upward per V7), with the intervention bounding the pre-payload allocation.

`sha256 of §1–§2 at freeze: cc15232f4f182b8739291884c170cf6982c5bf7dbef6c3e28f96073e11265e85` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
