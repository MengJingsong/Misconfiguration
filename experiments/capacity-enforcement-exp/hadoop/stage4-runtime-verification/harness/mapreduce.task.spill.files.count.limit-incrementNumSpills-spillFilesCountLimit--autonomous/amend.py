import sys
p = sys.argv[1]
s = open(p).read()
R = "/mydata/jingsong-s4/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit-run1"
A = {}
A["**B2b. Knobs.**"] = f"""> **Amendment A1 (stage 4, 2026-12-03; replaces B2a's paths and build).** Node `pc91`, JDK 8 `/usr/lib/jvm/java-8-openjdk-amd64`,
> Maven 3.6.3. `$WORK` = `{R}` (local disk). Source: `copy-source.sh $WORK/src` from the repository's `systems/hadoop/source`
> (never the shared tree). **No `-am install`**: it would overwrite the shared `~/.m2` 3.4.2 artifacts, which already hold every
> dependency of the module; the test runs in the module directory with `mvn -B test -Dtest=TestSpillCountDisk,TestMapTask`.
> Surefire ignores `-DargLine`; the JVM options go in `-Dmaven-surefire-plugin.argLine="-Xmx1024m -Dspillcap.root=$WORK/unit-data"`,
> and the test uses `spillcap.root` (falling back to `test.build.data`) as its data directory and prints it.

"""
A["**B2f. Predictions.**"] = """> **Amendment A2 (stage 4, 2026-12-03; fixes B2b–B2e for the run).**
> - **Arms, in this order, one JVM:** L = `-1`, `0`, `2`, `5`, `10`, `60`. The B2h control `L = 60` is an arm. The `-1` arm is also
>   the B2d sampler variant: after the collect loop it records the pre-`flush()` listing, then calls `flush()` with a sampler thread
>   listing `output/` every 50 ms (the sampler also runs for `60`).
> - **Mock reporter:** `getCounter` returns one distinct `Counters.Counter` per `TaskCounter` (a map-backed answer), as in a real task,
>   so `MAP_OUTPUT_BYTES / MAP_OUTPUT_RECORDS` (used for the equator, `MapTask.java` `collect`) is the real average record size.
> - **Records:** keys are 10 random lower-case letters from `new Random(42)`; the value is one fixed 990-letter string drawn from the
>   same generator. Serialized: key 11 B, value 993 B (a 990 length needs a 3-byte vint), so 1,004 B + 16 B metadata = 1,020 B of
>   buffer and 1,008 B of IFile data per record (1 + 3 B of vint lengths). A spill starts when the used bytes reach `softLimit`
>   838,860 B, i.e. after 823 records: S ≈ 823 × 1,008 + 6 = 829,590 B per full spill; 40,000 records → 48 full spills plus one
>   remainder spill at `flush()` (N = 49).
> - **Idle wait:** before each listing the test waits (≤ 30 s, by reflection on `spillInProgress`) until no spill is in progress.
> - **Per arm it prints** `SPILLCAP,<L>,limitRead,threw,where,atRecord,numSpills,preSpillFiles,preSpillBytes,postSpillFiles,
>   postSpillBytes,fileOutBytes,sampledMaxSpillFiles,sampledMaxSpillBytes,sampledPeakTotal,Smin,Smax,Smean,elapsedMs,"cause"`
>   (`pre` = after collection, `post` = at the end of the arm; spill files are `output/spill<N>.out`, not `.index`; S statistics over
>   the `pre` spill files), plus `SPILLCAP-SIZES,<L>,<sizes…>`. `limitRead` is `spillFilesCountLimit` read by reflection after
>   `init` (direct evidence the knob reached the buffer). After each arm the spill thread is interrupted by reflection.
> - **S (for the relation)** = `Smean` of the `-1` arm's pre-`flush()` spill files (48 full spills).

"""
A["**B2g. Readings.**"] = """> **Amendment A3 (stage 4, 2026-12-03; makes B2f decidable).**
> - `-1`: threw N; `numSpills` = N in 40–56 (computed 49); `postSpillFiles` = 0; `fileOutBytes` within ±10% of 40,320,000 B
>   (40,000 × 1,008); `preSpillBytes` = (N − 1) full spills; `sampledMaxSpillFiles` = N.
> - `60`: identical to `-1` in `threw`, `numSpills`, `postSpillFiles` = 0 and `fileOutBytes` (same seed, so exact equality).
> - `0`, `2`, `5`, `10`: threw Y at `collect`, cause exactly `Too many spill files got created, control it with
>   mapreduce.task.spill.files.count.limit, current value: L, current spill count: L+1`; `numSpills` = `postSpillFiles` = L+1;
>   `postSpillBytes` within ±10% of (L+1) × S; `fileOutBytes` = 0; `postSpillBytes` strictly increasing over L = 2, 5, 10.
> - Every **full** spill (every spill file of the finite arms and the `pre` files of `-1`/`60`) within ±10% of 829,590 B
>   (746,631–912,549 B). The remainder spill written by `flush()` is not a full spill (B2f's "every per-spill size" read as full
>   spills; the remainder size is 40,000 − 48 × 823 = 496 records by arithmetic, not a reading).
> - `sampledPeakTotal` (`-1`) is informative only (no row uses it): expected 1.6–2.1 × `fileOutBytes`.

"""
A["**B2h. Controls.**"] = """> **Amendment A4 (stage 4, 2026-12-03; completes B2g; rows are checked in this order, the first that fits is the verdict).**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | Fewer than six `SPILLCAP,` lines, `limitRead` ≠ L, or an arm fails with anything other than the `Too many spill files` cause | Invalid — rerun |
> | U1 | `-1` throws, or its `numSpills` ≤ 10 | Not confirmed (boundary not exercised) — undetermined |
> | U2 | A finite L run ends with `file.out` present / no throw | **Refuted** (check not reached) — does not cap |
> | U3 | A finite L leaves more than L+1 spill files, or `postSpillBytes` > 1.1 × (L+1) × S | **Refuted** (usage exceeds the limit) — does not cap |
> | U4 | Finite-L `postSpillBytes` not strictly increasing over 2, 5, 10 (counter capped, bytes flat) | **Refuted** (disk part) — does not cap |
> | U5 | Every A3 bullet for `-1`, `0`, `2`, `5`, `10`, `60` holds | **Confirmed — caps** |
> | U6 | `60` differs from `-1`, or any other A3 bullet fails while U0–U4 do not fit | Not confirmed — undetermined |
>
> The bypasses of A3 step 9 are code-read and not exercised here; a U5 result is filed `caps`, with the bypasses named as untested.

"""
A["**B3b. Knobs.**"] = f"""> **Amendment A5 (stage 4, 2026-12-03; replaces B3a's paths, build and start).** `$RUN` = `{R}`. No build: the
> distribution built on the node (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`) is copied with `cp -a` to
> `$RUN/hadoop`; `HADOOP_CONF_DIR=$RUN/conf` (a `cp -r` of `etc/hadoop`, then the B3a files), `HADOOP_PID_DIR=$RUN/pids`,
> `HADOOP_LOG_DIR=$RUN/logs/daemons`, `JAVA_HOME` = JDK 8. SSH to `localhost` does not work on the node, so instead of
> `start-dfs.sh`/`start-yarn.sh`: `hdfs namenode -format -nonInteractive`, then `hdfs --daemon start namenode`, `… datanode`,
> `yarn --daemon start resourcemanager`, `… nodemanager` (stop the same way); `ulimit -n` raised to 65536 (or the hard limit) in
> the starting shell. No JobHistory server. Added fixed per-job setting `-Dmapreduce.map.speculative=false` (with one map attempt
> allowed, a speculative attempt would write a second set of files; B3h already requires one attempt).

"""
A["**B3f. Predictions.**"] = """> **Amendment A6 (stage 4, 2026-12-03; fixes B3d/B3e for the run).**
> - **Sampler:** one loop per job, started before submission and stopped when the client exits (and after at most 1,200 s), every
>   0.2 s: `t`, spill-file count, spill bytes, `file.out` count, `file.out` bytes, over `$RUN/nm-local/usercache` (as B3d). The
>   previous job's app-cache dir is removed before the next job (B3e step 3.6, "remove manually"), so only one application is sampled.
> - **Job outcome** from the client log (`hadoop jar … terasort` prints the final state, the failed-task diagnostics and the counters;
>   no history server, so `mapred job -status` is not used). Each job runs under `timeout 1200`.
> - **Post-run listing** of the job's app-cache dir (`find … -name '*_spill_*.out' -printf '%f %s'`, and `file.out`), then the map
>   attempt's `syslog`, copied from `$RUN/nm-logs/<appId>/<container>/` right after the job; counted: `Finished spill` lines,
>   `Too many spill files` lines, the number of map attempts (distinct `attempt_*_m_*` container dirs).
> - **Peak spill bytes** = for a failing L: the post-run listing total (all files closed); for `-1`/`64`: the sampler's max of spill
>   bytes. **N** = the sampler's max spill count, checked against the syslog `Finished spill` count. **S** = the `-1` run's peak spill
>   bytes / N (B3f "mean spill size").
> - **Arithmetic** (A2's method): a terasort record costs 118 B of buffer and writes 104 B of IFile data; `softLimit` 8,388,608 B →
>   71,090 records per spill, a full spill ≈ 7,393,366 B; 2,000,000 records → 28 full spills + one remainder (N = 29); total spill
>   data ≈ 208,000,000 B; S (mean incl. the remainder) ≈ 7.17 MB.

"""
A["**B3g. Readings.**"] = """> **Amendment A7 (stage 4, 2026-12-03; makes B3f decidable).**
> - `-1`: SUCCEEDED; N in 24–32 (computed 29) and equal to the `Finished spill` count; peak spill bytes and `file.out` each within
>   ±10% of 208,000,000 B; no spill file left after the job.
> - `64`: SUCCEEDED with the same N as `-1` (exact) and `file.out` within ±1% of `-1`'s.
> - `4`, `8`, `16`: FAILED; the map syslog has `Too many spill files got created … current value: L, current spill count: L+1` and
>   exactly L+1 `Finished spill` lines; the post-run listing has exactly L+1 `_spill_*.out` files and no `file.out`; the sampled max
>   spill count is L+1; the listing total within ±10% of (L+1) × S; totals strictly increasing over 4, 8, 16.
> - Peak total (spill + `file.out`) of `-1` is informative only (no row uses it): expected 1.6–2.1 × `file.out`.

"""
A["**B3h. Controls.**"] = """> **Amendment A8 (stage 4, 2026-12-03; completes B3g; first fitting row is the verdict).**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | Input not 200,000,000 B in one block, more than one map attempt in a job, or a job failed without the `Too many spill files` message | Invalid — fix and rerun |
> | K1 | `-1` fails, its N ≤ 16, or its peak spill bytes < 180,000,000 B | Not confirmed (boundary not exercised) — undetermined |
> | K2 | A finite L < N job (4, 8, 16) SUCCEEDED | **Refuted** (check not reached) — does not cap |
> | K3 | More than L+1 spill files for a finite L, or its total > 1.1 × (L+1) × S | **Refuted** (usage exceeds the limit) — does not cap |
> | K4 | Totals not strictly increasing over 4, 8, 16 | **Refuted** (disk part) — does not cap |
> | K5 | Every A7 bullet holds | **Confirmed — caps** |
> | K6 | `64` fails or differs from `-1`, or any other A7 bullet fails while K0–K4 do not fit | Not confirmed — undetermined |
>
> As in A4, the bypasses (A3 step 9) are not exercised; K5 is filed `caps` with the bypasses named as untested.

"""
for anchor, text in A.items():
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)
open(p, "w").write(s)
print("ok")
