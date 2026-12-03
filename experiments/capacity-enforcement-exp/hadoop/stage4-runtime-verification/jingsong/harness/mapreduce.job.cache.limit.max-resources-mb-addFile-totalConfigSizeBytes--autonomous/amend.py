import sys
p = sys.argv[1]
t = open(p).read()
R = "/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous-run1"
A = {}
A["**B2d."] = f"""> **Stage-4 amendment A1 (2026-12-03, audit, before any reading) — B2a on the node.** Node `pc75`, run folder
> `R={R}`. Source: `copy-source.sh $R/src` (not `rsync` of the shared tree). **No `-am install`** (never install into the
> shared `~/.m2`; all 3.4.2 artifacts are already there): run `mvn -o -B test -Dtest=TestCacheLimitMbProbe` inside
> `$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core` with `JAVA_HOME` = JDK 8. The
> test reads its data directory from the environment variable `CACHELIM_DATA` (= `$R/unit-data`) and starts
> `MiniDFSCluster` with `new MiniDFSCluster.Builder(conf, new File($CACHELIM_DATA, "dfs"))` (surefire may not pass `-D`
> user properties; `-Dtest.build.data` is not relied on). `tmpfiles`, `mapreduce.client.submit.file.replication=1` and the
> knob are set on `job.getConfiguration()` (`Job.getInstance(conf)` copies `conf`). The test is
> `harness/TestCacheLimitMbProbe.java` (copied into the source copy), driven by `harness/unit-run.sh`.
>
> **Stage-4 amendment A2 (2026-12-03, audit) — B2b/B2c/B2e: a dose-response over four knob values, readings printed.** Group A
> needs ≥ 3 knob values including the default, with usage compared across them. Added arms, each at the boundary and one byte
> past it: **L = 16** — A16 = {{jar, fX}} = 16,777,216 B, O16 = {{jar, fX'}} = 16,777,217 B; **L = 128** — A128 = {{f1..f7, jar, fX}}
> = 134,217,728 B, O128 = {{f1..f7, jar, fX'}} = 134,217,729 B; **L = 0** — O128@0 (the O128 set). `f4..f7` are 16,777,216 B of
> seeded random bytes like `f1..f3`. Arm order (one `@Test`, fixed order, one fresh `submitDir` and a fresh `Job` per arm; no
> assertion stops the run, every arm prints one line): U64, A64, O64, O2-64, O64@0, A16, O16, A128, O128, O128@0. Each arm
> prints `CACHELIM,<arm>,<L>,<sumBytes>,<limitBytes>,<outcome>,<message>,<topFrame>,<stagedLength>,<spaceConsumed>,<filesLen>,<jarLen>`
> where `sumBytes` = Σ `localFs.getFileStatus(p).getLen()` over the arm's files and jar (computed by the test), `topFrame` =
> class#method of the exception's first stack frame (direct evidence the disallow branch fired), `stagedLength`/`spaceConsumed`
> = `getContentSummary(submitDir)`, `filesLen` = length of `submitDir/files` (0 if absent), `jarLen` = length of
> `submitDir/job.jar` (0 if absent). B2e step 4 is replaced by the run folder's bulk cleanup at the end of the run.

"""
A["**B2g."] = """> **Stage-4 amendment A3 (2026-12-03, audit) — B2f for the added arms and observables.**
>
> | Arm | L | Files | sumBytes | Outcome | stagedLength = spaceConsumed | filesLen / jarLen |
> |---|---|---|---|---|---|---|
> | A16 | 16 | jar, fX | 16,777,216 | accepted | 16,777,216 | 15,728,640 / 1,048,576 |
> | O16 | 16 | jar, fX' | 16,777,217 | IOException "…maximum size of submitted resources (Max: 16MB)." | 0 | 0 / 0 |
> | A128 | 128 | f1..f7, jar, fX | 134,217,728 | accepted | 134,217,728 | 133,169,152 / 1,048,576 |
> | O128 | 128 | f1..f7, jar, fX' | 134,217,729 | IOException "(Max: 128MB)." | 0 | 0 / 0 |
> | O128@0 | 0 | as O128 | 134,217,729 | accepted | 134,217,729 | 133,169,153 / 1,048,576 |
>
> For the filed arms: `filesLen` = stagedLength − 1,048,576 and `jarLen` = 1,048,576 when accepted; 0 / 0 when rejected.
> Every rejected arm's `topFrame` is `org.apache.hadoop.mapreduce.JobResourceUploader$LimitChecker#addFile`. `sumBytes` equals
> the Σ column of B2f / this table for every arm (checks the workload, not the claim).

"""
A["**B2h."] = """> **Stage-4 amendment A4 (2026-12-03, audit) — B2g completed, with the verdict for each row.** Rows are read in order;
> the first that applies is the result.
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | the test did not run all ten arms, or any `sumBytes` differs from its table value | Invalid (fix, restart the tier) |
> | U1 | a control arm (O64@0, O128@0) is rejected or its stagedLength ≠ sumBytes | Invalid (another limit active, or the copy path not taken) |
> | U2 | any over arm (O64, O2-64, O16, O128) is accepted, or is rejected with stagedLength > 0 | **Refuted — does not cap** |
> | U3 | a rejected arm's message lacks "maximum size of submitted resources" or the right "(Max: L MB)", or its topFrame is not `LimitChecker#addFile` | Not confirmed — undetermined (another check fired) |
> | U4 | all over arms rejected with 0 staged, but an at/under arm (U64, A64, A16, A128) is rejected or stages ≠ sumBytes | Not confirmed — caps (the boundary or the accounting differs from B1) |
> | U5 | every arm matches B2f and A3 | **Confirmed — caps** (staged bytes ≤ L MiB at three limits, strict `>` boundary, disallow branch observed) |
> | U6 | anything else | Not confirmed — undetermined |

"""
A["**B3b."] = f"""> **Stage-4 amendment A5 (2026-12-03, audit) — B3a on the node.** No build: copy the built distribution
> (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`) and `cp -r` its `etc/hadoop` to
> `$R/conf`; `/mydata/<run>` = `$R`. JDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), `ulimit -n 65536` in the
> starting shell, `HADOOP_PID_DIR=$R/pids`. SSH to `localhost` does not work on the node: B3e step 1's `start-dfs.sh` /
> `start-yarn.sh` and B4's `stop-*.sh` are replaced by `hdfs --daemon start|stop namenode|datanode` and
> `yarn --daemon start|stop resourcemanager|nodemanager`, each followed by a bounded wait (`dfsadmin -safemode wait` with a
> timeout; the NM registered, `yarn node -list` shows 1 RUNNING node) before the next. The MapReduce shuffle service
> (`yarn.nodemanager.aux-services=mapreduce_shuffle`) is cluster bring-up. Also set
> `yarn.nodemanager.aux-services.mapreduce_shuffle.class=org.apache.hadoop.mapred.ShuffleHandler`. Every job runs under
> `timeout 300`. Harness: `harness/cluster-run.sh` (run by `harness/driver.sh`).

"""
A["**B3d."] = """> **Stage-4 amendment A6 (2026-12-03, audit) — B3b/B3c/B3e: a third knob value, an order variant, exact measurements.**
> Group A needs ≥ 3 knob values including the default: added **L = 32** arms A32 = `-files f1,fA` (16,777,216 + 16,777,216 − J
> + J = 33,554,432 B with the jar) and O32 = `-files f1,fO` (33,554,433 B). B3e step 5's order variant is run (O64r =
> `-files fO,f1,f2,f3` at L = 64). Fixed order: U64, A64, O64, O64r, A32, O32, O0 (positive control), Z64. Every job gets
> `-Dmapreduce.job.cache.limit.max-resources-mb=<L> -Dmapreduce.task.files.preserve.failedtasks=true`, a fresh output dir,
> and `/in/small.txt` (one line, "a b c a"). Measurements after each job (and before the first):
> - **client**: exit code; stderr lines with `exceeded the maximum size of submitted resources`; the job ID line.
> - **apps**: `yarn application -list -appStates ALL` count (header lines excluded).
> - **staged counted bytes**: for each staging job dir not present before the job (`hdfs dfs -ls /tmp/hadoop-yarn/staging/$USER/.staging`),
>   `hdfs dfs -du -s <dir>/files` (or `<dir>/archives` for Z) + `hdfs dfs -stat %b <dir>/job.jar`; the whole job dir's `-du -s` is recorded too.
> - **NM counted bytes**: Σ `stat -c %s` of regular files under `$R/nm-local/usercache/*/filecache` and
>   `$R/nm-local/usercache/*/appcache/*/filecache` that did not exist before the job and whose basename is one of the job's
>   `-files` basenames (Z: `zeros.bin`), i.e. this job's localized copies of the counted resources excluding `job.jar`; plus
>   `du -sb $R/nm-local` before/after (recorded, not predicted). The localized `job.jar` directory size is recorded, not predicted.
> - **HDFS**: `hdfs dfs -du -s /` before/after (recorded, not predicted).
> J is measured as `stat -c %s` of the examples jar and must equal the staged `job.jar` length of every accepted job.

"""
A["**B3g."] = """> **Stage-4 amendment A7 (2026-12-03, audit) — B3f made exact for every arm.**
>
> | Arm | L | Resources | Σ counted | Client | New apps | Staged counted bytes | NM counted bytes |
> |---|---|---|---|---|---|---|---|
> | U64 | 64 | -files f1,f2,f3 | 50,331,648 + J | exit 0 | +1 | 50,331,648 + J | 50,331,648 |
> | A64 | 64 | -files f1,f2,f3,fA | 67,108,864 | exit 0 | +1 | 67,108,864 | 67,108,864 − J |
> | O64 | 64 | -files f1,f2,f3,fO | 67,108,865 | exit ≠ 0, stderr "…maximum size of submitted resources (Max: 64MB)." | +0 | no new staging job dir (0) | 0 |
> | O64r | 64 | -files fO,f1,f2,f3 | 67,108,865 | as O64 | +0 | 0 | 0 |
> | A32 | 32 | -files f1,fA | 33,554,432 | exit 0 | +1 | 33,554,432 | 33,554,432 − J |
> | O32 | 32 | -files f1,fO | 33,554,433 | exit ≠ 0, "(Max: 32MB)." | +0 | 0 | 0 |
> | O0 | 0 | -files f1,f2,f3,fO | 67,108,865 | exit 0 | +1 | 67,108,865 | 67,108,865 − J |
> | Z64 | 64 | -archives z.tgz | Zc + J | exit 0 | +1 | Zc + J | `zeros.bin` 209,715,200 (> 67,108,864) |
>
> "Staged counted bytes" and "NM counted bytes" are exact (A6 definitions); the NM-local-dir and HDFS totals are recorded only.

"""
A["**B3h."] = """> **Stage-4 amendment A8 (2026-12-03, audit) — B3g completed, with the verdict for each row.** Rows in order; first that applies.
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | a daemon not up, an accepted arm's job did not succeed (exit ≠ 0 without the limit message), or a staged `job.jar` ≠ J | Invalid (fix, restart the tier) |
> | K1 | the positive control O0 fails, or its staged or NM counted bytes differ from A7 | Invalid (another limit in the client config, or resources not copied) |
> | K2 | an over arm (O64, O64r, O32) exits 0, or leaves a new staging job dir, a new app, or new NM copies of its files | **Refuted — does not cap** |
> | K3 | an over arm's stderr lacks the message with the right "(Max: L MB)" | Not confirmed — undetermined (another check fired) |
> | K4 | over arms rejected cleanly, but an at/under arm (U64, A64, A32) is rejected or its staged/NM counted bytes differ from A7 | Not confirmed — caps |
> | K5 | U64…O0 match A7 and Z64 matches A7 (unpacked `zeros.bin` on the NM > L MiB) | **Confirmed — caps only on some paths (bypass)**: stored per-job resource bytes in staging and NM caches are capped at L MiB; NM disk for an unpacked archive is not (the bypass named in A3.6) |
> | K6 | U64…O0 match A7 but Z64 does not (no unpacked copy, or its size ≤ L MiB, or Z64 fails) | Confirmed — caps (Z informative: the archive overshoot was not shown) |
> | K7 | anything else | Not confirmed — undetermined |

"""
for key, txt in A.items():
    i = t.index("\n" + key)
    t = t[:i+1] + txt + t[i+1:]
open(p, "w").write(t)
