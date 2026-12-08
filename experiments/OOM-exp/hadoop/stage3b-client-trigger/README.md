# Hadoop — stage 3-b client trigger check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-b--client-trigger-check); Hadoop privilege
levels (unauthenticated client / any user name / job submitter / admin, owner 2026-12-03):
[`../node-requirements.md`](../node-requirements.md). Analysis by a fresh agent per case; confirm runs only on the
owner's word. Vocabulary as in the [Cassandra README](../../cassandra/stage3b-client-trigger/README.md).

## Counts (2026-12-07)

| Reach · lowest level | Cases |
|---|---|
| True positives / analysed | 14 / 11 (pending U11, U12, B30) |
| **Client-triggerable alone** | 9 — unauthenticated client 2 (C1; C5 by code, stage 2 ran as any user name), any user name 5 (U2, U4, U6, C7, S1), job submitter 2 (U3, B10) |
| **Given a condition** | 2 — B8 (NodeManager heap ≤ 3 GiB · job submitter), B9 (NameNode heap ≤ 16 GiB · any user name); both conditions are the shipped JVM-default heap on smaller hosts (¼ of RAM: ≤ 12 GiB and ≤ 64 GiB of RAM) |
| Not client-triggerable | 0 |
| Blast radius | NameNode (all HDFS users) 7 (C1, U2, U4, U6, C7, B9, S1; exit, RPC dead or service lost until restart in C1, U6, C7, B9, S1; heap pinned with caught handler OOMs in U2, U4); ResourceManager 1 (U3: halts, YARN down cluster-wide); DataNode 1 (C5: heap pinned, caught xceiver OOMs, other users' writes slowed or timed out); NodeManager 2 (B8, B10: halt at small heaps, every tenant's containers and shuffle outputs on the node) |
| Confirm runs | 0 run (no nodes in this lane). Recommended 5: C1 (Kerberos arm), C5 (T-noNN: raw writeBlock with no user name or NameNode call), U4 (WebHDFS as `dr.who` in a 1777 directory), B8 (victim job on the attacked NodeManager), B10 (victim job, low priority). Not worthwhile 6 (U2, U3, U6, C7, B9, S1: stage 2 already ran as a claimed non-superuser or job submitter with a separate victim); optional extras: U3 REST `dr.who` and Kerberos (no OOM expected), C7 WebHDFS without a user name, B9 stage-2 extension E21/E22 (default heap, 2^21–2^22 blocks) |

## Per case

| Case | Reach (analysis) | Lowest level (analysis) | Label |
|---|---|---|---|
| [C1](C1.md) | alone | unauthenticated client | alone · unauthenticated client; NameNode exits (all HDFS users), repeatable, same code on the RM (verified) and every IPC server; pre-auth under Kerberos too (code, not run) |
| [U2](U2.md) | alone | any user name | alone · any user name (denied concat to `/`; any principal, no grant, under Kerberos); active NameNode heap pinned for its life, caught handler OOMs, other users' small RPCs slowed (p99 ≈ 5 s at 30 GiB) |
| [U3](U3.md) | alone | job submitter | alone · job submitter; RM halts (cluster-wide YARN loss, all applications forgotten with recovery off), repeatable; simple auth only (Kerberos parses at submit, caught; code) |
| [U4](U4.md) | alone | any user name | alone · any user name (owns one inode); active NameNode heap pinned for its life, caught handler OOMs, exit on the next call after a restart (RS-E); also unauthenticated client (WebHDFS as dr.who) given a world-writable directory, code reading |
| [C5](C5.md) | alone | unauthenticated client | alone · unauthenticated client; DataNode heap pinned, caught xceiver OOMs, other users' writes slowed or timed out at the shipped heap, repeatable on every DataNode; any user name under Kerberos (no-NameNode path: code, not run) |
| [U6](U6.md) | alone | any user name | alone · any user name; active NameNode RPC dead for all HDFS users and DataNodes (exit in 2/4 two-GiB runs), restart needed, repeatable; any principal, no grant, under Kerberos |
| [C7](C7.md) | alone | any user name | alone · any user name; NameNode exits or RPC dead (all HDFS users), crash loop on restart at the same heap; lower by code: unauthenticated client (WebHDFS) given a 1777 /tmp |
| [B8](B8.md) | given NodeManager heap ≤ 3 GiB | job submitter | given NodeManager heap ≤ 3 GiB · job submitter; NodeManager exits (halt -1), its node's containers and shuffle outputs lost for every tenant, repeatable per NM; above the boundary ≈ 3.65 GB pinned for the NM's life (3.5 GiB: 45 min ≈ 100 % GC) |
| [B9](B9.md) | given NameNode heap ≤ 16 GiB | any user name | given NameNode heap ≤ 16 GiB · any user name; active NameNode (all HDFS users), service lost during and after the attack, exit 1/3 at 2 GiB, file persists so repeatable |
| [B10](B10.md) | alone | job submitter | alone · job submitter; NodeManager halts at 4/8 GiB heaps, caught OOMs and ≈ 21.5 GB pinned until restart at the shipped default heap, repeatable on every NM the job reaches |
| [S1](S1.md) | alone | any user name | alone · any user name; active NameNode down for all users until restart (caught handler OOMs), file persists so repeatable; any principal, no grant, under Kerberos |

