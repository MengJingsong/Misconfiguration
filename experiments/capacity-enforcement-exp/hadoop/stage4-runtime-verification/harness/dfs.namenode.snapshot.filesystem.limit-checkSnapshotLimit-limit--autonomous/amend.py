#!/usr/bin/env python3
"""Writes case-amended.md: the filed case file plus the stage-4 audit amendments (2026-11-25, before run 1).
Usage: python3 -I amend.py <filed case file> <out file>. Each amendment is inserted just before an anchor line."""
import sys

src, out = sys.argv[1], sys.argv[2]
t = open(src).read()
H = "> **Amendment 2026-11-25 (stage-4 audit, before run 1"

AM = []

AM.append(("**B2b. Knobs.**", H + ", B2a).** Environment as run on `pc72` (Jingsong's `environment.md`): "
"the tree is copied with `hadoop/stage4-runtime-verification/jingsong/copy-source.sh <run>/src` (not `rsync ~/hadoop-3.4.2`), "
"and nothing is installed into the shared `~/.m2` (all 3.4.2 modules are already there): the test is compiled and run "
"offline in the module only, `mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestSnapshotLimitUsage -DfailIfNoTests=false -DtrimStackTrace=false`. "
"`<run>` = `/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1`. The test class is the B2e listing, unchanged, "
"kept as `harness/TestSnapshotLimitUsage.java`.\n\n"))

AM.append(("**B2f. Predictions.**", H + ", B2e).** Step 3: the results are the `RESULT` lines of "
"`target/surefire-reports/org.apache.hadoop.hdfs.server.namenode.snapshot.TestSnapshotLimitUsage-output.txt`; surefire counts "
"(not the Maven exit code) say whether a test errored. Step 4: the replay lines are counted in the same output file with "
"`grep -E 'ERROR.*SnapshotManager.*there are already [0-9]+ snapshot\\(s\\) and the file system snapshot limit is 20'` and "
"`grep -E 'ERROR.*SnapshotManager.*there are already [0-9]+ snapshot\\(s\\) and the per directory snapshot limit is 5'` "
"(only T4 restarts a NameNode, so only T4 can write them). The knob values in force are read from the NameNode line "
"`Loaded config ... maxSnapshotFSLimit: <L>, maxSnapshotLimit: <l>` (`SnapshotManager.java:163-171`) in the same file.\n\n"))

AM.append(("**B2g. Readings.**", H + ", B2f).** Added prediction for B2e step 4 (stated in the step, now in the table's terms): "
"T4's restart writes exactly 20 file-system replay lines, N = 20..39, and exactly 20 per-directory replay lines, N = 5..9 "
"(five in each of the four directories). Exact means exact for every number in the table above (counts, indices and "
"`perRound` lists); `fileDiffs` is exact too, because each `setPermission` round adds exactly one diff per file while a "
"new snapshot exists (`AbstractINodeDiffList.java:306-326`).\n\n"))

AM.append(("**B2h. Controls.**", H + ", B2g).** The unit-tier verdict rests on rows 1-5 (T1 and T2). "
"**Confirmed** = row 1 with every T1 and T2 number of B2f exact. T3 and T4 are secondary arms, reported on their own rows; "
"they do not decide the tier. Added rows (every plausible outcome):\n>\n"
"> | Observation | Meaning |\n> |---|---|\n"
"> | T1 ok < 40, or the first failure before attempt 41, or T1 never fails | The limit was not reached as designed (something else refused early, or the knob was not applied): **Not confirmed**. |\n"
"> | T1 and T2 counts as B2f but T1 `fileDiffs` between 2001 and 3999, or T2 `fileDiffs` ≠ 4000 | Diff accounting differs from the trace: **Not confirmed (no matching row)**. |\n"
"> | T3 ok > 32 or maxNumSnapshots > 32 | Secondary arm refuted: the per-directory limit does not cap the per-directory count. |\n"
"> | T3 stops at 32 with a message other than `per directory snapshot limit is 8` | Secondary arm: a different check bound; not confirmed. |\n"
"> | T4-after numSnapshots < 40 | The load path enforced the lowered limit (contradicts A3 (b)); record as a finding. It does not bear on the live-path claim. |\n"
"> | T4 replay line counts other than 20 and 20 | The replay path differs from B2e step 4; record as a finding (secondary). |\n\n"))

