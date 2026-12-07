#!/usr/bin/env python3
"""Insert stage-4 amendments A1-A8 (2026-12-03) into the order-50 case file, each before the heading it follows."""
import sys

path = sys.argv[1]
R = "/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources-run1"
J = "1,663,670"

A = {}
A["**B2b. Knobs.**"] = f"""> **Amendment A1 (stage 4, 2026-12-03; replaces B2a's paths and build).** Node `pc72`, JDK 8 `/usr/lib/jvm/java-8-openjdk-amd64`,
> Maven 3.6.3. `$R` = `{R}`. Source: `copy-source.sh $R/src` (repository `systems/hadoop/source`, the pinned tag), not `rsync`.
> **No `-am install`** (it would overwrite the shared `~/.m2`, which already holds every module as `3.4.2`): from the module directory
> `$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core` run
> `mvn -B test -Dtest=TestMaxResourcesBytes -Dmaven-surefire-plugin.argLine="-Xmx2048m -Do50.root=$R/unit-data"`
> (surefire ignores `-DargLine`). `-Dtest.build.data` is dropped: the pom already sets it to the module's `target/test-dir`, which is
> on `/mydata`. The test file is `harness/TestMaxResourcesBytes.java`, copied into the module by `harness/unit-run.sh`.

"""

A["**B2f. Predictions.**"] = f"""> **Amendment A2 (stage 4, 2026-12-03; fixes B2b–B2e for the run).**
> - "MB" is MiB: S MB = S × 1,048,576 B; the MB-cap key is compared in the same unit (`maxSizeMB × 1024 × 1024`, `JobResourceUploader.java:572`).
> - Files `f1..f3` are written under `$R/unit-data/in/` with a `FileOutputStream` from a 1 MiB buffer filled by `new Random(50)`, S times
>   (real blocks, not sparse). The job jar is one jar with a single 1 KiB entry, written once under `$R/unit-data/`; its size `J_u` is printed.
> - One MiniDFSCluster (1 DataNode, default `mapreduce.client.submit.file.replication` = 10, so one replica on the one DataNode), built in
>   `@BeforeClass`, shut down in `@AfterClass`. Each arm uses a fresh `Job.getInstance(conf)` whose conf is the MiniDFS conf plus the arm's
>   keys, `tmpfiles` = the three `file://` URIs, `setJar(<local jar path>)`, `setJobID(new JobID("o50", n))`, staging dir `/staging/o50-<n>`.
> - Arm order (n = 1..10): (K=0,S=1), (0,16), (0,128), (4,1), (4,16), (4,128), (8,128), (3,1), (K=0,cap=100,S=16), (K=0,cap=100,S=128).
> - Per arm, after the call: `stagingBytes` = `getContentSummary(/staging/o50-<n>).getLength()` (0 if absent); `dnBlockBytes` = the sum
>   of the lengths of the DataNode's `blk_<id>` files (not `.meta`) under the MiniDFS data directory (the real disk). Then the staging dir and
>   input files are deleted, and the test waits (≤ 60 s) until `dnBlockBytes` is 0 before the next arm.
> - One line per arm: `O50,n,K,S,cap,outcome,stagingBytes,dnBlockBytes,J_u,message` (outcome `accepted` / `rejected`; `message` = the
>   exception message, or `-`). An exception that is not an `IOException` from the limit checker is also printed, with its class.
> - The test asserts nothing; its pass/fail is not a reading.

"""

A["**B2g. Readings.**"] = f"""> **Amendment A3 (stage 4, 2026-12-03; makes B2f decidable).** Let F = 3 × S × 1,048,576 B.
> - Accepted arms (all K=0, K=4, K=8 arms and (cap=100, S=16)): `stagingBytes` = F + J_u exactly (the call copies only f1..f3 and the jar;
>   no log4j file is configured); `dnBlockBytes` = `stagingBytes` exactly (one replica). For S = 1 / 16 / 128: F = 3,145,728 /
>   50,331,648 / 402,653,184 B.
> - K=4 and K=0 at the same S: equal `stagingBytes`. K=8 at S=128: equal to K=0 at S=128.
> - (K=3, S=1): rejected, message `This job has exceeded the maximum number of submitted resources (Max: 3).`; `stagingBytes` = 0,
>   `dnBlockBytes` = 0.
> - (cap=100, S=128): rejected, message `This job has exceeded the maximum size of submitted resources (Max: 100MB).`; both bytes 0.
> - Growth at K=4: `stagingBytes(S=128) − stagingBytes(S=1)` = 399,507,456 B exactly (= 3 × 127 MiB).

"""

A["**B2h. Controls.**"] = f"""> **Amendment A4 (stage 4, 2026-12-03; completes B2g; rows are checked in this order, the first that fits is the verdict).**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | Fewer than ten `O50,` lines, MiniDFS did not start, or an arm fails with an exception other than the two limit messages | Invalid — rerun |
> | U1 | (K=3, S=1) accepted | Not confirmed (key not live or limit not reached) — undetermined |
> | U2 | K=4 or K=8 rejected at any S, or K=4 `stagingBytes`/`dnBlockBytes` at S=128 below F(128) = 402,653,184 B (bytes bounded) | **Refuted** — caps |
> | U3 | (cap=100, S=128) accepted, or (cap=100, S=16) rejected | Not confirmed (positive control did not move) — undetermined |
> | U4 | An accepted arm with `stagingBytes` or `dnBlockBytes` below F (files not copied) | Not confirmed (setup error) — undetermined |
> | U5 | Every A3 cell holds | **Confirmed** — does not cap |
> | U6 | Anything else (for example K=4 and K=0 differ at the same S) | Not confirmed — undetermined |

"""


