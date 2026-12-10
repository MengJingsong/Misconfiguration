# Nodes and default deployment for Hadoop OOM-exp

*Written 2026-12-03 (Jingsong, owner ruling of 2026-12-03).* The Hadoop counterpart of
[`../cassandra/node-requirements.md`](../cassandra/node-requirements.md). The method is the shared one
([`../oom-agent-playbook.md`](../oom-agent-playbook.md), [`../verification-protocol.md`](../verification-protocol.md));
this page fixes only what is Hadoop-specific.

## Nodes

- **Use the phase-1 Hadoop stage-4 nodes:** the five x86 nodes `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores,
  125 GiB, ≈ 650–700 GiB free on `/mydata`), each with the built distribution `/mydata/jingsong-s4/hadoop-base`
  (Hadoop 3.4.2, JDK 8 + Maven; [`environment.md`](../../capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/environment.md)).
  The m400 (`ms*`) nodes are ARM with ≤ 35 GiB disk and no Hadoop build; do not use them for Hadoop.
- **Layout:** the stage-4 pseudo-distributed cluster on one node (environment.md §4: `hdfs namenode -format`, daemons
  started one by one with `hdfs --daemon` / `yarn --daemon`, never `start-dfs.sh`). A case that needs more DataNodes or
  NodeManagers than one node gives runs extra daemons on a second node in the same experiment (same LAN); record the
  topology. Run data under `/mydata/jingsong-oom/<case>/`, never on `/proj`.
- **Locks and cleanup:** the node lock `/mydata/s4/NODE-LOCK` and the cleanup rules of
  [`../../../HANDOFF.md`](../../../HANDOFF.md) "Latest state and next steps" apply unchanged (≤ 3–5 agents; record detached
  driver PIDs; no Hadoop daemon or YARN container left after a run).

## Default deployment (scope rule "default constraints only", applied to Hadoop)

A case runs the shipped defaults of 3.4.2 (`*-default.xml`, `hadoop-env.sh` as shipped) except the settings needed to
bring the cluster up on one node (addresses, directories, ports). In particular:

| Setting | Shipped default | Consequence for a case |
|---|---|---|
| Daemon heap (`HADOOP_HEAPSIZE_MAX`, `hadoop-env.sh:79`, applied in `hadoop-functions.sh:1494-1498`) | unset → no `-Xmx`; the JVM default (¼ of physical RAM) | **The victim's heap is an experimental budget:** set it explicitly per arm (as Cassandra cases set theirs) and record it; the node's 125 GiB is not the budget. A case that only OOMs at the JVM default heap says so. |
| MapReduce task container (`mapreduce.map.memory.mb` / `reduce` = -1) and heap ratio (`mapreduce.job.heap.memory-mb.ratio` = 0.8) | 1024 MiB container, heap 0.8 × container | Task-side OOMs are judged against this default. |
| `yarn.nodemanager.resource.memory-mb` = -1 | 8192 MiB unless detection is on | Record the resolved value. |
| `hadoop.security.authentication` = `simple` | no authentication: a client states any user name | **The default deployment is `simple` auth** (owner, 2026-12-03). Kerberos is a non-default security setting, as Cassandra's `PasswordAuthenticator` is. |
| `dfs.permissions.enabled` = true; `yarn.acl.enable` = false | HDFS permission checks on, against the claimed user; YARN ACLs off | Under `simple`, permission checks stop only an honest client; a client that claims `hdfs` passes them. |

A case that needs a non-default capacity setting is out of scope (false positive or skipped), as for Cassandra.

**Owner rulings of 2026-12-03 on the deployment:**
- **Bring-up includes the MapReduce shuffle service:** `yarn.nodemanager.aux-services=mapreduce_shuffle` (and its class
  setting) ships empty, but MapReduce cannot run without it, so it counts as a setting needed to bring the cluster up,
  not as a non-default constraint.
- **The NFS gateway (`hdfs nfs3`) is out of scope:** it is an optional daemon outside the default deployment. Its
  candidates are `skipped: optional daemon` (44 rows, `hadoop:OC-52`–`OC-87` and `OC-103`–`OC-110`).

**Owner rulings of 2026-12-06** (wave-1 stage-1 designs; apply to every Hadoop case):
- **A caught OOM counts as a true positive.** An `OutOfMemoryError` caught by the daemon (an IPC handler, a netty worker,
  an xceiver) while the process stays up with its heap pinned is an OOM endpoint; the Result line says the daemon stayed
  up and whether other users lost service. A process exit, where it happens, is reported as the stronger endpoint.
  This settles U2's open call.
- **A single allocation the JVM refuses counts as an OOM endpoint** (U3): both flavours, labelled — `Requested array size
  exceeds VM limit` (any heap) and `Java heap space` for one oversized request.
  **Superseded 2026-12-10 (owner) for the VM-limit flavour:** `Requested array size exceeds VM limit` is no longer
  counted as a heap OOM; cases that end in it keep their verdicts, annotated with how the shipped deployment responds,
  and are flagged where the process is lost or a real heap OOM is reachable (U3, U34; analysis and annotations in
  [`paper/a11-columns/vm-limit-cases.md`](../../../paper/a11-columns/vm-limit-cases.md)). The `Java heap space` half
  (one oversized request) is unchanged. The text above is kept as the 2026-12-06 ruling.
- **Crafted client input is in scope:** a job submitter's own tokens blob (U3) and index files a job's own task writes
  into its own appcache (B10, also OC-184's planted file) are job-submitter capabilities, not corrupt or hostile input.
  **Widened 2026-12-07 (owner): malicious users are in scope** (README scope rule): a malformed or abnormal request
  through any interface the user's role reaches is a valid trigger, e.g. S1's one path named 100 times in a
  `getBatchedListing` call. Edit logs stay out.
  **Harm to others only (owner 2026-12-07):** an OOM of the attacker's own AM, task or container is not a positive (so
  OC-213's hand-written `job.splitmetainfo`, which kills only the submitter's own AM, stays skipped as self-limited).
  **Reachable interfaces (owner 2026-12-07):** an interface reachable without credentials under `simple` auth (e.g. the
  NameNode image-transfer servlet) is in scope if abusing it can OOM a shared daemon (README).
- **A heap boundary below the JVM default still counts** (B8, B9): a result at 2 GiB is a deployment result under V7;
  the Result line names the heap boundary above which no OOM occurs.
- **Design calls accepted as designed:** C7 stays C (inode count as multiplier), B9 stays B; B9 restores one saved name
  directory per run as its clean start; U6's 1,000-entry directory is made by the superuser (existing shared data).
- **The JobHistory server is in scope:** it runs whenever MapReduce is used (`ClusterSetup.md:65`), so it is part of the
  default deployment like the shuffle aux service. Its candidates (OC-224, OC-202, OC-226, OC-225) stay open.
- **Wave 1 is extended** with the 2026-12-06 triage's top two: rank 11 = `OC-238`, rank 12 = `OC-198`; the other new
  holders form wave 2.

## Stage 3-b privilege levels for Hadoop (owner, 2026-12-03)

The question is unchanged: could an ordinary client trigger the OOM and affect other users? Hadoop's levels, lowest
first (they replace Cassandra's pre-auth / login role / data role / DDL role / admin):

| Level | Meaning under the default `simple` auth |
|---|---|
| **unauthenticated client** | reaches a daemon's RPC or HTTP port with no user claim, or before any permission check (connection setup, header parsing, a public web UI/REST endpoint) |
| **any user name** | an RPC or REST call made as an arbitrary claimed non-superuser with no special grants: HDFS operations on paths it may write by default (its home directory, `/tmp`), reads of world-readable paths, job status queries |
| **job submitter** | submits a YARN application or MapReduce job to the default queue (needs nothing beyond "any user name" while `yarn.acl.enable` is false); controls the job's input, configuration within the defaults and code |
| **admin** | the HDFS superuser (`hdfs`), a YARN admin or anyone using admin protocols (`dfsadmin`, `rmadmin`) |

Report the lowest level that triggers, as for Cassandra, and note where only `simple` auth makes it reachable: the same
trigger under Kerberos needs a real principal with that role. "Admin only" includes claiming the superuser name under
`simple` auth; record that it is reachable that way, but class it as admin.

## Stage 3-a JIRA check for Hadoop

JIRA projects `HADOOP`, `HDFS`, `YARN`, `MAPREDUCE` (playbook stage 3-a). Git history for "fixed after 3.4.2":
`~/jira-s3/hadoop-history.git` on the local node (a `--filter=blob:none` bare clone of `apache/hadoop`, made 2026-12-03;
tag `rel/release-3.4.2`). Docs for "documented": `*-default.xml`, `hadoop-env.sh`, `src/site/markdown`, release notes.