AM.append(("**B3b. Knobs.**", H + ", B3a).** As run on `pc72`: no build; one copy of the node's built distribution "
"(`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`, `cp -a` to `<run>/hadoop`), used read-only by every arm. "
"Each run (A, B, C, D; E follows A in A's cluster) is its own one-node cluster under `<run>/cluster/<arm>/` with its own "
"`HADOOP_CONF_DIR` (`conf/`), `HADOOP_LOG_DIR`, `HADOOP_PID_DIR`, `hadoop.tmp.dir`, `nn/`, `dn/`, and its own ports: with "
"`P = 20000 + 100·k` (k = 1, 2, 3, 4 for A, B, C, D) `fs.defaultFS=hdfs://localhost:P`, `dfs.namenode.http-address=localhost:P+70`, "
"`dfs.namenode.https-address=localhost:P+71`, `dfs.datanode.address=localhost:P+66`, `dfs.datanode.http.address=localhost:P+64`, "
"`dfs.datanode.https.address=localhost:P+65`, `dfs.datanode.ipc.address=localhost:P+67`. The four arms run side by side "
"(3 h wall-clock cap; 40 cores, 125 GiB). SSH to localhost does not work on the nodes, so `start-dfs.sh`/`stop-dfs.sh` are replaced "
"by `hdfs --daemon start|stop namenode|datanode` (no SecondaryNameNode is ever started). JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`), "
"NameNode `-Xms2g -Xmx2g`, DataNode `-Xmx512m`, retry cache off, as filed. Unset knobs are left out of `hdfs-site.xml`.\n\n"))

AM.append(("**B3e. Procedure.**", H + ", B3d).** `jcmd <pid> GC.heap_info` does not exist on JDK 8 (the runtime of this "
"build). **Heap-used after GC is therefore `H` = the `Total` bytes line of the same `GC.class_histogram`** (live objects after the "
"histogram's full GC). `jstat -gc <pid>` taken right after is logged as a secondary reading (OU); no row uses it. For each of the "
"five classes both the instance count and the bytes are kept; the `FileDiff` count is the `FileDiff` instance count. `NNPID` is read "
"from `<arm>/pid/hadoop-<user>-namenode.pid`. Samples: a baseline after setup (round −1), then after rounds 9, 19, …, 199 "
"(the B3e step-5 condition), so \"round 99\" and \"the end\" (round 199) are samples. The fsimage size is `stat -c %s` of the newest "
"`nn/current/fsimage_<txid>` (not the `.md5`).\n\n"))

AM.append(("**B3f. Predictions.**", H + ", B3e).** Step 1: `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode`, "
"wait until the RPC port listens, `hdfs --daemon start datanode`, `hdfs dfsadmin -safemode wait` (in place of `start-dfs.sh`/`jps`). "
"Steps 7 and 8: `hdfs --daemon stop datanode; hdfs --daemon stop namenode` in place of `stop-dfs.sh`; for E the A cluster's "
"`hdfs-site.xml` is rewritten with `filesystem.limit=500`, `max.limit=50` and the daemons are started as in step 1 (no format). "
"The step-7 ERROR counts are taken on the NameNode log after the restart, before the create: "
"`grep -c 'ERROR.*file system snapshot limit is 500'` and `grep -c 'ERROR.*per directory snapshot limit is 50'`. The E create is "
"`CREATESNAPSHOT` of `/snaptest/d0` named `sE`. Variant E' is not run (the unit tier's T4 exercises the replay path). "
"Every command and its output is logged (`<arm>/out/arm.log`); the arm script is `harness/cluster-arm.sh`.\n\n"))

