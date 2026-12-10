# Nodes and default deployment for HBase OOM-exp

*Written 2026-12-09 (coordinator session for Jingsong), from the HBase stage-4 environment and the owner rulings of
2026-12-07/08.* The HBase counterpart of [`../hadoop/node-requirements.md`](../hadoop/node-requirements.md). The method is
the shared one ([`../oom-agent-playbook.md`](../oom-agent-playbook.md), [`../verification-protocol.md`](../verification-protocol.md));
this page fixes only what is HBase-specific.

## Nodes

- **Use the HBase stage-4 nodes:** `pc75`, `pc99`, `pc72`, `pc82`, `pc91`, `pc85`, `pc89` (32–40 cores, 125 GiB RAM,
  ≈ 650–700 GB free on `/mydata`), each with the built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7
  against Hadoop 3, JDK 8; [`environment.md`](../../capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/environment.md)
  — Node table, §1 tools, §4 running). Reached with `ssh pcNN` from the session node.
- **Not** `pc26` (the Kerberos re-runs of TODO A7) and not the m400 (`ms*`) ARM nodes.
- **Node priority (owner, 2026-12-09):** HBase phase-1 stage 4 starts no new cases; its last running cases finish, and each
  node then goes to phase 2. Check the node lock before taking a node.
- **Layout:** one pseudo-distributed HBase per case on one node (environment.md §4: separate ZooKeeper, HMaster and
  RegionServer JVMs started with `hbase-daemon.sh`; `start-hbase.sh` does not work because ssh to localhost fails),
  `hbase.rootdir` on the local filesystem as in the stage-4 check. A case whose mechanism is in the HDFS or WAL path runs
  HDFS from the node's Hadoop 3.4.2 build instead and records it. A case that needs more RegionServers runs them on a
  second node (same LAN) and records the topology.