A["**B3b. Knobs.**"] = f"""> **Amendment A5 (stage 4, 2026-12-03; replaces B3a's build and start).** No build: `cp -a` of the node's distribution
> `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` to `$R/hadoop` (`$HH`); configuration in `$R/conf` (`cp -r` of
> `$HH/etc/hadoop`, then the B3a files), `HADOOP_CONF_DIR`, `HADOOP_LOG_DIR=$R/logs/daemons`, `HADOOP_PID_DIR=$R/pids`. Also
> `yarn.nodemanager.vmem-check-enabled=false`. SSH to `localhost` does not work on the node: B3e's `start-dfs.sh`/`start-yarn.sh` and
> `stop-*.sh` become `hdfs --daemon start|stop namenode|datanode` and `yarn --daemon start|stop resourcemanager|nodemanager`, in a shell with
> `ulimit -n 65536`. `-format` is `hdfs namenode -format -nonInteractive`. Harness: `harness/cluster-run.sh`.

"""

A["**B3f. Predictions.**"] = f"""> **Amendment A6 (stage 4, 2026-12-03; fixes B3b–B3e for the run).**
> - "MB" is MiB; inputs `head -c ${{S}}M /dev/urandom` under `$R/in/`, made before each S block and deleted after it.
> - Job (timeout 600 s): `$HH/bin/yarn jar $HH/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep
>   -Dmapreduce.job.cache.limit.max-resources=K [-Dmapreduce.job.cache.limit.max-resources-mb=200] -files $R/in/f1,$R/in/f2,$R/in/f3
>   -m 1 -r 0 -mt 90000`. The job jar is this tests jar, J = {J} B.
> - Arm order: S=1: K=0, K=4, K=3; S=64: K=0, K=4, (K=0, cap=200); S=512: K=0, K=4, **K=8** (added so three accepting K values are compared
>   at the largest S), (K=0, cap=200).
> - Sampler (one line per iteration, ~1 s sleep, stops on a stop file or after 900 s): `hdfs dfs -du -s /tmp/hadoop-yarn/staging/$USER/.staging`
>   (first column, logical bytes), `du -sb $R/dn` (DataNode disk), `du -sb` of `$R/nm-local/usercache/$USER/filecache` and of
>   `…/appcache` (localized = their sum). One pre-submit sample is the baseline; each reading is the maximum over the job minus the baseline.
> - Between arms (no application RUNNING): remove `…/usercache/$USER/filecache/*` and `…/appcache/*`, then wait (≤ 60 s) until
>   `du -sb $R/dn` is below 64 MiB, so the previous job's staging blocks are gone before the next baseline.
> - Per arm also: client exit code; `Submitted application` line and application id; `completed successfully`; the limit messages
>   (`grep`); a listing of `filecache` and `appcache/<app>/filecache` file sizes right after the job.

"""

A["**B3g. Readings.**"] = f"""> **Amendment A7 (stage 4, 2026-12-03; makes B3f decidable).** F = 3 × S × 1,048,576 B; J = {J} B.
> - Accepted arms (K=0/4 at every S, K=8 at S=512, cap=200 at S=64): exit 0, one `Submitted application`, `completed successfully`;
>   staging max ∈ [F + J, F + J + 2 MiB] (job.xml, splits, tokens and the AM's history files are the rest); DataNode delta ∈
>   [F + J, 1.01 × (F + J) + 2 MiB] (block `.meta` files add 0.8 %); localized delta ∈ [F + J, F + J + 8 MiB] (the AM's job.xml/splits,
>   container dirs).
> - K=4 (and K=8) against K=0 at the same S: each of the three readings within 2 MiB (staging, DataNode) or 8 MiB (localized).
> - (K=3, S=1): exit ≠ 0, `This job has exceeded the maximum number of submitted resources (Max: 3).`, no `Submitted application`;
>   all three deltas ≤ 1 MiB.
> - (cap=200, S=512): exit ≠ 0, `This job has exceeded the maximum size of submitted resources (Max: 200MB).`, no `Submitted
>   application`; all three deltas ≤ 1 MiB.
> - Growth at K=4 from S=1 to S=512: ≥ 3 × 511 MiB − 4 MiB in staging and in localized bytes.

"""

A["**B3h. Controls.**"] = f"""> **Amendment A8 (stage 4, 2026-12-03; completes B3g; first fitting row is the verdict).**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | Daemons or the NodeManager not up, a job fails for a reason other than the two limit messages, or an accepted job has fewer than 10 samples | Invalid — rerun |
> | K1 | (K=3, S=1) is submitted (`Submitted application`) | Not confirmed (key not applied) — undetermined |
> | K2 | K=4 or K=8 rejected at any S, or K=4 staging or localized delta at S=512 below F(512) = 1,610,612,736 B (bytes bounded) | **Refuted** — caps |
> | K3 | (cap=200, S=512) submitted, or (cap=200, S=64) rejected | Not confirmed (positive control did not move) — undetermined |
> | K4 | An accepted job with a staging or localized delta below F (served from a cache, or the wrong directory sampled) | Not confirmed (setup error) — undetermined |
> | K5 | Every A7 bullet holds | **Confirmed** — does not cap |
> | K6 | Anything else (for example K=4 and K=0 differ beyond the tolerance) | Not confirmed — undetermined |

"""


txt = open(path).read()
for head, block in A.items():
    assert txt.count(head) == 1, head
    txt = txt.replace(head, block + head)
open(path, "w").write(txt)
print("amended", path)