**Owner calls (C1):** approve a Kerberos confirm arm (SASL auth byte −33 with no ticket reaches the same allocation before
authentication — code reading only); whether stage 2 (no identity sent under `simple`) already counts as confirmed.

**Owner calls (U2):** inherits stage 2's open question (is a caught handler OOM, NameNode still serving, a strong enough
endpoint). Note: WebHDFS `op=CONCAT` without `user.name` (runs as `dr.who` under `simple`) reaches the same builders but
the 64 KiB header limit caps it at ≈ 1.5 MiB per handler, so no OOM; the level stays "any user name".

**Owner calls (2026-12-07 batch, from each case file):**
- **Cross-case (U6, code only):** under `simple`, a connection context with no `userInfo` gives a null user, and `NameNode.getRemoteUser` then falls back to the NameNode's own user, the superuser (`ProtoUtil.java:124-131`, `Server.java:2691`, `NameNode.java:835-838`). If that holds, a client that claims no name acts as the superuser. Does that count as "unauthenticated client", for every Hadoop RPC case including the admin-only ones? Not run.
- **World-writable directory (U4, C7, S1, B9):** is a writable home directory or `/tmp` part of "any user name" (as filed) or a condition? WebHDFS as `dr.who` would lower U4 and C7 (and B9 reading a world-readable file) to "unauthenticated client" given a 1777 directory; the JobHistory server creates a 1777 `done_intermediate` (`HistoryFileManager.java:713-714`), but its parents end up 0770 (C7's reading). Code only.
- **Heap conditions (B8, B9):** is the heap boundary a 3-b condition or only the V7 budget (then `alone`)? B9: the attacker picks N, so 2^21–2^22 blocks would likely reach the 30 GiB default (E21/E22, not run).
- **C5:** approve T-noNN, or accept the code-only "unauthenticated client"; stage 2's caught-OOM endpoint question carries over.
- **U3:** does stage 2 (claimed non-admin `mallory` with a victim) count as `(confirmed)`?; HA and recovery-on crash loop inferred, not run.
- **U4:** HA standby replays the same edits (heap fills there too; code).
- **B10:** which blast radius heads the label (exit verified at 4/8 GiB; caught OOMs and pinned heap at the default); whether the T arms alone show harm to others.
- **B8 (outside OOM-exp):** `..` in a map ID might expose another application's map output; unchecked.
- **S1:** A4's retained-tree holder reached an OOM with legal data and no concat — a separate candidate, not part of this label.
