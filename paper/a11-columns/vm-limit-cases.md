# A11 — cases that end in `OutOfMemoryError: Requested array size exceeds VM limit`

Written 2026-12-10 for the owner ruling of 2026-12-10: a `Requested array size exceeds VM limit` error is **not** counted
as a heap OOM. Cases that end in it keep their results, annotated with how the shipped deployment actually responds, and
a case is **FLAGGED** when the same trigger also leads to a real heap OOM, or to the process dying, under realistic
conditions. Read-only analysis of the case files, stage 3-b files, owner rulings and the pinned sources; nothing was run.
Every claim is marked **run** (a recorded run, with n/n) or **by code** (source reading or arithmetic, not run).

Pinned sources: Cassandra 5.0.9 (`systems/cassandra/source`, permalinks to `cassandra-5.0.9`), Hadoop 3.4.2
(`systems/hadoop/source`, `rel/release-3.4.2`), HBase 2.6.7 (`systems/hbase/source`, `rel/2.6.7`).

Machine sizes used for "realistic heap" (owner 2026-12-10, `paper/TODO-ATC27.md` A11): Cassandra min(½ RAM, 31,744 MiB)
(G1, 16 MiB regions) → ≈ 16 GiB on a 32 GiB machine, 31,744 MiB on a 128 GiB machine; Hadoop and HBase the JVM default
¼ RAM → ≈ 8 GiB and ≈ 32 GiB (the case files measured 30.0 GiB on the 125 GiB nodes). Hadoop's daemons run JDK 8
Parallel GC (old generation ≈ ⅔ of the heap; U3 case §2.3).

## Summary