- **Run data** under `/mydata/jingsong-oom-hbase/<case>/`, never on `/proj`. Copy the distribution per case
  (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 …`); never edit the base copy.
- **Shell:** `export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` in every ssh shell (the default `java` is 11, and
  `bin/hbase` refuses to start without `JAVA_HOME`); keep `hadoop` off `PATH` and `HADOOP_HOME` unset (environment.md
  "Nodes"); set `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` to the run folder.
- **Locks and cleanup:** the node lock `/mydata/s4/NODE-LOCK` and the cleanup rules of [`../../../HANDOFF.md`](../../../HANDOFF.md)
  apply unchanged: one case per node at a time; record detached driver PIDs; after a run no HBase or ZooKeeper JVM and no
  listener on 2181, 16000–16030 is left; trim run folders (keep heap histograms, drop hprofs unless the case needs one).

## Default deployment (scope rule "default constraints only", applied to HBase)

A case runs the shipped defaults of 2.6.7 (`hbase-default.xml` inside `hbase-common-2.6.7.jar`, never edited;
`conf/hbase-env.sh` as shipped, every line a comment) except what is needed to bring HBase up on one node: directories
(`hbase.tmp.dir`), ports, and `hbase.cluster.distributed=true` for pseudo-distributed mode. The shipped `hbase-site.xml`'s
`hbase.unsafe.stream.capability.enforce=false` stays (it lets the WAL run on the local filesystem).

| Setting | Shipped default | Consequence for a case |
|---|---|---|
| Daemon heap (`HBASE_HEAPSIZE`, `bin/hbase:184-186`) | unset → no `-Xmx`; the JDK 8 default (¼ of RAM ≈ 31 GiB on these nodes) | **The victim's heap is an experimental budget:** set it explicitly per arm and record it (V7). Every true positive reports the outcome at the shipped default heap as well as at the small budget (W1, TODO A11); a case that OOMs only below the default names its heap boundary. |
| Direct memory (`HBASE_OFFHEAPSIZE`, `bin/hbase:188-190`) | unset → `-XX:MaxDirectMemorySize` defaults to the heap size | A direct-memory budget moves with the heap budget unless the arm sets both; record both. |
| `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`) | always on | A VM-raised heap OOM kills the daemon: the endpoint is the process exit. |
| `hbase.security.authentication` = `simple`; `hbase.security.authorization` unset (false); no AccessController coprocessor | the server takes any user name; no permission checks | **The default deployment is open** (triage "Source checks"): any host reaching 16000/16020 can call every RPC, including admin RPCs. |
| RPC server | Netty, pooled allocator, watermarks 0 (disabled) | As found by stage 4 (orders 48, 50, 56) and the triage. |
| Open files (`ulimit -n`) | 1,048,576 for the daemon user on these nodes (found by C10, amendment A1) | Record as found; not an experimental budget (owner, 2026-12-09). |
| REST and Thrift gateways | not started | **Out of scope** (owner, 2026-12-07): optional daemons. |

A case that needs a non-default capacity setting is out of scope (false positive or skipped). Schema choices a table
creator makes (MOB, BASIC in-memory compaction, BLOCKSIZE) are not capacity settings (owner ruling 4, triage §4); a
per-table `CONFIGURATION` override of a capacity key is.

## What counts as an endpoint

**Owner rulings of 2026-12-08 for HBase** (triage-2026-12-08.md §4, rulings 1–8; they apply to every HBase case):
1. A Netty direct-memory OOM with the JVM still up counts **only if other users' service is affected**: run a control
   client as another user during the hold; label the endpoint "direct OOM, daemon up but unavailable to other users",
   never merged with heap kills.
2. `addReplicationPeer` input is attacker input (open admin RPC at defaults).
3. A wide row that OOMs another user's client counts; the attacker is a malicious user.
4. MOB and BASIC in-memory compaction are attacker-controllable schema choices.
5. Bulk-loaded HFiles are malicious client input.
6. A WAL split after a RegionServer crash does **not** count.
7. Off-heap variants of a holder are one holder.
8. Stage 3-b records two levels (below).

**Owner rulings of 2026-12-09 for HBase** (wave-1 owner calls, all ruled as recommended; record in
[`wave1-plan.md`](wave1-plan.md#owner-rulings-of-2026-12-09)):
9. Ruling 8's secured list gains a lowest role, **any authenticated principal, no grant** (B3, U5, B2, B9, B4, B11);
   "RegionServer principal" holds only with a narrowed masterregion service ACL (shipped `*`, B2).
10. A heap boundary below the shipped default counts (B2, B9, B4); the Result line names the default-heap outcome.
11. Stage 2 counts as `(confirmed)` at the open-default level for B3, B4 and B11 (no check reads the user name
    under `simple`); bracketed secured roles stay unconfirmed until a confirm run.
12. "Documented": release notes count (release notes only); a generic reference-guide warning that names the case's
    setting counts as "reference guide, generic" (C7); a guide line that names the cap as the bound on the very
    thing the case breaks is **not** documentation (B4, B11).

**Carried over** from the Hadoop rulings of 2026-12-06 and the scope rules in [`../README.md`](../README.md) (confirmed for
HBase by the owner, 2026-12-09):
- A caught `OutOfMemoryError` (the daemon stays up with its heap pinned) counts; a process exit is the stronger
  endpoint and is reported when it happens. With `OnOutOfMemoryError=kill -9` most heap OOMs end in an exit.
- A single allocation the JVM refuses counts, both flavours labelled (`Requested array size exceeds VM limit`,
  `Java heap space` for one oversized request).
  **Superseded 2026-12-10 (owner) for the VM-limit flavour:** `Requested array size exceeds VM limit` is no longer
  counted as a heap OOM; a case that ends in it keeps its verdict, annotated with how the shipped deployment responds,
  and is flagged where the process is lost or a real heap OOM is reachable (no HBase true positive relies on it; see
  [`paper/a11-columns/vm-limit-cases.md`](../../../paper/a11-columns/vm-limit-cases.md)). The `Java heap space` half
  is unchanged; the line above is kept as the carried-over ruling.
- A heap boundary below the JVM default still counts (V7); the Result line names the boundary.
- Malicious users are in scope; harm to others only (the endpoint is the RS, the HMaster or other users' work, never
  only the attacker's own client); every case states its client type (malicious or careless).

## Stage 3-b privilege levels for HBase (owner ruling 8, 2026-12-08)

The question is unchanged: could an ordinary client trigger the OOM and affect other users? HBase records **two levels**:

| | Levels, lowest first |
|---|---|
| **Open default** (shipped `simple` auth, no authorization) | **unauthenticated network client** (reaches 16020 or 16000 from any host, any user name; this is every open holder's level at defaults) |
| **Secured cluster** (Kerberos plus AccessController), in brackets | **any authenticated principal, no grant** (reaches a code path before every permission check; added by ruling 9, 2026-12-09) · **table reader** · **table writer** · **table creator** (creates or alters its own tables and families) · **admin** (admin RPCs, e.g. `addReplicationPeer`) · **RegionServer principal** (forged `RegionServerStatusService` calls; out once secured only if the masterregion service ACL is narrowed: it ships `*`, so OC-232/B2 is reachable by any authenticated principal, ruling 9) |

Report the open-default level and, in brackets, the lowest secured role that still triggers, e.g.
`unauthenticated network client [table writer]`.

## Stage 3-a JIRA check for HBase

JIRA project `HBASE`. Git history for "fixed after 2.6.7": `~/jira-s3/hbase-history.git` on the session node (a
`--filter=blob:none` bare clone of `apache/hbase`, made 2026-12-09; tag `rel/2.6.7` = `8b357a8a`). Docs for
"documented": `hbase-default.xml`, the reference guide, release notes (ruling 12). The 2.6.7 source has no
reference guide (`src/main/asciidoc/` is absent; `src/site/asciidoc/` holds only site pages): read the guide on
`master`, `hbase-website/app/pages/_docs/docs/_mdx/(multi-page)/` (e.g. `configuration/important.mdx`), and say so. Read-only, as for the
other systems.