AM.append(("**B3g. Readings.**", H + ", B3f).** Tolerances, fixed before any reading (\"≈\", \"flat\", \"linear\" made decidable):\n"
"- **Flat from round 99:** every sample r = 109, …, 199 has `B_snap` within ±2 % of `B_snap(99)`, the same `FileDiff`, `Snapshot` and "
"`Snapshot$Root` instance counts as at round 99 (exact), and `H` within ±5 MiB of `H(99)`.\n"
"- **Counts:** A: `Snapshot` = `Snapshot$Root` = 1000 exactly, `FileDiff` = 1,000,000 ± 1 %; B: 200 / 200 / 200,000 ± 1 %; "
"C: 2000 / 2000 / 2,000,000 ± 1 %; D: 1000 / 1000 / 1,000,000 ± 1 %. Create responses: A 1000 × 200 (rounds 0-99) then 1000 × 403 "
"(rounds 100-199); B 200 × 200 then 1800 × 403 from round 20; C 2000 × 200; D 1000 × 200 then 1000 × 403 from round 100; "
"every 403 body contains the table's message.\n"
"- **Linear (C):** `B_snap(C)` rises at every sample, and `B_snap(C,199) / B_snap(C,99)` ∈ [1.6, 2.4].\n"
"- **Ratios to A at the end:** `B_snap(B)/B_snap(A)` ∈ [0.16, 0.24]; `B_snap(C)/B_snap(A)` ∈ [1.6, 2.4]; `B_snap(D)/B_snap(A)` ∈ [0.8, 1.2].\n"
"- **fsimage:** `size(B) < size(A) < size(C)` and `(size(C) − size(A)) / ((size(A) − size(B)) × 1000/800)` ∈ [0.75, 1.25]; "
"`size(D)/size(A)` ∈ [0.8, 1.2].\n"
"- **Workload continued:** `CreateSnapshotOps` = 10 × (r + 1) at every sample of every run; `LastWrittenTransactionId` rises between "
"consecutive samples after the limit in A, B and D.\n"
"- **E:** `Snapshots` = 1000 and `Snapshot` instances = 1000 after the restart; 0 file-system and 0 per-directory replay ERROR lines; "
"the create returns 403 with `there are already 1000 snapshot(s) and the file system snapshot limit is 500`.\n\n"))

AM.append(("**B3h. Controls.**", H + ", B3g).** Row 1 (**Confirmed — caps**) requires all of: (a) the A counts and responses of "
"B3f (amended tolerances), `Snapshots` = 1000 at every sample from round 99; (b) A flat from round 99 (`B_snap`, instance counts and `H`); "
"(c) C's counts, 2000 × 200 and linear; (d) B's counts and responses and the B/A and C/A ratios (the 1 : 5 : 10 row); (e) the "
"workload-continued readings; (f) the fsimage order and relation. D and E are secondary arms, judged on their own rows; they do not "
"decide the tier. \"At a rate comparable to C\" (rows 3 and 4) means a growth over rounds 99 → 199 of at least half of C's growth "
"of the same measure over the same rounds. Added rows:\n>\n"
"> | Observation | Meaning |\n> |---|---|\n"
"> | (a)-(e) hold, (f) fails | The heap is capped; the fsimage part of B1 is not settled: **Not confirmed** (heap side as row 1). |\n"
"> | A counts and responses as (a), but `B_snap` or `H` moves past its flat tolerance by less than half of C's growth | Neither a clean cap nor a growth like C: **Not confirmed (no matching row)**. |\n"
"> | A capped and flat, C linear, but a B/A or C/A ratio outside its band | Usage does not scale with L as predicted: **Not confirmed**. |\n"
"> | C rises but fails its linearity band, or does not reach 2000 | Control ambiguous: **Not confirmed**. |\n"
"> | A refuses a create before round 100 or with another message | The limit was not reached as designed: **Not confirmed** (or invalid if the knob was not applied). |\n"
"> | D: more than 100 snapshots in a directory, or any 200 after round 99 | Secondary arm refuted. |\n"
"> | E: `Snapshots` < 1000 after the restart | The load path enforced the lowered limit; differs from the source; record as a finding. |\n\n"))

for anchor, text in AM:
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, text + anchor)
open(out, "w").write(t)
print("wrote", out, len(AM), "amendments")