| Case | System | Shipped response to the error | Observed (VM-limit flavour) | Real-OOM path (same client, same privilege) | Class | FLAG? |
|---|---|---|---|---|---|---|
| **U18** | Cassandra | `-XX:OnOutOfMemoryError="kill -9 %p"` fires on any `OutOfMemoryError`; without it Cassandra's own `JVMStabilityInspector` would turn a non-heap OOM into a forced `Java heap space` OOM | node killed (exit 137): 3/3 at 2,048 MiB, 1/1 at 8,192 MiB, 3/3 at the shipped 31,744 MiB | **yes, run**: one 1.90 GiB frame → heap OOM 3/3 at 2,032 MiB (alive 3/3 at 2,048); 17 frames on 17 connections → heap OOM + kill at 31,744 MiB (1/1, exploratory). By code ≈ 8–9 frames at a 16 GiB heap | (a) + (b) | **FLAG** |
| **B30** | Cassandra | as U18 | node killed (exit 137): 3/3 at 2,048, 1/1 at 8,192, 3/3 at 31,744 MiB; four secondary sites 1/1 each at 2,048 | **yes, run**: n = 2²⁸ (one frame) → heap OOM 3/3 at 2,048 and 3/3 at 3,200 MiB (counted already); 2 frames of n = 2,147,483,645 → heap OOM + kill at 31,744 MiB (1/1, exploratory). By code one such frame is a heap OOM at a 16 GiB heap | (a) + (b) | **FLAG** |
| **U3** | Hadoop (RM) | no JVM OOM flag in the shipped scripts; the RM's own `YarnUncaughtExceptionHandler` calls `ExitUtil.halt(-1)` on **any** `OutOfMemoryError` on the launcher thread | RM halted, exit 255: 3/3 at 2 GiB, 1/1 at 4, 8, 16 GiB, 3/3 at the JVM-default 30.0 GiB; password/alias/secret sites 1/1 each | **only at small heaps, run**: a 2 GiB claim → `Java heap space` + halt 3/3 at 2 GiB, 1/1 at 3 GiB; allocated harmlessly at 3.5 and 4 GiB (1/1 each). One claim per parse (≤ 2 GiB); several overlapping launches would be needed above ≈ 3 GiB (by code, not run; the test cluster allowed one launch at a time) | (a); (b) only ≤ 3 GiB | **FLAG** (process lost) |
| **U34** | Hadoop (NN) | no JVM OOM flag; `NameNode.main` catches `Throwable` → `terminate(1)` | every NameNode start exits 1: 9/9 at 2 GiB, 9/9 at the JVM-default 30.0 GiB | **yes at small/medium heaps**: 2³⁰ − 1 keys → `Java heap space` 3/3 starts at 2 GiB (run), allocated at 8 GiB (1/1, run). By code the largest sub-limit count (2,147,483,645, in both `numKeys` and `numTokens`) requests two 8 GiB arrays, a heap OOM at the 8 GiB default heap of a 32 GiB machine but not at ≈ 30–32 GiB. The start fails at every heap anyway (any malformed newest image stops every start, run) | (a); (b) by code up to ≈ 24 GiB heap | **FLAG** (process lost; outage independent of the OOM) |
| C10 | HBase (RS) | not applicable: no VM-limit error. Netty's own `OutOfDirectMemoryError` is thrown by Netty code, so `bin/hbase`'s `OnOutOfMemoryError=kill -9` does not fire | RS up 3/3 at 2 GiB and 3/3 at the shipped 30.0 GiB; other users ≥ 94 % successful | not applicable (direct memory, not a heap array) | (d) — false match ("JVM limit" = Netty's direct limit); verdict **retry**, not a true positive | no |
| B19 (note) | Cassandra | as U18 | `S_vm` arm only (diagnostic, not counted): 1/1 kill at 15,872 MiB | the counted arm T2 is a real heap OOM (3/3 at 2 GiB); at the shipped 31,744 MiB one frame survives (0/3); concurrent frames not run | (d) — verdict does not rely on the VM-limit error | no |

No other true positive relies on the VM-limit error: a grep for `VM limit` / `Requested array size` / `exceeds VM limit`
over the three `_INDEX.md` files, every case folder and the stage 3-a/3-b folders finds only U18, B30, U3, U34, B19's
diagnostic `S_vm` arm, and two Hadoop case files (B32 `DataTransfer.vintPrefixed…:366`, B13
`yarn.nodemanager.container-diagnostics-maximum-size…:342`) and one HBase case file (`CellBlockBuilder.decompress…:221`)
that each state the VM-limit flavour is **not** reachable there. The HBase C10 and `NettyHBaseSaslRpcServerHandler`
(untracked) hits are "JVM limit" (Netty's direct-memory limit), not this error.

**Update 2026-12-10 (A17 re-runs):** at the shipped 31,744 MiB heap, with a frozen design and a matched control,
U18 (17 forged-peer frames of 1.90 GiB) and B30 (two frames declaring n = 2,147,483,645) each gave **3/3
`Java heap space`** followed by the shipped `kill -9`, with no VM-limit line
(`../../experiments/OOM-exp/cassandra/default-heap/U18/`, `.../B30/`). Their real heap OOM at the default no longer rests
on one exploratory run; `default-heap.py` now takes their category from the A17 table ("yes"). The U18 and B30 sections
below describe the state before these runs.

## The rulings

- **Hadoop, 2026-12-06** ([`experiments/OOM-exp/hadoop/node-requirements.md`](../../experiments/OOM-exp/hadoop/node-requirements.md)
  lines 44–51), quoted:
  > **Owner rulings of 2026-12-06** (wave-1 stage-1 designs; apply to every Hadoop case):
  > - **A caught OOM counts as a true positive.** […] A process exit, where it happens, is reported as the stronger endpoint.
  > - **A single allocation the JVM refuses counts as an OOM endpoint** (U3): both flavours, labelled — `Requested array size
  >   exceeds VM limit` (any heap) and `Java heap space` for one oversized request.
- **Cassandra:** the coordinator applied the Hadoop ruling to Cassandra (U18 case §4 owner note 1, B30 case §4 owner
  note 1); the owner's confirmation for Cassandra was an open owner call in both case files. B19 had treated its VM-limit
  arm as diagnostic.
- **HBase:** carried over and confirmed by the owner 2026-12-09
  ([`experiments/OOM-exp/hbase/node-requirements.md`](../../experiments/OOM-exp/hbase/node-requirements.md) lines 81–82).
- **2026-12-10 (this note):** the VM-limit flavour is no longer counted as a heap OOM; the `Java heap space` half of the
  2026-12-06 ruling ("one oversized request") is not changed by it.

---

## U18 — Cassandra `ByteBufferUtil.read`, forged internode peer declares a `READ_RSP` digest length

Files: [case file](../../experiments/OOM-exp/cassandra/cases/ByteBufferUtil.read--forged-peer-declared-length-internode/ByteBufferUtil.read--forged-peer-declared-length-internode.md)
(§2.1, §3.3, §3.4, §4), [stage 3-b](../../experiments/OOM-exp/cassandra/stage3b-client-trigger/U18.md),
[`_INDEX.md` row 172](../../experiments/OOM-exp/cassandra/cases/_INDEX.md), run logs `logs/runs/<run>/` in the case folder.

**1. Error and site.** `new byte[length]` at
[`ByteBufferUtil.java:449`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/ByteBufferUtil.java#L444-L452),
reached from `readWithVIntLength`
([`:382-389`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/ByteBufferUtil.java#L382-L389);
only a negative length is refused) for the digest, the first field of a `READ_RSP` payload
([`ReadResponse.java:327`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/ReadResponse.java#L327)).
Declared length L = 2,147,483,647 in a 5-byte vint; the JVM's largest `byte[]` is 2,147,483,645 (case §2.1 step 6).
**Peer-controlled**: the length comes from an unsolicited message of a forged internode peer accepted without
credentials (`AllowAllInternodeAuthenticator`, `internode_encryption: none`); the internode limits charge the message's
16 wire bytes ([`InboundMessageHandler.java:126-140`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundMessageHandler.java#L126-L140)).

**2. Shipped response.**
- Launch scripts: `JVM_ON_OUT_OF_MEMORY_ERROR_OPT="-XX:OnOutOfMemoryError=kill -9 %p"`
  ([`conf/cassandra-env.sh:209`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra-env.sh#L209)),
  passed by [`bin/cassandra:195-196`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/bin/cassandra#L195-L196);
  HotSpot runs it for every `OutOfMemoryError` it throws, the VM-limit one included, after
  `-XX:+HeapDumpOnOutOfMemoryError` ([`conf/jvm-server.options:120`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/jvm-server.options#L120)).
- Code around the site: `processSmallMessage` catches `Throwable` and calls `JVMStabilityInspector.inspectThrowable`
  ([`InboundMessageHandler.java:176-181`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundMessageHandler.java#L176-L181)).
  For an `OutOfMemoryError` that is not "Java heap space", `inspectThrowable` calls `forceHeapSpaceOomMaybe`, which
  **deliberately allocates `long[Integer.MAX_VALUE / 2]` arrays in a loop until a real `Java heap space` OOM occurs**, then
  rethrows ([`JVMStabilityInspector.java:105-131`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/JVMStabilityInspector.java#L105-L131),
  [`:193-205`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/JVMStabilityInspector.java#L193-L205);
  CASSANDRA-15214/17128). So even without the kill hook, the shipped code converts this error into a real heap OOM
  (by code; in the runs the kill fired first and no `JVMStabilityInspector` line appears, case §3.3).
- Observed (run): VM-limit flavour → banner, `kill -9`, exit 137: **3/3 at 2,048 MiB** (7.0–7.1 s, with dump), **1/1 at
  8,192 MiB**, **3/3 at the shipped 31,744 MiB** (3.35–3.39 s); every CQL probe failed afterwards (case §3.3 TVM_r1–r3,
  §3.4 TVMDEF_r1–r3, TVM8G_r1). Controls: 768 MiB declared alive 3/3 (`EOFException`, node serving), well-formed 3/3.

**3. Real-OOM path.**
- Single frame, sub-limit (run): L = 2,040,109,465 (1.90 GiB, 122 G1 regions) → `Java heap space` + kill **3/3 at
  2,032 MiB**, 1/1 at 1,792, 1,920, 1,984, 2,016 MiB; **alive 3/3 at 2,048 MiB** (with 1.4–1.7 s of back-to-back full GCs,
  probe latency up to 1.24 s) and alive 1/1 at 31,744 MiB (THEAPDEF_r1). (Case §3.3, §3.4.) The largest sub-limit L,
  2,147,483,645, is 129 regions; by code it fails one frame up to ≈ 2,150 MiB on an idle node and higher on a loaded one.
- Concurrent frames (run, exploratory): **17 frames of 1.90 GiB on 17 connections, sent within 1 ms → 16 arrays live
  (1,952 humongous regions), the 17th refused → `Java heap space` + kill at the shipped 31,744 MiB heap, 1/1**
  (OMULTI_r1, case §3.4). The 40 internode event loops parse connections in parallel (case §2.3).
- No earlier cap: `internode_max_message_size` (128 MiB) and the receive reserves see 16 wire bytes; the frame cap
  (< 2¹⁷ B) bounds bytes, not the declared length; `max_value_size` is not on this path (case §2.2 D2–D5).
- Machine sizes (by code, from the region arithmetic of case §2.4 and the measured 87 MiB idle baseline): 32 GiB machine →
  ≈ 16 GiB heap (1,024 regions) → ≈ 8–9 overlapping 1.90 GiB frames (≈ 8 at L = 2,147,483,645); 128 GiB machine →
  31,744 MiB → 17 frames (run 1/1). Each costs one 45-byte connection.

**4. Class: (a) + (b) — FLAG.** At the shipped configuration the node is killed by `kill -9` (and Cassandra's own code
would force a heap OOM anyway); the same unauthenticated peer reaches a real heap OOM with sub-limit lengths, at
≤ 2,032 MiB with one frame (3/3) and at the shipped 31,744 MiB with 17 concurrent frames (1/1, exploratory — the only
heap-OOM reading at the shipped heap, and a single run).

**5. Annotation.** *Not a heap OOM: the JVM refuses the single declared array, and the shipped `OnOutOfMemoryError=kill -9`
kills the node anyway (3/3 at the shipped 31,744 MiB); the same unauthenticated peer reaches a real heap OOM with 1.90 GiB
declarations — one frame at heaps up to 2,032 MiB (3/3) and 17 concurrent frames at the shipped 31,744 MiB (1/1,
exploratory).*

---

## B30 — Cassandra `Message.deserializeParams`, forged internode peer declares a `FORWARD_TO` count

Files: [case file](../../experiments/OOM-exp/cassandra/cases/Message.deserializeParams--forged-peer-declared-count-before-size-check/Message.deserializeParams--forged-peer-declared-count-before-size-check.md)
(§2.1, §3.3, §3.4, §4), [stage 3-b](../../experiments/OOM-exp/cassandra/stage3b-client-trigger/B30.md),
[`_INDEX.md` row 173](../../experiments/OOM-exp/cassandra/cases/_INDEX.md).

**1. Error and site.** `new long[count]` then `new ArrayList<>(count)` at
[`ForwardingInfo.java:103-104`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/ForwardingInfo.java#L98-L104),
called from the header parse `extractHeader`
([`InboundMessageHandler.java:126`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundMessageHandler.java#L126))
**before** `inferMessageSize` (`:128`) and `acquireCapacity` (`:140`). Declared count n = 2,147,483,647 (5-byte vint).
**Peer-controlled** (forged, unauthenticated internode peer, as U18). Secondary VM-limit sites (run 1/1 each at 2,048 MiB):
`CUSTOM_MAP` value length (`ByteArrayUtil.java:266`), `SNAPSHOT_RANGES` count (`RangesSerializer.java:54`), `ECHO_REQ`
carrier, gossip SYN digest count (`GossipDigestSyn.java:67`).

**2. Shipped response.** Launch scripts as U18 (`kill -9`). Code: an exception from the header parse goes to
`fatalExceptionCaught`, which calls `JVMStabilityInspector.inspectThrowable` and closes the connection
([`InboundMessageHandler.java:286-300`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundMessageHandler.java#L286-L300));
for an OOM that again means `forceHeapSpaceOomMaybe` (forced real heap OOM, by code, as U18). Observed (run): VM-limit
flavour → `kill -9`, exit 137: **3/3 at 2,048 MiB, 1/1 at 8,192 MiB, 3/3 at the shipped 31,744 MiB** (3.39–3.45 s); the
per-peer counters never count the message (case §3.4, §4).

**3. Real-OOM path.**
- Single frame, sub-limit (run, counted): n = 2²⁸ → `long[]` of 2 GiB + `Object[]` of 1 GiB → `Java heap space` + kill
  **3/3 at 2,048 MiB, 1/1 at 2,560 and 3,072, 3/3 at 3,200 MiB; alive 1/1 at 3,328 MiB**. This flavour already carries the
  verdict at the ideal 2,048 MiB budget under the standing rule (case §4).
- Largest sub-limit n = 2,147,483,645 at the shipped 31,744 MiB (run): one frame **survives** (16 GiB `long[]` + 8 GiB
  `Object[]` allocated, JVM-wide stops of 3.37 s and 2.06 s, probe 173/174; THEAPDEF_r1); **two such frames on two
  connections, 1 ms apart → `Java heap space` + kill, 1/1** (OMULTI_r1, exploratory).
- No earlier cap: the header is parsed before the size check and the reserves, and the size check would read only the
  parameter's 5-byte length (case §2.1.2).
- Machine sizes (by code): 32 GiB machine → ≈ 16 GiB heap: one frame with n = 2,147,483,645 asks for a 16 GiB `long[]`
  alone, which does not fit → heap OOM with **one** frame; 128 GiB machine → 31,744 MiB: two frames (run 1/1).

**4. Class: (a) + (b) — FLAG.** Killed at the shipped config by `kill -9`; a real heap OOM from the same peer is the
counted 2²⁸ arm (3/3 at 2,048 MiB, up to 3,200 MiB) and, at the shipped heap, two concurrent maximum-count frames (1/1,
exploratory). The verdict does not depend on the VM-limit flavour; only the shipped-heap reading does (case owner note 1).

**5. Annotation.** *Not a heap OOM in its VM-limit form, but the shipped `OnOutOfMemoryError=kill -9` kills the node
(3/3 at the shipped 31,744 MiB); the same peer gets a real heap OOM with a smaller count (n = 2²⁸: 3/3 at 2,048 MiB, up to
3,200 MiB) and, at the shipped heap, with two concurrent frames of n = 2,147,483,645 (1/1, exploratory).*

---

## U3 — Hadoop `Token.readFields`, crafted AM tokens blob halts the ResourceManager

Files: [case file](../../experiments/OOM-exp/hadoop/cases/Token.readFields--amlauncher-claimed-token-length-halts-rm/Token.readFields--amlauncher-claimed-token-length-halts-rm.md)
(§2.1, §2.3, §2.4, §3.1, §4), [stage 3-b](../../experiments/OOM-exp/hadoop/stage3b-client-trigger/U3.md),
[`_INDEX.md` row 15](../../experiments/OOM-exp/hadoop/cases/_INDEX.md), logs `logs/<run>/rm1-fatal.txt`, `endpoint.txt`.

**1. Error and site.** `identifier = new byte[len]` at
[`Token.java:311`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/security/token/Token.java#L308-L317)
(also the password `:316`, alias `Text.java:331`, secret `Credentials.java:439`), parsed on an `ApplicationMasterLauncher`
thread ([`AMLauncher.java:228-236`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/amlauncher/AMLauncher.java#L228-L236)).
Declared length 2,147,483,647 (vint) in a 21-byte blob. **Client-controlled**: the job submitter's own
`ContainerLaunchContext.tokens`, not parsed at submit under `simple` auth
([`RMAppManager.java:393-406`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/RMAppManager.java#L393-L406)).

**2. Shipped response.**
- Launch scripts: none of `hadoop-functions.sh`, `hadoop-env.sh`, `yarn-env.sh` sets `-XX:OnOutOfMemoryError` or
  `ExitOnOutOfMemoryError` (grep of the 3.4.2 `bin/` and `conf/` trees; case §2.3); the heap is `-Xmx` from
  `HADOOP_HEAPSIZE_MAX` if set ([`hadoop-functions.sh:1492-1498`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/bin/hadoop-functions.sh#L1492-L1498)),
  else the JVM default ¼ RAM.
- Code: `AMLauncher.run` catches only `Exception`
  ([`:336-347`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/amlauncher/AMLauncher.java#L336-L347)),
  so the Error kills the pool thread and reaches the default handler set in
  [`ResourceManager.java:1777`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/ResourceManager.java#L1777):
  `YarnUncaughtExceptionHandler` calls `ExitUtil.halt(-1)` on **any** `OutOfMemoryError`
  ([`YarnUncaughtExceptionHandler.java:50-76`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/YarnUncaughtExceptionHandler.java#L50-L76)
  → `Runtime.halt`, [`ExitUtil.java:286-326`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/ExitUtil.java#L286-L326)).
  The process loss therefore comes from Hadoop's own handler, not from a JVM flag, and does not depend on the OOM flavour.
- Observed (run): RM exits with status 255, 1.5–3 s after one submission: **3/3 at 2 GiB, 1/1 at 4, 8 and 16 GiB, 3/3 at
  the JVM-default 30.0 GiB**; password/alias/secret sites 1/1 each; with recovery on (non-default) the recovered app halted
  the restarted RM again 900 s later (1/1). With recovery off the restarted RM has an empty application list (16/16).
  Controls CA (768 MiB claim) and CW 0/3 each; I1 0/6.
- Under Kerberos (not default) the blob is parsed at submit on an IPC handler that catches the Error, so the RM stays up
  (stage 3-b, by code, not run).

**3. Real-OOM path.**
- Single claim, sub-limit (run): L = 2,147,483,632 (a 2 GiB object) → `Java heap space` + halt **3/3 at 2 GiB, 1/1 at
  3 GiB**; at 3.5 and 4 GiB the array is **allocated** and the parse fails harmlessly (1/1 each; boundary (3, 3.5] GiB).
  One claim per application (attempt 2 fails at the magic, case §3.2 item 1), and one array per parse (the first short
  `readFully` ends it), so one submission can request at most ≈ 2 GiB.
- Concurrency (by code, **not run**): the launcher pool has 50 threads
  ([`ApplicationMasterLauncher.java:56-64`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/amlauncher/ApplicationMasterLauncher.java#L56-L64)),
  so several crafted applications whose AM containers are allocated together could hold several 2 GiB arrays at once.
  The arrays live only while being zeroed (sub-second), so a heap OOM needs roughly heap ÷ 2 GiB overlapping launches:
  ≈ 3–4 at the 8 GiB default heap of a 32 GiB machine, ≈ 10–15 at ≈ 30–32 GiB on a 128 GiB machine. That many AM
  launches at once needs a multi-node cluster and AM headroom (`maximum-am-resource-percent` 0.1); the test cluster (one
  NM) gave one launch at a time, and the design had no concurrency arm (case §2.4). Garbage from earlier harmless claims
  stays in the old generation (run: CA, 3.5/4 GiB) but a full GC reclaims it before an OOM, so it does not add up.
- No earlier cap: `ipc.maximum.data.length` bounds the 112–127-byte request; `tokensConf`'s 12,800-byte check is another
  field; `Text.DEFAULT_MAX_LEN` does not apply here (case §2.1).

**4. Class: (a) — FLAG (process lost); (b) only at heaps ≤ 3 GiB.** The RM is lost at every heap, but by its own halt on
any OOM, not by heap exhaustion; at the JVM-default heap no real heap OOM was shown, and the concurrent variant is
unverified.

**5. Annotation.** *Not a heap OOM: the JVM refuses the single claimed array, but the RM's own
`YarnUncaughtExceptionHandler` halts the process on any `OutOfMemoryError`, so the RM exits (status 255) at every heap up
to the JVM-default 30.0 GiB (3/3); a real heap OOM from the same submitter (a 2 GiB claim) was reached only at heaps up to
3 GiB.*

---

## U34 — Hadoop `FSImageFormatProtobuf.loadSecretManagerSection`, uploaded fsimage declares the key count

Files: [case file](../../experiments/OOM-exp/hadoop/cases/FSImageFormatProtobuf.loadSecretManagerSection--uploaded-image-declared-count-fails-every-start/FSImageFormatProtobuf.loadSecretManagerSection--uploaded-image-declared-count-fails-every-start.md)
(Summary F1, §2.4, §3.4, §3.5, §4), [stage 3-b](../../experiments/OOM-exp/hadoop/stage3b-client-trigger/U34.md),
[`_INDEX.md` row 30](../../experiments/OOM-exp/hadoop/cases/_INDEX.md), logs `logs/<run>/s<k>/nn-excerpt.txt`, `logs/summary.tsv`.

**1. Error and site.** `Lists.newArrayListWithCapacity(numKeys)` → `Object[numKeys]` at
[`FSImageFormatProtobuf.java:535-536`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImageFormatProtobuf.java#L531-L550),
followed by `newArrayListWithCapacity(numTokens)` (`:537-538`), both before any key is read; also `CACHE_MANAGER` `:557`.
Declared count 2,147,483,647 in a 13-byte section of a 127-byte image. **Client-controlled**: the image is uploaded by an
unauthenticated client to `/imagetransfer` (requestor check only when security is on,
[`ImageServlet.java:233`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/ImageServlet.java#L233)),
and parsed at the next NameNode start.

**2. Shipped response.** Launch scripts: no JVM OOM flag (as U3). Code: the image loop catches only `Exception`
([`FSImage.java:746`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImage.java#L746)),
so the Error reaches `NameNode.main`, which catches `Throwable`, logs "Failed to start namenode." and calls `terminate(1)`
([`NameNode.java:1971-1977`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/NameNode.java#L1971-L1977)).
Observed (run): **every start exits with status 1, 9/9 at 2 GiB and 9/9 at the JVM-default 30.0 GiB**, never falling back
to the older image; recovery by deleting the file 13/13. **The outage does not depend on the OOM** (F1, run): with the
pre-allocation bounded (I1) the start still fails 9/9 with an `IOException`, and A-NPE and A-HS-8G fail with an NPE
(1/1 each); only rejecting the image at upload (I2) keeps the NameNode starting (9/9).

**3. Real-OOM path.**
- Sub-limit count (run): `numKeys` = 2³⁰ − 1 (`Object[]` of 4 GiB) → `Java heap space` at `:536`, exit 1, **3/3 starts at
  2 GiB**; at **8 GiB the 4 GiB array is allocated** and the start fails with an NPE instead (1/1). Boundary not searched
  (predicted ≈ 6.0–6.5 GiB, case §2.4).
- Largest sub-limit counts (by code, **not run**): `numKeys` = `numTokens` = 2,147,483,645 requests two 8 GiB `Object[]`
  live at once (16 GiB). With Parallel GC (old ≈ ⅔ heap) this is a heap OOM up to a heap of roughly 24 GiB: at the 8 GiB
  default heap of a 32 GiB machine even one such array does not fit (heap OOM, by code); at ≈ 30–32 GiB on a 128 GiB
  machine both fit (old ≈ 20–21 GiB) and the start fails later with the NPE, not an OOM. The loader then loops
  2³¹ times adding nulls before failing (A-HS-8G took 25.4 s for 2³⁰), and the `CACHE_MANAGER` section is not reached.
- No earlier cap: nothing checks section counts against the section length (case §4 root cause a). One planted file
  acts at every start, so concurrency is not needed.

**4. Class: (a) — FLAG (process lost); (b) by code at default heaps up to ≈ 24 GiB, run only at 2 GiB.** The NameNode
cannot start at any heap. The FLAG is on process loss; note that the loss is caused by the malformed newest image itself
(F1), with the OOM only the form this payload's failure takes.

**5. Annotation.** *Not a heap OOM: the JVM refuses the declared 8 GiB list, and `NameNode.main` exits with status 1 at
every start (9/9 at 2 GiB and at the JVM-default 30.0 GiB); the outage does not need the OOM (any malformed planted newest
image stops every start), and a real heap OOM from the same upload was run only with 2³⁰ − 1 keys at 2 GiB (3/3; none at
8 GiB).*

---

## C10 — HBase `NettyRpcFrameDecoder` cumulation (checked: not a VM-limit case)

Files: [case file](../../experiments/OOM-exp/hbase/cases/NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections/NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections.md)
(header, Summary), [`_INDEX.md` row 22](../../experiments/OOM-exp/hbase/cases/_INDEX.md).

**Verdict first:** **retry** (`verified-gap · deployment`), not a true positive. The index row matched the search only
through "fill Netty's direct counter to the **JVM limit**".

1. **Error and site.** No `Requested array size exceeds VM limit`. Netty throws `OutOfDirectMemoryError` ("failed to
   allocate 167772160 byte(s) of direct memory (used: …, max: …)") when stalled partial frames, each ≤ 256 MiB
   ([`NettyRpcFrameDecoder.java:78`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L78),
   [`:96`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L96)),
   fill Netty's direct-memory counter. Lengths are client-controlled, but each is capped at 256 MiB.
2. **Shipped response.** `bin/hbase` passes `-XX:OnOutOfMemoryError="kill -9 %p"`
   ([`bin/hbase:894-897`](https://github.com/apache/hbase/blob/rel/2.6.7/bin/hbase#L894-L897)), but Netty's error is thrown
   by library code, not by the JVM, so the hook does not fire (case: "a library-thrown error: no `-XX:OnOutOfMemoryError`
   kill"). Observed (run): thrown and caught on the event loops, **RS up 3/3 at 2 GiB and 3/3 at the shipped 30.0 GiB**;
   other users' operations ≥ 94 % successful in every hold (0/6 meet the endpoint).
3. **Real-OOM path.** Not applicable to this ruling (direct memory, no heap array).
4. **Class: (d)** — not a VM-limit case; no FLAG from this ruling.
5. **Annotation.** *No VM-limit error here: "JVM limit" in this row is Netty's direct-memory limit; the case stays a
   retry.*

## B19 — Cassandra v4 LZ4 body (note; does not rely on the VM-limit error)

Files: [case file](../../experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed.md)
(lines 587, 642), [`logs/selfcheck.md`](../../experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/logs/selfcheck.md)
line 23, [`default-heap/B19/RESULTS.md`](../../experiments/OOM-exp/cassandra/default-heap/B19/RESULTS.md) lines 59–70.

- The optional `S_vm` arm (L = 2³¹ − 1 → `Requested array size exceeds VM limit` → `kill -9`, 0.3 s, **1/1 at 15,872 MiB**)
  was classed in stage 2 as "not budget exhaustion; not counted for V7" (diagnostic only). The verdict rests on T2: one
  22-byte frame declaring 1.90 GiB → real heap OOM **3/3 at 2 GiB** at
  [`Compressor.java:184`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Compressor.java#L184).
- At the shipped 31,744 MiB the T2 frame is allocated and survived **0/3** (A17 re-run); concurrent 1.9 GiB frames on
  different event loops ("16+ overlapping allocations") and the `S_vm` frame at 31,744 MiB were **not run** (RESULTS.md
  line 69). The `default-heap/README.md` line 19 already records that "OOM at 15,872 MiB only" was the `S_vm` arm.
- **Class: (d)** — the ruling changes nothing in B19's verdict. Annotation: *The only VM-limit reading (`S_vm`, 1/1 at
  15,872 MiB) was diagnostic and is not counted; the verdict rests on a real heap OOM at 2 GiB (3/3).*

## Where the files disagree or need updating

1. **A11 default-heap draft** ([`default-heap-draft.md`](default-heap-draft.md) rows for Cassandra U18, B30 and Hadoop U3,
   U34) marks all four "yes" for "OOM at the default heap". Under the 2026-12-10 ruling, U3 and U34 have **no heap-OOM
   reading** at the default heap (only the VM-limit flavour; the process is still lost), and U18 and B30 have a heap OOM at
   the shipped heap only from one exploratory multi-frame run each (1/1). The draft is generated by `default-heap.py` from
   the index text, so the fix belongs in the index annotations or the script, not in the draft.
2. **Cassandra ruling scope:** the U18 and B30 case files apply the 2026-12-06 Hadoop ruling "as the coordinator was told"
   and list its confirmation for Cassandra as an open owner call; the `_INDEX.md` rows 172–173 state it as "per the owner's
   2026-12-06 ruling" without that caveat. B19 treated the same flavour as diagnostic.
3. **U34 size:** the case file's title and stage-1 text say a 96-byte image; the runs, index and conclusion say 127 bytes
   (explained in case §3.6 "Deviations": the payload grew to 127 B).
4. **Upstream report** ([`../upstream-report/README.md`](../upstream-report/README.md) row 1, "Forged internode peer exhausts
   the heap", B31/B30/U18): for U18 and B30 the shipped-heap exhaustion is the exploratory multi-frame run (1/1 each); the
   single-frame shipped-heap kill is the VM-limit flavour.
