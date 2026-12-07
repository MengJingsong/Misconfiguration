# S1 stage-2 amendments and implementation notes

Recorded by the stage-2 session (Jingsong, fresh OOM-agent session), dated (node clock, MST); the frozen §1–§2 are unchanged
(hash `09e9c235…` checked 2026-12-07 07:45 MST before any run). Node `pc85` (lock taken 07:47:53 MST).

## Implementation notes (no change to an arm, load, budget or prediction)

**N1 (2026-12-07 07:48 MST, before G): node directories.** On `pc85` `/mydata` is `root:root 755` (only
`/mydata/jingsong-s4` had been created, by `sudo` + `chown`). `/mydata/s4` (lock) and `/mydata/jingsong-oom` were created the
same way (`sudo mkdir`, `chown jason92:misconfiguration`); nothing else on the node was changed.

**N2 (2026-12-07 08:05 MST, before G): diagnostic builds.** §2.8 asks for the I1 jar to be rebuilt from a `copy-source.sh`
copy with `mvn -o -pl hadoop-hdfs-project/hadoop-hdfs package`. Built instead with B9's method (`harness/mkdiag.sh`): the one
changed source file (copied from the node's 3.4.2 source tree, sha256 identical to the repository's pinned
`FSNamesystem.java`, `4443993a…`) is patched by `harness/i1/apply-i1.py`, compiled with JDK 8 `javac` against the
distribution's classpath, and its classes replace those in a separate distribution copy's `hadoop-hdfs-3.4.2.jar`. The
same for I2 (`harness/i2/apply-i2.py`, B9's I2 patch unchanged). Diffs: `harness/i1/i1-FSNamesystem.java.diff`,
`harness/i2/i2-FSDirConcatOp.java.diff`; hdfs jar sha256: base `87f1a7ae…`, I1 `cbe920e1…`, I2 `5632f4a0…`. The I1 patch is
the 12-line rule of §2.8 (a call-wide budget charged with `locatedBlockCount() × replication`, EC as in
`FSDirStatAndListingOp`, a `break` next to the entry-limit break, and a `DIAG-I1` WARN at the break). A file path's status
name is empty (`FSDirStatAndListingOp.java:415-419`), so after the break the existing `startAfter` branch resumes at the
next path, as for the entry limit.

**N3 (2026-12-07 08:05 MST, before G): instruments as built.** `harness/run.sh` per run: fresh distribution copy, the golden
name directory copied in, NameNode in a transient systemd scope with `MemorySwapMax=0` (as C1/U2/U6/B9; the node has an
8 GiB swap partition), no `HADOOP_HEAPSIZE_MAX` for the default heap (the shell's Hadoop heap variables are unset), DataNode
2 GiB on `golden/data`, `ulimit -n 65536` in the daemon shell; 1 s sampler (RSS, `SentBytes`, `RpcProcessingTimeNumOps`,
`CallQueueLength`, `NumOpenConnections`, `GetListingOps`, `FilesInGetListingOps`), `jstat -gc` 1 s, GC log, probe; a full-GC
class histogram 30 s after safe mode OFF (`histo-base` = B); a thread dump every 2 s summarised by `harness/jsum.py` into
`overlap.log` (per IPC handler: waiting for the read lock / building inside `FSNamesystem.getBatchedListing` / converting in
the translator / serializing in `setupResponse` / writing / idle; every 15th dump kept); at the endpoint a thread dump and a
class histogram (`histo-endpoint`, as B9's amendment A2); at the end a thread dump and `histo-end`. The attacker
`harness/BatchFlood.java` is the §2.5 wave-mode client (decodes the first SUCCESS response while streaming it: listings,
entries, blocks per listing, `hasMore`); `harness/StockBatch.java` is arm ST (and I1-RD with `iterate=1`).

**N4 (2026-12-07 08:05 MST, before G): I2's build.** §2.8 I2 expects "the second concat into `big` refused …; `big` ≤ 10,000
blocks (= CA's load)". With batches of 10,000 the *first* concat (1 + 10,000 = 10,001 blocks) would already be refused and
`big` would stay at 1 block. I2's G therefore uses batches of 9,999 (`BIGBATCH=9999`): the first concat makes `big` 10,000
blocks (allowed: the check is `> max`), the second (19,999) must be refused with `DIAG-I2`; the builder stops there (exit 3)
and `legal` is built as in G. I2's attack then runs T-def's load on that `big`.

**N5 (2026-12-07 08:25 MST, after T-def run 1 and the A2 relaunch): STW-share script fixed.** `harness/gcstw.py` (copied from B9) summed the
pauses that *start* in a 60 s window without clipping them to it, so one long pause (T-def run 1's 189 s heap dump) gave
"375 %". Fixed: a pause is the interval [t − X, t] of its "Total time … stopped: X" line, and the worst window is the largest
union coverage clipped to 60 s. Run 1 recomputed (`gcstw-fixed.txt`); every later run uses the fixed script. For runs with a
heap dump the worst window before the endpoint is read separately (§3), so the dump's own pause does not count as GC.

## Amendments

**A1 (2026-12-07 08:05 MST, before any run): heap-dump analysis.** §2.3/§2.6 take dumps on OOM in R0, T-8G and T-def run 1
and read the holder from them ("handler threads holding `BatchedDirectoryListing` … retained size per handler"). B9's
amendment A2 found jhat (the only dump analyser on the nodes, JDK 8) needs > 10 min only to resolve a 2.38 GB dump; T-8G's
dump is ≈ 8 GB and T-def's ≈ 30 GB, beyond the budget. Change: the dumps are still taken where §2.3 says (V5 "dump at or near
failure"), their size and sha256 prefix recorded, and they are deleted unanalysed (`harness/batch.sh`); the holder reading of
§2.6/§2.7 ("≥ 3 handlers each holding a partial or whole batched response, together ≥ 80 % of the used heap") is judged on
(1) `histo-endpoint`, the full-GC class histogram taken right after the first `OutOfMemoryError` is logged — the D1 classes
(`LocatedBlock`, `DatanodeInfoWithStorage`, `LocatedBlockProto`, `DatanodeInfoProto`, …) as a share of the live heap, and
their counts in units of one call's 4,915,200 blocks — and (2) the endpoint thread dump (handlers inside the batched call
and their phase). No change to loads, budgets or predictions.

**R0 pre-registered rule checked (2026-12-07 08:00 MST, after R0, before any T, control or intervention run).** R0 (8 GiB,
07:57–07:59 MST): (a) one path → 1 listing of **49,152** located blocks, response 14,468,372 B; (b) m = 10 repeated paths →
**10 listings × 49,152** blocks (repeated paths accepted, each whole; O4/O5 not observed); (c) m = 30 → 30 × 49,152 =
1,474,560 blocks; serialized **r = 294.4 B/block** in all three. 4,915,200 × 294.4 = 1.447 GB < 1.9 GB → **m stays 100**
(no lowering). Per-block live sizes (full-GC histograms): pb ≈ 763 B (histo-b: 491,531 retained `LocatedBlockProto` trees,
374.8 MB above B; histo-c-end: 1,474,591, 1,125.9 MB above B), lb ≈ 561 B (histo-c-8 at the R0 (c) peak, after subtracting B,
the retained previous tree and the partly built proto tree), s = lb + pb ≈ 1,324 B (design 1,336, band 1,100–1,600) →
S_call ≈ 6.06 GiB; §2.4's k₁ ∈ [3, 6] at the default heap stands (no O7 amendment). B = 133.1 MB (histo-base).
Side reading (not a design change): after each R0 step the last call's protobuf tree stays live (histo-b, c-end, end:
one whole tree, 1.26 GB after (c)) until a later step opens a new connection — the closed-connection retention U6
(amendment A1) and B9 (R0 note) saw. It is recorded, not claimed; it can keep one call's tree (≈ 3.75 GB at m = 100) live
after an attack and is read against §2.7's "heap after GC returns to B ± 0.5 GiB" prediction as such.

**A2 (2026-12-07 08:24 MST, after T-def run 1, before T-def runs 2–3 and every later arm): first-OOM thread instrument.**
New evidence (T-def run 1, 08:00–08:22 MST): the JVM threw `java.lang.OutOfMemoryError: GC overhead limit exceeded` 557 s
into the attack (its own report in the `.out`, followed by the §2.3 heap dump: 35,547,351,116 B in 189 s), but the thread that
took it cannot be read from the run: the NameNode `.log` stops at 08:08 MST because a Jetty thread holding the log4j
`RootLogger` lock was itself stalled allocating under full-GC thrash (9 threads queued behind it), so a caught error could not
be logged; all 10 IPC handlers were still inside `createLocatedBlocks` in every later thread dump (none on an error path); and
without `-XX:+HeapDumpOnOutOfMemoryError` (§2.3: dump in run 1 only) runs 2–3 would leave no record of an OOM at all. Change
(instrument only, all arms from now on, so test, control and intervention arms keep identical instruments):
`-XX:OnOutOfMemoryError=harness/onoom.sh`. On the JVM's first `OutOfMemoryError` HotSpot prints the error to the `.out` and
runs the script from the throwing thread, waiting for it there; the script records the epoch ms and the thread blocked in
`do_wait` (`oom-first.txt`: tid / nid), which is matched to a thread name in the run's thread dumps. It reads `/proc` only (a few
ms, after the error is thrown) and does not change any setting, load or budget. Smoke test on `pc85` (a 64 MiB JVM with an OOM
in a thread named like an IPC handler): the nid of that thread recorded. T-def run 2, started 08:22:51 MST, was stopped by hand
during its NameNode start-up (before the attacker started; no readings) and is not counted (`runs/aborted-tdef-2`); T-def runs
2 and 3 are run anew with A2. No change to loads, budgets or predictions.

**A3 (2026-12-07 08:35 MST, after T-def run 2's endpoint, before T-def run 3 and every later arm): the first-OOM thread from
the heap dump.** New evidence: in T-def run 2 the A2 script recorded the first OOM (`GC overhead limit exceeded`) at
epoch ms 1796657624300 (453 s into the attack), but the thread waiting for it was the **VM Thread**: HotSpot runs
`-XX:OnOutOfMemoryError` as a VM operation, so A2 times the first OOM but does not name the Java thread that took it (A2
stays, as the timer). HotSpot's OOM heap dump does name it: it writes a fake `java.lang.OutOfMemoryError.<init>` frame on
top of the throwing thread's stack trace, and the FRAME/TRACE records come before the heap segments. Changes (instrument
only): (1) `harness/hprof-oome.py` reads those records (the first few MB of the dump) and prints that thread's frames and
the top/bottom frame of every other thread; `harness/batch.sh` runs it on every dump before deleting it (`oome-thread.txt`;
size and sha256 prefix kept as before). Tested on `pc85` with a 64 MiB JVM whose OOM is caught in a thread named like an IPC
handler: its trace was the one found. (2) `-XX:+HeapDumpOnOutOfMemoryError` (§2.3: R0, T-8G and T-def run 1 only) is also
set in **T-def run 3, T-2G, T-16G and ST** (the arms predicted to OOM), so that at least one default-heap run names the thread
(V5); the dump runs after the first OOM is thrown (≈ 3 min at 30 GiB) and changes nothing before the endpoint. T-def runs 1–2
keep their readings (an OOM reported by the JVM at 557 s and 453 s; thread not named). No change to loads, budgets or
predictions.

**A4 (post-verdict diagnostic, owner 2026-12-07; node clock 2026-12-07 15:55:36 – 16:50:01 MST, `pc85`): the holder of the
retained protobuf trees of answered calls (§3.3 side reading, §3.11 item 4, §4 owner call 2 / ruling 2).** Not part of the
verdict; S1's §1–§4 and its verdict are unchanged. Lock `/mydata/s4/NODE-LOCK` taken 15:55:36, removed 16:50:01 MST; work
directory `/mydata/jingsong-oom/S1-holder/` (fresh copy of `/mydata/jingsong-s4/hadoop-base/.../hadoop-3.4.2`, hdfs jar
`87f1a7ae…` = S1's base, not modified; JDK 1.8.0_514 as S1). Golden state rebuilt with S1's `golden.sh` (only `BASE`
changed, 15:56:38–15:57:36: `big` 49,152 one-byte blocks by concat, `legal` 10,000 blocks, `MissingBlocks` 0). Harness:
[`harness/holder/`](harness/holder/) — `HolderClient.java` (one command at a time over plain sockets: open / close a
connection, `getBatchedListing` ×m, `getBlockLocations`, `getFileInfo`; every call answered and its whole response read
before the next command; optional slow read: `d` = wait before reading, `p<ms>` = read the 4-byte length prefix, i.e. wait
until the server starts writing, then pause), `hrun.sh` (one run: NameNode + DataNode as S1's `run.sh`, stock settings,
plus `log4j.logger.org.apache.hadoop.ipc.Server=DEBUG` so the log shows the handler of each call and whether its response
was written whole by the handler or handed to the Responder — "Wrote partial"; a step file drives the client, full-GC
class histograms, `jmap -dump:live`), `hprof-paths.py` (an HPROF reader: strong object graph, BFS from the GC roots,
shortest root path of every response proto and `Server$RpcCall` with field names and referrers, the `LocatedBlockProto`s
reachable from each response, and a **dominance test**: is it still reachable when the edges `SelectionKey.attachment`
are removed), `steps-h*.txt`. Logs: [`logs/holder/`](logs/holder/) (per run: run log, client log, histogram summary,
filtered IPC debug lines, root-path reports, getconf; 72 files, < 0.6 MB). Three dumps written, analysed and deleted
(`logs/holder/deleted-dumps.txt`: h1 149,030,834 B `90f8ef3f…`, h2 251,813,312 B `250f2fa1…`, h3 509,028,033 B
`5c8aa7c3…`).

**Holder.** The `RpcCall` of the last response on a connection that the handler could not write in one non-blocking pass
stays the **attachment of that connection's key in the Responder's write selector**, and its `rv` (never cleared) keeps the
whole response message. Root path (h2 and h3 dumps, identical for every retained tree; thread named from the dump):

`"IPC Server Responder"` (Java-frame root; the same object is `Server.responder.writeSelector`, `Server.java:1701`, `:1707`)
→ `sun.nio.ch.EPollSelectorImpl.fdToKey` (`HashMap`) → `HashMap$Node.value` → `sun.nio.ch.SelectionKeyImpl`
→ `SelectionKey.attachment` → `org.apache.hadoop.ipc.Server$RpcCall` → `Server$RpcCall.rv` → `RpcWritable$ProtobufWrapper.message`
→ `GetBatchedListingResponseProto` / `GetBlockLocationsResponseProto` → the whole `LocatedBlockProto` tree.

Every hop has exactly one referrer (besides the `RpcCall`'s own `ResponseParams.this$1`), and every large response tree in
both dumps is **unreachable once the `SelectionKey.attachment` edges are removed** (h2: 1 of 1; h3: 7 of 7 response trees
+ their 7 `RpcCall`s — the 14 "only through the attachment" in `paths-d3.txt`); the other `RpcCall`s in the dumps are
`Connection.authFailedCall` placeholders with `rv = null`. Source (3.4.2): `processResponse(…, inHandler=true)` writes
what the socket takes (`channelWrite`, 8 KiB chunks, `:3911`, `:3923`); if bytes remain it re-queues the call and
registers the channel with **the call as attachment**, `channel.register(writeSelector, OP_WRITE, call)` (`:1900-1901`,
after `writeSelector.wakeup()`); the Responder finishes the write, nulls only `rpcResponse` (`:1876`) and sets
`key.interestOps(0)` (`:1810`) — the key stays registered with its attachment for the life of the connection; `rv` is
set at `:1210` (`:1262`) and never cleared (`:1175`). After the channel is closed the key is cancelled but stays in the
selector (with its attachment) until the Responder's **next** `select`, which only returns on another connection's
partial write (`wakeup`, `:1900`) or on its timeout, `ipc.server.purge.interval` = 15 min (`:1733-1734`, `:3383-3384`).
It is not U6's A1 path (the Listener's accept key → last accepted connection, `:1636`): a `Connection` holds no written
call, and accepting a new connection released nothing (h2 a5, h3 b3).

**Runs (all stock settings except bring-up and the IPC debug log; heap 4 GiB unless stated; 1 block = one
`LocatedBlockProto`, `big` = 49,152):**

| Run | What | Readings (full-GC histograms: `LocatedBlockProto` count, live heap) |
|---|---|---|
| h1 (15:59) | 1 connection, calls read at once (no pause): batch m=2, small call, `getBlockLocations`, close, new connection, batch m=3 | **nothing retained** (LBP 1 at every step, 73 MB): every response (14–43 MB) "Wrote N bytes" whole by the handler on loopback — never reached the Responder |
| h2 (16:01) | as h1, client waits 2 s before reading | batch m=2 (partial write) → **98,307 retained** (145 MB); small call on the same connection → still 98,307; dump d1 → root path above; fast `getBlockLocations` (written whole) → still the batch tree; **slow** `getBlockLocations` → batch tree gone, 49,154 (attachment replaced); close + 20 s → 49,154; new connection + small call → 49,154; new connection fast batch m=3 (whole) → 49,154; new connection slow batch m=3 → **147,460** (the closed connection's key dropped at this wakeup, the new call attached); close + 10 s → 147,460 |
| h3 (16:05) | 12 connections (> 10 handlers), one slow batch m=1 each, kept open | **589,837 = 12 × 49,152** (502 MB); the 12 retained calls ran on 7 handlers (handlers 4 and 8 three each, handler 3 two), one reader thread (default) → per connection, not per handler or reader; close 6 + 20 s → still 12; new connection small call → 12; slow `getBlockLocations` on it → **344,072 = 7 trees** (6 open + the new one); dump d3: 7 trees, all dominated by the attachment; all 13 closed 16:08:39 → still 7 at 16:10:45 … 16:20:47; **released between 16:20:47 and 16:22:48** (last Responder write 16:07:12 + 15 min = 16:22:12: the select timeout), 73 MB after |
| h4t-v1 (16:27) | 2 GiB; per step a new connection, one batch m=4 (196,608 blocks, 58.5 MB response), client waits 2 s before reading, kept open; 20 steps | grows 1 tree per connection to 9 trees (1,335 MB), then flat: from call 9 the build took longer than the 2 s wait (first byte 2.8–4.8 s), the client was already reading and the responses were written whole — a client-timing artifact, so the client got `p<ms>` (pause after the first response bytes) and the run was repeated as h4t |
| **h4t** (16:30) | as h4t-v1 with `p2000` | 1 tree per answered call, linearly: c10 = **1,966,121 LBP, 1,478.7 MiB live** (≈ 142 MiB = 759 B/block per tree); the **11th call** (only one call in flight, all 10 earlier calls answered) took **`OutOfMemoryError: GC overhead limit exceeded`** in handler 0 (`createLocatedBlock`), returned to the client as a `RemoteException` after 24.8 s; `GcTimeMonitor` died of an uncaught OOM (`.out`) |
| h4c1 (16:32) | as h4t but each connection closed after its answer | **at most 1 tree** (196,613 LBP, 189 MiB) for all 20 calls — each new partial write drops the previous closed key; no OOM |
| h4c2 (16:35) | as h4t but the client reads at once | calls 1–13 written whole → 0 trees; call 14 had a partial write → 1 tree kept (its connection open) to the end; no OOM: retention depends on whether the client drains slower than the handler writes |
| **h5** (16:37) | **JVM-default heap (30.0 GiB, `MaxHeapSize` 32,210,157,568), `legal` file (10,000 blocks, no concat), m = 100** → 1,000,000 located blocks, 297,026,040 B per response; one call at a time, new connection per call, `p2000`, kept open | linear: c10 7,730.8 MiB, c20 15,018.1, c30 **22,305.3 MiB** (30 trees; 728 MiB = 764 B/block per tree, 2.57 × the serialized size); call 31 answered (15 s); **call 32 took `OutOfMemoryError: GC overhead limit exceeded`** (handler 0 in `PBHelperClient.convertLocatedBlock` under `ClientNamenodeProtocolServerSideTranslatorPB.getBatchedListing`) after 281 s of GC thrash, 16:47:41; end histogram 31,003,101 LBP = 31 trees, 23,033.7 MiB live |

**How many, what releases them, bound.** One retained response per connection — the last response on it that went through
the Responder — whatever the handler count (h3: 12 > 10 handlers, 7 handlers; h5: 31) and reader count. Released when (1) a
later response **on the same connection** goes through the Responder (replaced, h2), or (2) the connection is closed **and**
the Responder selects again: at the next partial write of any connection (h2, h3, h4c1) or after `ipc.server.purge.interval`
= 15 min (h3). Not released by small calls (h2, h3), by large calls written whole by the handler (h2), by closing alone (h2,
h3), by a new accepted connection (h2, h3), or by any time < 15 min. Whether a response reaches the Responder depends on the
client draining the socket more slowly than the handler writes it (h1 vs h2, h4c2): on a real network a response of tens of
MB is normally written in part; on loopback it is a race — which explains S1's "released only sometimes" (CC-3, CA-8G:
consistent, not checked). At defaults the count is bounded only by open connections: `ipc.server.max.connections` = 0 (no
limit, `:4020-4022`, `:4089-4090`); idle connections are closed only when there are ≥ `ipc.client.idlethreshold` = 4,000
(`:4138`) and only after 2 × 10 s idle (`:4014`), and a periodic small call keeps a connection busy without releasing its tree.
**Bound ≈ (open connections + connections closed since the Responder's last select) × the largest response tree**, the tree
≈ 2.6 × the serialized response (≈ 760 B per located block, replication 1). At the 30 GiB default heap: ≈ 30 trees of a
legal 1,000,000-block batched response (measured: OOM at the 32nd sequential call, h5); ≈ 8 trees of S1's 4,915,200-block
response; `getBlockLocations` of a legal 10,000-block file ≈ 7.6 MB per tree → ≈ 4,000 connections (at the idle-scan
threshold, which a busy connection escapes).

**Is it an OOM path by itself?** Yes, on this evidence: h5 reaches `OutOfMemoryError` at the JVM-default heap with every
setting at its default, legal data (no `concat` bypass, no file over `max-blocks-per-file`), and **no concurrency** — one call
in flight at a time, each answered and read whole, 31 kept-open connections of a slow-reading client. In S1 it is an
amplifier: it adds the trees of the last answered calls (one per attacker connection) to the concurrent builds (CC's near
miss, I3's thrash, the plateau after the attack). The per-call size comes from OC-266's per-path location budget (or any
large located response); the multiplicity comes from connections, not handlers. A one-line release (`call.rv = null`
next to `call.rpcResponse = null` at `:1876`, or `key.attach(null)` after `interestOps(0)` at `:1810`) would be the
natural intervention for a design (not tried here).

**Cleanup.** No process left (`ps -u jason92`: only the login session); no `.hprof` on `/mydata`; distribution copy and golden
block data deleted. Left on `pc85`: `/mydata/jingsong-oom/S1-holder/` ≈ 140 MB (`runs/` 37 MB, `golden/` 103 MB = name
directory + logs, `harness/`, run outputs, `deleted-dumps.txt`); `/mydata/jingsong-oom/S1/` untouched; `/mydata/s4/` empty.
