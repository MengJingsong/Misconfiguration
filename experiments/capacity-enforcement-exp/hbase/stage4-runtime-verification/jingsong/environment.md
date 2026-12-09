# Stage 4 — HBase environment (Jingsong's share)

Set up 2026-12-07 on two nodes, `pc75` and `pc99` (`pc72` added 2026-12-08), following the Hadoop one
([`../../../hadoop/stage4-runtime-verification/environment-jingsong.md`](../../../hadoop/stage4-runtime-verification/environment-jingsong.md)):
same nodes, JDK and Maven, with different paths. Safety rules: [`../../../stage4-runtime-verification/README.md`](../../../stage4-runtime-verification/README.md#running-safely-on-shared-infrastructure)
(read "Cassandra" there as "HBase"). Scripts here:

- [`setup-node.sh`](setup-node.sh): §1–3 on one node, under the node lock.
- [`copy-source.sh`](copy-source.sh): the pinned source plus a git baseline, either on the node or from the session node over rsync.
- [`smoke-test.sh`](smoke-test.sh): the §4 check of a node.

All HBase files live under `/mydata/jingsong-s4-hbase/`, next to the Hadoop `/mydata/jingsong-s4/`, which this setup does not touch.

## Before a run / moving to another node

Before a stage-4 run, check `hostname` against the Node table and that
`/mydata/jingsong-s4-hbase/hbase-2.6.7/bin/hbase` exists on the node. If not, set the node up:

```bash
# from the session node (copies the source over rsync, then builds on the node; ~5 min on these nodes)
<repo>/experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pcNN:/mydata/jingsong-s4-hbase/hbase-base
ssh -n pcNN 'setsid -f <repo>/experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/setup-node.sh \
  > /mydata/jingsong-s4-hbase/setup-node.out 2>&1 < /dev/null'
ssh pcNN bash -s < <repo>/experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/smoke-test.sh
```

Without the first line, `setup-node.sh` copies the source itself from the NFS repository. It installs JDK 8 and
Maven if they are absent and creates `/mydata/jingsong-s4-hbase` with `sudo`, because `/mydata` is root-owned on a
fresh node. It then runs the **full** build (`clean install` plus the assembly). Never resume it with `-rf`. Update the
Node table after a setup (dated). `setsid -f` must start the script itself, not a `bash -c` wrapper: a wrapper keeps
the ssh session open until the build ends.

## Nodes (2026-12-07)

Both nodes are in CloudLab experiment `jason92-326665` (`nodeN.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`)
and are reached with `ssh pcNN` from the session node `pc63`. Each runs Ubuntu 22.04.2 LTS, kernel
`5.15.0-203-generic`, with 125 GiB RAM, user `jason92` and `ulimit -n` 1024. These are the same machines as in the
Hadoop Node table, and the Hadoop build `/mydata/jingsong-s4/hadoop-base` (3.4.2) is on both. Build times are the
`build-base-full.time` line on the node (`ssh pcNN cat /mydata/jingsong-s4-hbase/build-base-full.time`).

| Node | Experiment name | Cores | Local disk for runs | Root disk | Built |
|---|---|---|---|---|---|
| `pc75` | `node3` | 40 | `/mydata` (753 GB, ~692 GB free) | `/dev/sda3` 63 GB, ~53 GB free | 2026-12-07, 289 s (Maven 04:46 min), BUILD SUCCESS |
| `pc99` | `node4` | 32 | `/mydata` (753 GB, ~688 GB free) | `/dev/sda3` 63 GB, ~54 GB free | 2026-12-07, 250 s (Maven 04:08 min), BUILD SUCCESS |
| `pc72` (added 2026-12-08) | `node2` | 40 | `/mydata` (753 GB, ~701 GB free) | `/dev/sda3` 63 GB, ~53 GB free | 2026-12-08, 302 s (Maven 05:00 min), BUILD SUCCESS |
| `pc82` (added 2026-12-08) | `node1` | 40 | `/mydata` (753 GB, ~655 GB free) | `/dev/sda3` 63 GB, ~53 GB free | 2026-12-08, 289 s (Maven 04:47 min), BUILD SUCCESS |
| `pc91` (added 2026-12-08) | `node0` | 32 | `/mydata` (753 GB, ~663 GB free) | `/dev/sda3` 63 GB, ~53 GB free | 2026-12-08, 361 s (Maven 05:59 min), BUILD SUCCESS |
| `pc85` (added 2026-12-08) | `node1` of `jason92-330682` | 32 | `/mydata` (753 GB, ~705 GB free) | `/dev/sda3` 63 GB, ~54 GB free | 2026-12-08, 361 s (Maven 05:59 min), BUILD SUCCESS |
| `pc89` (added 2026-12-08) | `node2` of `jason92-330682` | 32 | `/mydata` (753 GB, ~705 GB free) | `/dev/sda3` 63 GB, ~53 GB free | 2026-12-08, 251 s (Maven 04:09 min), BUILD SUCCESS |

`pc85` and `pc89` are in a second CloudLab experiment, `jason92-330682` (same image, kernel and user); the owner approved
the four added nodes and up to 6 stage-4 workers at once on 2026-12-08.

Disk used by this setup on each node:

- `/mydata/jingsong-s4-hbase`: 1.9 GB. The build tree `hbase-base` is 1.5 GB and the unpacked `hbase-2.6.7` is 406 MB.
- `~/.m2/repository/org/apache/hbase`: 455 MB. It holds `2.6.7` plus the `2.5.8-hadoop3` that the Hadoop build already had.
- Hadoop `3.4.3` client artifacts were downloaded into `~/.m2/repository/org/apache/hadoop/`, next to the Hadoop build's `3.4.2`.

- `/proj/misconfiguration-PG0` (NFS) is mounted on both nodes: the repository and these scripts are reachable from
  each. Never build or write run data there.
- SSH to `localhost` on a node does **not** work, so `start-hbase.sh`/`stop-hbase.sh` work only in standalone mode.
  In pseudo-distributed mode, start and stop each daemon with `hbase-daemon.sh` (§4).
- No `hadoop` is on `PATH` and `HADOOP_HOME` is unset in a plain `ssh pcNN` shell. Keep it so in an HBase run shell:
  `bin/hbase` appends `hadoop classpath` to HBase's classpath whenever it finds a `hadoop` binary (`bin/hbase:228-364`),
  which would mix the node's Hadoop 3.4.2 jars into HBase's own 3.4.3 ones.

## 1. Tools

| Tool | Version | Path |
|---|---|---|
| JDK 8 (build and run) | `1.8.0_514` | `/usr/lib/jvm/java-8-openjdk-amd64`. Set `JAVA_HOME` to this |
| JDK 11 (default `java` on the nodes) | `11.0.33` | Not used for HBase runs. `JAVA_HOME` is not set in a non-login `ssh pcNN '<cmd>'` shell, and `bin/hbase` refuses to start without it: export it to the JDK 8 path every time |
| Maven | 3.6.3 | `/usr/bin/mvn`. HBase's enforcer needs ≥ 3.5.0 |

JDK 8 and Maven were already on both nodes (installed 2026-11-24 for Hadoop), so `setup-node.sh` installed nothing. On
a node without them it runs `apt-get install openjdk-8-jdk maven`. Maven Central is reachable from the nodes.

## 2. Copy the source to local disk

Never build in the repository's `systems/hbase/source/`.

```bash
git -C <repo> status --short systems/hbase/source        # must print nothing
<repo>/experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh /mydata/jingsong-s4-hbase/<dir>       # on the node
<repo>/experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pcNN:/mydata/jingsong-s4-hbase/<dir>  # from the session node
```

Each copy gets a one-commit git baseline tagged `rel/2.6.7`, so `git diff` and `git checkout -- <file>` work in it.
Make one copy per case and run (`/mydata/jingsong-s4-hbase/<stem>-run1/`) for anything that adds test files.

- The base copy `/mydata/jingsong-s4-hbase/hbase-base/` holds the build. Do not add files to it.
- `/mydata/jingsong-s4-hbase/hbase-2.6.7/` is the unpacked binary tarball. Do not run from it: copy it per case (§4).

## 3. Build (once per node; 2026-12-07)

```bash
cd /mydata/jingsong-s4-hbase/hbase-base
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
mvn -B clean install -DskipTests -Dmaven.javadoc.skip=true -Dhadoop.profile=3.0 -T 8 assembly:single
#   log: /mydata/jingsong-s4-hbase/build-base-full.log
tar -C /mydata/jingsong-s4-hbase -xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz
```

This is HBase's own command for a binary tarball: `install -DskipTests assembly:single`, as in `dev-support/hbase_docker`
and the release script `dev-support/integration-test/source-artifact.sh`. The root pom sets `skipAssembly=true`, so
only `hbase-assembly` builds tarballs.

**Hadoop profile.** The build uses `-Dhadoop.profile=3.0`, which builds against Hadoop **3.4.3**, the pom's
`hadoop-three.version`. That is the owner decision recorded in [`../../README.md`](../../README.md) and
[`../../portability-log.md`](../../portability-log.md) (2026-12-07: "built against Hadoop 3, as the official `hadoop3`
binaries"; "pairs with Hadoop 3.4"), and stage 1's CodeQL build used the same flag (`codeql-queries/scripts/build-hbase-db.sh`).

- The pom's *default* profile is `hadoop-2.0` (Hadoop 2.10.2, used when `hadoop.profile` is unset). Apache's plain
  `hbase-2.6.7-bin.tar.gz` is built with it.
- `HADOOP_PROFILE=2.0 setup-node.sh` builds that default instead.
- Choosing a different profile is an owner call. It would need a full rebuild on every node, and the
  `org.apache.hbase:*:2.6.7` artifacts in `~/.m2` would be overwritten.
- The version stays `2.6.7`. Apache's `-hadoop3` tarballs add `-Drevision=2.6.7-hadoop3`, which only renames the
  artifacts; it is not used here, so per-case `mvn` runs resolve `2.6.7` from `~/.m2`.

Outputs:

- `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` (380 MB) and `hbase-2.6.7-client-bin.tar.gz` (366 MB).
- Unpacked: `/mydata/jingsong-s4-hbase/hbase-2.6.7/`.
- Check: `bin/hbase version` prints `HBase 2.6.7` first, and `lib/` holds 272 entries, including
  `hadoop-common-3.4.3.jar` and `hadoop-hdfs-client-3.4.3.jar`.
- The `revision=` that `hbase version` prints is the node's local baseline commit, which differs per node. The
  `From source with checksum 921665ba…` is the same on both nodes.

| Node | Result |
|---|---|
| `pc75` (2026-12-07) | BUILD SUCCESS, 289 s (Maven wall clock 04:46 min), 53 reactor modules; `HBase 2.6.7`; 272 `lib/` entries, Hadoop 3.4.3 jars |
| `pc99` (2026-12-07) | BUILD SUCCESS, 250 s (Maven wall clock 04:08 min), 53 reactor modules; `HBase 2.6.7`; 272 `lib/` entries, Hadoop 3.4.3 jars |
| `pc72` (2026-12-08) | BUILD SUCCESS, 302 s (Maven wall clock 05:00 min), 53 reactor modules; `HBase 2.6.7`; 272 `lib/` entries, Hadoop 3.4.3 jars |
| `pc82` (2026-12-08) | BUILD SUCCESS, 289 s (Maven wall clock 04:47 min); 272 `lib/` entries |
| `pc85` (2026-12-08) | BUILD SUCCESS, 361 s (Maven wall clock 05:59 min); 272 `lib/` entries |
| `pc89` (2026-12-08) | BUILD SUCCESS, 251 s (Maven wall clock 04:09 min); 272 `lib/` entries |
| `pc91` (2026-12-08) | BUILD SUCCESS, 361 s (Maven wall clock 05:59 min); 272 `lib/` entries |

All modules are in `~/.m2/repository` as `2.6.7` on each node, so a per-case copy can run
`mvn -pl <module> test -Dtest=<Class>#<method> -Dhadoop.profile=3.0` without a full build. Pass the same profile, or
Maven resolves a Hadoop 2 dependency tree. As for Hadoop, surefire failures are read from the surefire counts, not
from Maven's exit code.

## 4. Running HBase (one node, shipped defaults)

Copy the distribution per case. Change only what is needed to bring HBase up on one node: the directories, and
`hbase.cluster.distributed` for pseudo-distributed mode.

- `hbase-default.xml` (inside `lib/hbase-common-2.6.7.jar`) is never edited.
- `conf/hbase-env.sh` is used **as shipped**: every line in it is a comment.
- The shipped `conf/hbase-site.xml` sets three properties:
  - `hbase.cluster.distributed=false`
  - `hbase.tmp.dir=./tmp`, which is relative to the current directory. Replace it with an absolute run-folder path.
  - `hbase.unsafe.stream.capability.enforce=false`, which lets HBase write its WAL to the local filesystem.

```bash
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
R=/mydata/jingsong-s4-hbase/<stem>-run1
cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/hbase && H=$R/hbase
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml      # hbase.tmp.dir
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids      # PID dir default is /tmp
```

`hbase.rootdir` (`${hbase.tmp.dir}/hbase`) and the ZooKeeper data dir (`${hbase.tmp.dir}/zookeeper`) follow
`hbase.tmp.dir`, so all data stays in the run folder.

The default ports are ZooKeeper 2181, master 16000 (web UI 16010), and regionserver 16020 (web UI 16030). A second
case on the same node needs its own run folder and different ports, so run one case per node at a time.

**Standalone** (`hbase.cluster.distributed=false`, as shipped): a single JVM (`HMaster`) runs the master, one
regionserver and ZooKeeper, with data on the local filesystem.

```bash
$H/bin/start-hbase.sh          # starts only hbase-daemon.sh start master in this mode (no ssh)
$H/bin/stop-hbase.sh
```

**Pseudo-distributed** (separate ZooKeeper, master and regionserver JVMs): set `hbase.cluster.distributed` to `true` in
`$R/conf/hbase-site.xml`. `start-hbase.sh` would ssh to localhost for ZooKeeper and the regionserver, so start and stop
each daemon directly:

```bash
for d in zookeeper master regionserver; do $H/bin/hbase-daemon.sh start $d; done
$H/bin/hbase master stop --shutDownCluster          # what stop-hbase.sh does; stops master and regionserver
$H/bin/hbase-daemon.sh stop zookeeper
```

The pseudo-distributed check (2026-12-07) kept `hbase.rootdir` on the local filesystem.

**Pseudo-distributed on HDFS (not tried):** run an HDFS from the node's Hadoop 3.4.2 build, as in the Hadoop
environment.md §4, and set `hbase.rootdir=hdfs://localhost:<port>/hbase`. HBase's client jars would then be 3.4.3
against a 3.4.2 HDFS, with the same minor line. Which tier stage 4 uses per case (standalone, pseudo-distributed on
local FS, or HDFS) is an owner call; where a case's check is in the HDFS/WAL path, HDFS is the faithful one.

**Heap with the shipped defaults.** `bin/hbase:184-186` adds `-Xmx` only when `HBASE_HEAPSIZE` is set, and the shipped
`hbase-env.sh` leaves it commented (`# export HBASE_HEAPSIZE=1G`). The same holds for `HBASE_OFFHEAPSIZE` and
`-XX:MaxDirectMemorySize`. Every daemon JVM therefore gets the JDK 8 ergonomic default. On both nodes (125 GiB RAM,
checked 2026-12-07 with `jinfo -flag MaxHeapSize` and `jcmd <pid> VM.flags`):

- **`MaxHeapSize` = 32,210,157,568 B (30 GiB)**, about ¼ of RAM.
- `InitialHeapSize` = 2,111,832,064 B (≈ 2 GiB, 1/64 of RAM).
- No `-Xmx`/`-Xms` on the command line.
- GC: `bin/hbase:158-170` sets `HBASE_OPTS=-XX:+UseConcMarkSweepGC` on JDK 8 when `HBASE_OPTS` is unset (`+UseParNewGC`
  follows), and `-XX:+UseG1GC` on JDK 11+.

This was the same for the standalone `HMaster` and for the pseudo-distributed ZooKeeper, master and regionserver. A
case that needs a reproducible heap sets `HBASE_HEAPSIZE` (or `HBASE_REGIONSERVER_OPTS`) explicitly and says so in its
result; the shipped default on these nodes is 30 GiB per JVM.

**Smoke test (2026-12-07, both nodes):** [`smoke-test.sh`](smoke-test.sh), run as
`ssh pcNN bash -s < smoke-test.sh`, writes to `/mydata/jingsong-s4-hbase/smoke/`. It runs a standalone instance and then
a pseudo-distributed one; each does `create 'smoke','cf'`, `put` / `get` / `scan` of one row through `hbase shell -n`,
then stops. Results:

- **pc75:** standalone ready (`Master has completed initialization`) in 19–20 s, pseudo-distributed in 20 s. The shell
  exited 0 and returned `value=v1`.
- **pc99:** standalone ready in 17 s, pseudo-distributed in 18 s. The shell exited 0 and returned `value=v1`.
- **pc72 (2026-12-08, added at the owner's request):** source copied with `copy-source.sh`, then `setup-node.sh`
  (full build) started with `ssh -n pc72 'setsid -f …'`; smoke test standalone ready in 17 s, pseudo-distributed in
  19 s, shell exited 0 with `value=v1`, no java process or HBase port left. The Cassandra dirs under `/mydata/s4`,
  `/mydata/jingsong-s4` and `/mydata/jingsong-oom` on pc72 belong to other work and were not touched.
- On both nodes no java process and no HBase port was left afterwards. The script was run twice per node; the second
  run used the committed version.

**After every run:** no HBase JVM left
(`ps -eo pid,cmd | grep -E '[H]Master|[H]RegionServer|[H]QuorumPeer'`, or `pgrep -u $USER -c java`), and nothing
listening on 2181/16000/16010/16020/16030.

## 5. Node lock and cleanup

- **Node lock:** every node run, including a build or a smoke test, takes the node lock and removes it at the end. The
  lock is `mkdir /mydata/s4/NODE-LOCK`, with an `owner` file inside holding one line: `<tag> <date>`. Hadoop and
  Cassandra runs on these nodes use the same lock.
  - `setup-node.sh` and `smoke-test.sh` take the lock (`jingsong-hbase-s4-setup …` / `jingsong-hbase-s4-smoke …`),
    exit if it is already held, and release it on exit.
  - A run that finds the lock held waits up to 60 min, then reports blocked.
  - On 2026-12-07 neither node held a lock before setup, and both locks were released after the builds (13:25 and
    13:27 MST) and after each smoke test.
- **Leave nothing running:** stop every daemon as in §4. A build that is interrupted leaves no daemon, but it does leave
  a stale lock: check `cat /mydata/s4/NODE-LOCK/owner` and that no `mvn` is running before removing it.
- **Undo:** `rm -rf /mydata/jingsong-s4-hbase/<stem>-run*/` removes a case's working tree, data and logs.
  - `rm -rf /mydata/jingsong-s4-hbase/smoke` removes the smoke-test folders (1.3 MB).
  - The shared build is `/mydata/jingsong-s4-hbase/hbase-base/` and `hbase-2.6.7/`, plus
    `~/.m2/repository/org/apache/hbase/*/2.6.7/`.
