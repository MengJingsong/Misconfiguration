# Hadoop — stage 3-b client trigger check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-b--client-trigger-check); Hadoop privilege
levels (unauthenticated client / any user name / job submitter / admin, owner 2026-12-03):
[`../node-requirements.md`](../node-requirements.md). Analysis by a fresh agent per case; confirm runs only on the
owner's word. Vocabulary as in the [Cassandra README](../../cassandra/stage3b-client-trigger/README.md).

## Counts (2026-12-08)

| Reach · lowest level | Cases |
|---|---|
| True positives / analysed | 16 / 16 (U11, U12, B13, B30 added 2026-12-07, second batch; U31 added 2026-12-08) |
| **Client-triggerable alone** | 12 — unauthenticated client 3 (C1; C5 by code, stage 2 ran as any user name; U11 by code: REST as `dr.who`, kill verified in A-REST, stage 2 T arms ran as job submitter), any user name 6 (U2, U4, U6, C7, S1, U31), job submitter 3 (U3, B10, U12) |
| **Given a condition** | 4 — B8 (NodeManager heap ≤ 3 GiB · job submitter), B9 (NameNode heap ≤ 16 GiB · any user name), B13 (NodeManager heap ≤ 2 GiB · job submitter; only 2 GiB run), B30 (NameNode heap ≤ 16 GiB, ≤ 12 GiB for the holder alone · any user name); all conditions are the shipped JVM-default heap on smaller hosts (¼ of RAM: ≤ 8, ≤ 12 and ≤ 64 GiB of RAM) |
| Not client-triggerable | 0 |
| Blast radius | NameNode (all HDFS users) 9 (C1, U2, U4, U6, C7, B9, S1, B30, U31; exit, RPC dead or service lost until restart in C1, U6, C7, B9, S1, B30, U31 (U31: at the 30 GiB default heap, caught handler OOMs, DataNode declared dead 2/3; at 2/8 GiB only the large reads fail); heap pinned with caught handler OOMs in U2, U4); ResourceManager 3 (U3: halts, YARN down cluster-wide; U11: exits, every application forgotten with recovery off; U12: stops serving or exits, restart forgets every application); DataNode 1 (C5: heap pinned, caught xceiver OOMs, other users' writes slowed or timed out); NodeManager 3 (B8, B10, B13: halt at small heaps, every tenant's containers and shuffle outputs on the node; B13 caught launcher OOM in 1/3) |
| Confirm runs | 0 run (no nodes in this lane). Recommended 9: C1 (Kerberos arm), C5 (T-noNN: raw writeBlock with no user name or NameNode call), U4 (WebHDFS as `dr.who` in a 1777 directory), B8 (victim job on the attacked NodeManager), B10 (victim job, low priority), U11 (A-REST-full: new-application, unmanaged-AM submit and kill all over REST as `dr.who` at 2 GiB, with the victim probe), U12 (T-self-def: own submit-and-kill at the shipped default heap with no other user's app; A-REST as `dr.who` at 2 GiB), B13 (T1-2G with a victim user's long job on the same NodeManager), U31 (ST-net: the unmodified stock client on a second node over the LAN, one UGI per connection, at 2 GiB first, trees per connection from full-GC histograms, then the JVM default if ≥ 90 % are retained; victim probe). Not worthwhile 7 (U2, U3, U6, C7, B9, S1, B30: stage 2 already ran as a claimed non-superuser or job submitter with a separate victim); optional extras: U3 REST `dr.who` and Kerberos (no OOM expected), C7 WebHDFS without a user name, B9 stage-2 extension E21/E22 (default heap, 2^21–2^22 blocks), B13 T1 at 4 GiB (1.6 M files) or 7 simultaneous failures at the default heap, B30 R3-def (default heap, replication 3 on 3 DataNodes; could make it `alone`) and RO-8G (another user's mode-600 file) |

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
| [U11](U11.md) | alone | unauthenticated client (REST as dr.who; kill verified in A-REST, submit by code; job submitter verified) | alone · unauthenticated client; RM exits (YARN down, every user's applications forgotten with recovery off), repeatable per restart; A-LIST (OC-237) unauthenticated over REST (verified), A-UNREG job submitter; any principal, no grant, under Kerberos |
| [U12](U12.md) | alone | job submitter | alone · job submitter; RM heap filled by the attacker's own retained launch contexts (8 apps at 2 GiB, 136–137 at 30 GiB), RM stops serving or exits, restart forgets every app, repeatable; any principal under Kerberos; unauthenticated (REST dr.who) by code only |
| [B13](B13.md) | given NodeManager heap ≤ 2 GiB | job submitter | given NodeManager heap ≤ 2 GiB · job submitter; NodeManager exits (halt -1) 2/3 at 2 GiB, every tenant's containers and shuffle outputs on the node lost; else caught launcher OOM after ≈ 2 min GC stall; repeatable per NM; untested above 2 GiB |
| [B30](B30.md) | given NameNode heap ≤ 16 GiB | any user name | given NameNode heap ≤ 16 GiB (≤ 12 GiB for B30's holder alone) · any user name; active NameNode, service lost during and mostly after the attack, exit 1/3 at 16 GiB; anyone's traversable 10,000-block file suffices (no READ check), file persists so repeatable |
| [U31](U31.md) | alone | any user name | alone · any user name; active NameNode: no other user served at the shipped 30 GiB heap from ≈ 5 min before the OOM until restart, DataNode dead 2/3, caught handler OOMs; repeatable; any principal, no grant, under Kerberos |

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

**Owner calls (2026-12-07 second batch: U11, U12, B13, B30; from each case file):**
- **U11:** accept the code-based "unauthenticated client" (REST as `dr.who` passes the same gate for new-application and submit, `RMWebServices.java:345-358`, `:1862`, `:1887`; the kill as `dr.who` ran in A-REST), or keep "job submitter" until A-REST-full runs (as for C5); do stage 2's T arms count as `(confirmed)` at job submitter (as asked for U3)? The A-REC crash loop with recovery on is inferred, not run.
- **U12:** lower to "unauthenticated client"? By code REST as `dr.who` can submit and kill with no body-size limit, but a killed REST application keeps only its decoded environment, not the parsed launch context the verified arms kept, so the label stays "job submitter". Reach `alone`: the attacker's own submit-and-kill (T-done-2G 3/3) needs no queueing, and its own first application can hold the AM share (`AbstractLeafQueue.java:862-891`).
- **Heap conditions (B13, B30; as B8, B9):** condition or only the V7 budget (then `alone`)? B13 ran T1 at 2 GiB only (nothing caps the holder; 7 simultaneous failures might pass the 30 GiB default by arithmetic); B30's boundary is ≤ 16 GiB by the rule, ≤ 12 GiB for its holder alone (stage-2 owner call 1), and R3-def could remove the condition.
- **Cross-case (U6 no-`userInfo` fallback):** applies on the ResourceManager too (U11, U12, B13: a nameless RPC call runs as the RM's own user); it does not change these labels.
- **B30 (outside OOM-exp):** `getBatchedListing` checks only traverse on the parents of a file path, no READ on the file (`FSDirStatAndListingOp.java:57`, `:76-79`), so any user gets every block location of a file it cannot read.
- **B13:** `OC-245` (anonymous REST listing of the same log directories) is not part of this label and stays open.

**Owner calls (2026-12-08: U31; from the case file):**
- **U31 ST-net confirm:** approve the stock-client run over a real network (stage 2's verdict rests on a raw-socket slow reader on loopback; ST kept a tree on 75 of 300 stock-client connections there), or keep the label on the raw-socket client (malicious users in scope).
- **U31 `nofile`:** the T-def shape needs ≈ 3,210 sockets (NameNode open-file limit ≥ ≈ 3,300); the label takes TB (one supporting run: OOM at the default heap with ≤ 34 sockets at `nofile` 1,024, batched amplifier) as showing `alone` either way; on the main shape only it would be `given NameNode nofile ≥ ≈ 3,300 (or heap ≤ 8 GiB) · any user name`.
- **Cross-case (U31):** the no-`userInfo` fallback applies as for U6/B30 and does not change the label; the world-writable-directory call does not matter (READ on anyone's legal 10,000-block file suffices, `FSDirStatAndListingOp.java:157-162`); the heap-condition call does not apply (OOM at the default heap). The same `Server` code serves other IPC servers (RM, JournalNode): code-only note.
