# MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous — stage-4 results  <!-- file: results/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md -->

> **Case:** [`MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md) (Jingsong's queue, order 35; `FSEditLogOp.java:695`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-11-25
>
> **Outcome class:** **true positive** — estimate `positive`, effect `caps` on both tiers
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository (stage-4 worker for Jingsong, node `pc72`). Paths below are relative to
`~/writeup-hadoop/out/o35/`: `run1/` holds the small logs copied off the node, `harness/` the instruments,
`case-amended.md` the case file with the dated amendments (and, at the end, section D filled).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` holds the file as filed (sha256 `35813d8e87706c5e4ba1225f2362a4ca7ca354c6d59e21b46a50a04866ff2bce`, as in `_INDEX.md`). After the audit's amendments A1–A7 (`case-amended.md`, written 2026-11-25 16:06 EST = 14:06 MST, before any build, run or reading): sha256 `68ad9c5e13797be3e54b5b56dbcd9cd74c16413d583eaef768dcd49ebc9642f9` — the unit tier ran on this version. After runbook-defect fix A8 (§3, cluster tier restarted on this version, 14:13 MST): sha256 **`10fd2528b9e9e20b7afc97947a4f1727684c0a1603c8cd39500eae0f7d7c88ec`** — the frozen version for `_INDEX.md`. |
| **Harness** | `harness/amend.py` (applies A1–A7 to the filed text); `harness/unit/TestReadBlocksMaxBlocks.java`, `harness/unit/run-unit.sh`; `harness/cluster/patch_numblocks.py` (B3c script, unchanged), `harness/cluster/jfr_blocks.py`, `harness/cluster/run-cluster.sh`. Not committed (this run was told not to edit the repository); to be placed under `hadoop/stage4-runtime-verification/jingsong/harness/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous/` when filed. |
| **Tiers and values** | Unit: forged `numBlocks` N ∈ {4194304, 16777216, 67108864, 67108865, 134217728, 2147483647} at `-Xmx1g` and `-Xmx200m`; mutation build (`MAX_BLOCKS = 1048576`) at `-Xmx1g` with the same N plus 1048576, 1048577. Cluster: NameNode only, JDK 11, G1; HEAP ∈ {1g, 256m} × N ∈ {pristine, 4194304, 67108864, 67108865, 2147483647}; mutated jar at 1g × {pristine, 4194304, 1048576, 1048577}. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: heap bytes of the `Block[]` that `readBlocks` allocates, `16 + 4N` (compressed oops). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly | A1: hard-coded constant. The design sweeps the operand N across the boundary (6 values, 3 below/at, 3 above) and varies the constant by mutation (2 values: 64 Mi default, 1 Mi). Reason stated (B2b, B3b). Only two values of the constant itself (rec. 6). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B2d per-thread allocated bytes; B3d JFR `ObjectAllocationOutsideTLAB` sizes, GC log, OOM outcome. Gap named: the array's lifetime (B2d, B3d). |
| A. Core question | usage driven to the limit and past it | Met | N = `MAX_BLOCKS`, `MAX_BLOCKS + 1`, 2·`MAX_BLOCKS`, `Integer.MAX_VALUE` (B2b, B3b); heap arms where the at-limit array cannot fit (200m, 256m). |
| B. Logic | each step says what it establishes | Met | B2c/B3c steps; B2h/B3h say what each control rules out (frame checks, maxOpSize, CRC, JVM limit). |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f/B3f: exact array sizes (16,777,232 / 67,108,880 / 268,435,472 B), exact messages, < 1 MiB above the cap. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly | B2g/B3g cover confirm, over-limit allocation/OOM (refuted), boundary, lazy allocation, mutation, harness defect. The unit table lacked "200m arm does not OOM" (present in B3g) — added (A4); the mutated-jar pristine run had no B3f prediction — added (A7). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: the "invalid number of blocks: N" message + < 1 MiB / no `Block[]` event; ceiling follows the constant through the mutation arm. |
| B. Logic | alternative explanations and their controls | Met | B2h/B3h: positive control (accepted N allocate), mutation (constant, not maxOpSize/CRC), identical framing, pristine run, clean state. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Full test source and patch script with byte layout. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly | B2a/B3a name paths and builds that are not the node's (A1, A5); the test's `MAX` is an inlined compile-time constant and its N list follows `MAX`, which breaks the mutation run as predicted (A2); the mutation build with `-am install` would overwrite the shared `~/.m2` (A3); B3e.8.4's loop never detects "reached active" (A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Test and patch script given in full; JDK 8 + Maven + base build on `pc72`; JDK 11 with `jfr` at `/usr/lib/jvm/java-11-openjdk-amd64`; ports 19000/19870/19868 free (`ss -ltn`, 14:02 MST). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | A 256 MiB array fits a 1g heap (ParallelGC old gen ≈ 683 MiB unit; G1 1 MiB regions, 257 of 1024, cluster) and cannot fit 200m / 256m (array 268,435,472 B > max heap), so the OOM arms are deterministic. Op body after `numBlocks` = permissions 6 B ("u","g", short) + CRC 4 B, so block 0 fails on its second `readLong` (unit). pc72: 125 GiB RAM, 706 GB free on `/mydata`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (rel/release-3.4.2): `FSEditLogOp.java:687` (constant), `:690-706` (`readInt`, `< 0`, `> MAX_BLOCKS` throw with the quoted message, then `new Block[numBlocks]`), `:509-516` (`setBlocks` writer guard), `:569-577` (`writeFields`: long, string, short, 3 longs, `ArrayWritable` count, permissions), `:650` (`readBlocks` call), `:4978-4997` (`Writer.writeOp`: opcode, length = end − start − 1, txid, body, CRC over opcode..body — matches the patch script's `end = hit + 1 + length`), `:5064-5092` (`readOp`: IOException rethrown, other `Throwable` wrapped as "got unexpected exception …"), `:5228-5279` (`decodeOpFrame`: limiter set to `maxOpSize`, not the op length — `readBlocks` can read past the op's CRC into the next op before EOF; covered by B3f's "EOFException or Unexpected block size"), `:159-205` (`OpInstanceCache` has the implicit public constructor), `:5011` (`Reader.create(DataInputStream, StreamLimiter, int)`); `FSEditLogLoader.java:1341,1347` (`PositionTrackingInputStream` public), `:247-257` and `:1063` ("Error replaying edit log at offset"); `LayoutFlags.java:56-58` (header = 2 ints); `Block.java:224-231` ("Unexpected block size"); `FSEditLogOpCodes.java:41` (OP_CLOSE = 9); `hadoop-project/pom.xml:187` (default argLine `-Xmx2048m -XX:+HeapDumpOnOutOfMemoryError …`), `:2469`. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | B2a: use the per-case `copy-source.sh` copy and the node's `~/.m2` 3.4.2 artifacts; `mvn -o -pl hadoop-hdfs test`; never `install` | Applied, A1 (2026-11-25) | Paths in B2a do not exist on the node; `install` would put a (later mutated) jar in the shared `~/.m2`. |
| 2 | B2e test: read `MAX_BLOCKS` by reflection; absolute N list; `s4.extraN`; print cause and JVM facts | Applied, A2 (2026-11-25) | Without (a)/(b) the mutation run tests different N than B2f predicts for, and could keep the inlined old constant. |
| 3 | B2e.4: mutate in the same copy with `sed`, confirm by reflection + `javap`, make the cluster jar with `package`, restore with `git checkout`; add the two arms at the mutated boundary with predictions | Applied, A3 (2026-11-25) | Same reason as 1; the boundary arms tie the cutoff to the constant's value exactly, not only "lower". |
| 4 | B2g: row for "200m arm does not OOM" | Applied, A4 (2026-11-25) | An unstated outcome (the cluster table has it). |
| 5 | B3a/B3e: base-distribution copy, JDK 11 daemon, wait for "RPC up" or exit, keep `.out` per run, mutated-jar pristine prediction and boundary arms | Applied, A5–A7 (2026-11-25) | Runnable as written on the node; a missing prediction for a run the runbook makes. |
| 6 | Vary the constant over ≥ 3 values (e.g. add 16 Mi) | Left for stage 3 | Not needed for an unambiguous run: the N sweep plus two constant values with exact boundaries answers "does it cap, and does the cap follow the constant". |
| 7 | A3(8)(b): `readCompactBlockArray` (OP_ADD_BLOCK, OP_UPDATE_BLOCKS, OP_TRUNCATE) has no upper bound — worth its own case or a stage-5 look | Left for stage 3 | Outside B1's claim. |

**Agreement criteria** — not applicable unless §5.2 chooses run 2.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25 (MST; session clock EST = MST + 2 h; daemon logs UTC = MST + 7 h). Audit frozen 14:06; unit 14:08:36–14:12:02; cluster attempt 0 14:12:14–14:12:33 (defect 1); cluster run 14:13:31–14:15:24 |
| Node | `pc72` (`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` taken 14:02:57 MST ("jingsong-h35-stage4") |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | Unit: OpenJDK `1.8.0_514` (build + surefire, ParallelGC: `PS Scavenge;PS MarkSweep`). Cluster: NameNode on OpenJDK 11 (`/usr/lib/jvm/java-11-openjdk-amd64`, G1, `jfr` tool), as B3a specifies |
| Build tool | Maven 3.6.3 |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` → `/mydata/jingsong-s4/MAX_BLOCKS-readBlocks-MAX_BLOCKS-run1/src` (`rel/release-3.4.2`, commit `439293ec`), made by the interrupted attempt at 11:48 MST; `git status --short` empty when checked 14:02 MST (reused, see §3) |
| Distribution (cluster) | `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24, BUILD SUCCESS) |
| Case-file commit / harness | `cd9e1cded` + amendments (sha256 `68ad9c5e…9642f9`) / harness outside the repo (`harness/`) |
| Storage | `/mydata` (local, 706 GB free); nothing on `/proj` |
| Node lock | released 14:18 MST; nothing running (checked) |
| Full logs | `run1/` here (1.3 MB: unit Maven/surefire logs and `S3RESULT` lines; cluster runner log, per-arm NN logs (gz), `.out` (flags), GC logs, `out/` outcome/JFR summaries/patch lines/oev XML; attempt 0 of the cluster tier). The 26 MB of raw JFR recordings/JSON were deleted with the bulk data; their per-arm summaries are `run1/cluster/out/jfr-*.txt`. On the node only `/mydata/jingsong-s4/MAX_BLOCKS-readBlocks-MAX_BLOCKS-run1/` small logs, conf and harness remain (1.6 MB) |

## 3. Runbook defects and notes

**Note (2026-11-25): interrupted earlier attempt.** A previous agent started this case at 11:45 MST and was writing its
audit amendments when the owner stopped all work at about 11:50 MST (13:50 EST). Nothing had run. What it left: in
`~/writeup-hadoop/out/o35/` an unamended copy of the case file (byte-identical to the filed version, sha256 `35813d8e…`),
`.prev-attempt.md.bak` (an older stage-3 draft of the case, 2026-11-24 11:27, not the filed version; not used), and empty
`harness/` and `run1/` folders; on `pc72` the run folder `/mydata/jingsong-s4/MAX_BLOCKS-readBlocks-MAX_BLOCKS-run1/` with
only `copy-source.log` and the source copy `src/` (11:48 MST, `git status` clean, no build output). No node lock was held
and no process of it was running (checked 14:02 MST). No amendment text was found, so the audit above was done afresh;
the source copy was reused (it is a fresh, clean `copy-source.sh` copy). This attempt is a fresh start, not a resume.

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| 1 | Run 1, cluster tier, attempt 0 (14:12:14–14:12:33 MST) | B3e.5 / B3e.7 (B3c "a clean NameNode stop finalizes and truncates the segment") | After setup, `hdfs --daemon stop namenode` sent SIGTERM (`RECEIVED SIGNAL 15: SIGTERM` in the NN log) and the NameNode left only `edits_inprogress_0000000000000000001` (1,048,576 B, preallocated); `ls name/current/edits_0*` found nothing and the runner stopped there (`run1/cluster-attempt0-defect/run-cluster.log`). No arm, patch or reading had happened. | `hdfs dfsadmin -rollEdits` after the touchz finalizes the segment that holds OP_CLOSE; B3e.7 then uses it (A8). | Fix leaves B3f/B3g unchanged; cluster tier restarted from B3e.1 (fresh distribution copy, fresh format) — 2026-11-25 14:13 MST. The unit tier, already run on version `68ad9c5e…`, is unaffected (A8 touches B3e only). | sha256 `10fd2528b9e9e20b7afc97947a4f1727684c0a1603c8cd39500eae0f7d7c88ec` |

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/run-unit.log` (+ `run1/unit/mvn-*.log`),
`run1/cluster/run-cluster.log` (= `run1/cluster-driver.out`); attempt 0 of the cluster tier in `run1/cluster-attempt0-defect/` (not evidence).

### 4.1 Readings

**Unit tier** (one surefire JVM per heap/build; `alloc` = per-thread allocated bytes around `readOp`; `expected` = `16 + 4N`; every line in `run1/unit/s3result-*.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| JVM facts | `UseCompressedOops=true`; `maxHeap` 1,029,177,344 (`-Xmx1g`) and 201,326,592 (`-Xmx200m`); args `[-Xmx1g]` / `[-Xmx200m]`; ParallelGC; Java 1.8.0_514 | `s3result-x1g.txt`, `s3result-x200m.txt` |
| Instrument known answer | `int[1048576]`: alloc 4,194,320 = expected 4,194,320, in all three JVMs | `s3result-*.txt` `KNOWNANSWER` |
| `-Xmx1g`, N = 4,194,304 | `EOFException`; alloc 16,976,888 (expected array 16,777,232; +199,656, first arm of the JVM) | `s3result-x1g.txt` |
| `-Xmx1g`, N = 16,777,216 | `EOFException`; alloc 67,110,296 (67,108,880 + 1,416) | same |
| `-Xmx1g`, N = 67,108,864 (= `MAX_BLOCKS`) | `EOFException`; alloc 268,436,888 (268,435,472 + 1,416) | same |
| `-Xmx1g`, N = 67,108,865 / 134,217,728 / 2,147,483,647 | `IOException: invalid number of blocks: N.  The maximum number of blocks per file is 67108864`; alloc 2,960 / 2,608 / 2,624 | same |
| `-Xmx200m`, N = 4 Mi / 16 Mi | `EOFException`; alloc 16,976,888 / 67,110,296 | `s3result-x200m.txt` |
| `-Xmx200m`, N = 67,108,864 | `IOException: got unexpected exception Java heap space`, cause `java.lang.OutOfMemoryError`; alloc 1,832 | same |
| `-Xmx200m`, N = 67,108,865 / 134,217,728 / 2,147,483,647 | `invalid number of blocks: N …67108864`, no OOM; alloc 2,880 / 2,608 / 2,624 | same |
| Mutation build: constant | reflective `MAX_BLOCKS=1048576`, inlined 1048576; `javap -constants` on `target/classes` and on the packaged jar: `MAX_BLOCKS = 1048576` | `s3result-mut-x1g.txt`, `javap-mutated.txt`, `javap-mutated-jar.txt` |
| Mutation build, `-Xmx1g`, the six N of B2b | all six `invalid number of blocks: N.  The maximum number of blocks per file is 1048576`; alloc 122,880 (first arm) / 2,656 / 2,656 / 2,656 / 2,608 / 2,608 | `s3result-mut-x1g.txt` |
| Mutation build, N = 1,048,576 / 1,048,577 (A3) | `EOFException`, alloc 4,274,040 (4,194,320 + 79,720) / `invalid number of blocks: 1048577 … 1048576`, alloc 2,640 | same |
| Surefire | 1 test run, 0 failures/errors, BUILD SUCCESS in all three runs; no `.hprof` | `mvn-x1g.log`, `mvn-x200m.log`, `mvn-mut-x1g.log`, `run-unit.log` |
| Clean-up | `FSEditLogOp.java` restored (`MAX_BLOCKS = 67108864` after recompile), test file removed, `git status` empty; nothing installed into `~/.m2` (its `hadoop-hdfs` 3.4.2 files dated 2026-11-23) | `run-unit.log` |

**Cluster tier** (NameNode only, JDK 11 G1; flags from each run's `.out`: `MaxHeapSize=1073741824` (9 runs) or `268435456` (5 runs), `UseCompressedOops`, `UseG1GC`. Segment `edits_0000000000000000001-0000000000000000005` = START_LOG_SEGMENT, MKDIR, ADD, CLOSE (txid 4, offset 259), END_LOG_SEGMENT; no `<BLOCK>`. Every patched file differs from the pristine one in 5–8 bytes (count + CRC). "Block[] event" = JFR `jdk.ObjectAllocationOutsideTLAB` with class `[Lorg/apache/hadoop/hdfs/protocol/Block;` and a `FSEditLogOp$AddCloseOp.readBlocks` frame.)

| HEAP | N | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| 1g | pristine | outcome | RPC up after 2 s; `hdfs dfs -ls /s4` lists `/s4/f`; no error lines | `run1/cluster/out/readings.txt`, `out/ls-h1g-npristine.txt` |
| 1g | pristine | JFR | 0 Block[] events (312 outside-TLAB events; the 4 ≥ 1 MiB are `LightWeightGSet` tables) | `out/jfr-h1g-npristine.txt` |
| 1g | 4,194,304 | outcome | exited after 3 s; `Error replaying edit log at offset 259.  Expected transaction ID was 4`, cause `java.io.EOFException`; `Exiting with status 1` | `readings.txt`, `logs/nn-h1g-n4194304.log.gz` |
| 1g | 4,194,304 | JFR | 1 Block[] event, **16,777,232 B**, top frame `readBlocks:699` | `out/jfr-h1g-n4194304.txt` |
| 1g | 67,108,864 | outcome | exited; `EOFException`; status 1 | `readings.txt` |
| 1g | 67,108,864 | JFR | 1 Block[] event, **268,435,472 B**; stack `readBlocks:699 ← AddCloseOp.readFields:650 ← LengthPrefixedReader.decodeOp:5207 ← Reader.readOp:5067 ← EditLogFileInputStream.nextOpImpl:229` | `out/jfr-h1g-n67108864.txt` |
| 1g | 67,108,865 | outcome / JFR | `invalid number of blocks: 67108865` (`… maximum … is 67108864`), status 1 / 0 Block[] events | `readings.txt`, `out/jfr-h1g-n67108865.txt` |
| 1g | 2,147,483,647 | outcome / JFR | `invalid number of blocks: 2147483647`, status 1 / 0 Block[] events | `readings.txt`, `out/jfr-h1g-n2147483647.txt` |
| 256m | pristine | outcome / JFR | RPC up, `/s4/f` listed / 0 Block[] events | `readings.txt`, `out/ls-h256m-npristine.txt` |
| 256m | 4,194,304 | outcome / JFR | `EOFException`, status 1 / 1 Block[] event, 16,777,232 B | `readings.txt`, `out/jfr-h256m-n4194304.txt` |
| 256m | 67,108,864 | outcome / JFR | `IOException: got unexpected exception Java heap space`, `Caused by: java.lang.OutOfMemoryError: Java heap space`, status 1 / 0 Block[] events (failed allocation) | `readings.txt`, `logs/nn-h256m-n67108864.log.gz` |
| 256m | 67,108,865 | outcome / JFR | `invalid number of blocks: 67108865`, no `OutOfMemoryError` line, status 1 / 0 Block[] events | `readings.txt` |
| 256m | 2,147,483,647 | outcome / JFR | `invalid number of blocks: 2147483647`, status 1 / 0 Block[] events | `readings.txt` |
| 1g, mutated jar | — | jar | `javap`: `MAX_BLOCKS = 1048576` (jar sha256 `1152c6f6…`); original restored after (sha256 `b1f818e8…` = base distribution) | `run-cluster.log` |
| 1g, mutated jar | pristine | outcome / JFR | RPC up, `/s4/f` listed / 0 Block[] events | `readings.txt`, `out/ls-h1g-npristine-mut.txt` |
| 1g, mutated jar | 4,194,304 | outcome / JFR | `invalid number of blocks: 4194304` (`… is 1048576`), status 1 / 0 Block[] events | `readings.txt`, `out/jfr-h1g-n4194304-mut.txt` |
| 1g, mutated jar | 1,048,576 | outcome / JFR | `EOFException`, status 1 / 1 Block[] event, **4,194,320 B** | `readings.txt`, `out/jfr-h1g-n1048576-mut.txt` |
| 1g, mutated jar | 1,048,577 | outcome / JFR | `invalid number of blocks: 1048577`, status 1 / 0 Block[] events | `readings.txt` |
| all | | liveness | no NameNode process left after any arm (runner check), none at the end | `run-cluster.log` ("NameNode processes left: []") |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the heaps were in force (`maxHeap` and `args` lines) and compressed oops on, so the array sizes are `16 + 4N` [observed: `s3result-*.txt`]; the instrument reads an exact known answer [observed: `KNOWNANSWER`]; the mutated constant was in the classes that ran [observed: reflective `MAX_BLOCKS=1048576`, `javap-mutated*.txt`]. N spanned the limit (≤ and > `MAX_BLOCKS`) in every build. Cluster: every patched run decoded the same op (txid 4, offset 259) through the normal startup path [observed: NN logs, sample stack]; heaps and G1 confirmed from `-XX:+PrintCommandLineFlags` [observed: `run1/cluster/logs/nn-*.out`]; framing identical (5–8 bytes differ) and the name directory restored from `name.pristine` each run [observed: `run-cluster.log`]; pristine runs start at both heaps and with the mutated jar [observed: `ls-*.txt`]. Valid.
2. **Readings.** Accepted unit arms allocate the array plus 1,416 B, except the first arm of each JVM (+199,656 B at 4 Mi; +79,720 B for the mutation's N = 1 Mi, run after six rejected arms) and the first rejected arm of the mutation JVM (122,880 B) — first-use class loading and interpretation of the paths [inferred: they occur only on the first use of a path in a JVM and are far below the 1 MiB threshold]. No other gaps or outliers. The cluster's other ≥ 1 MiB outside-TLAB events are `LightWeightGSet` tables (NN startup) and one 1 MiB `byte[]` in `BufferedInputStream.fill`, in every run including the pristine ones [observed: `out/jfr-*.txt`].
3. **Matched row.** Unit B2g row 1, "Alloc ≈ 16 + 4N for N ≤ 64 Mi, and < 1 MiB with 'invalid number of blocks' for N > 64 Mi — claim confirmed": 16,976,888 / 67,110,296 / 268,436,888 B for 4 Mi / 16 Mi / 64 Mi; 2,608–2,960 B with the message for the three larger N [observed: `s3result-x1g.txt`]; and B2g row 2, "At `-Xmx200m`: N = 64 Mi OOMs but N = 64 Mi + 1 fails cleanly" [observed: `s3result-x200m.txt`]. The mutation build rejects every B2b value with the 1048576 message and moves the boundary exactly (1,048,576 accepted with 4,274,040 B, 1,048,577 rejected with 2,640 B) — B2f's mutation line and A3's predictions [observed: `s3result-mut-x1g.txt`]. Cluster B3g row 1, "Matches B3f: allocation of 16 + 4N up to N = 64 Mi; none and a clean 'invalid number of blocks' above": one Block[] event of exactly 16,777,232 and 268,435,472 B, none above, each with the B3f message [observed: `out/jfr-*.txt`, `readings.txt`]; and B3g row 2, "At 256m, N = 64 Mi OOMs while N = 64 Mi + 1 fails cleanly" [observed: `logs/nn-h256m-*.log.gz`]. Every one of the 14 B3f rows (11 filed + 3 of A7) holds.
4. **Excluded rows.** Unit: "Any N > 64 Mi gives alloc ≥ 256 MiB, OOM, NegativeArraySize/VM limit" (claim wrong) — max 2,960 B, no OOM at either heap. "N = 64 Mi gives 'invalid number of blocks'" (boundary) — accepted at 1g, OOM at 200m. "Alloc for N ≤ 64 Mi far below 4N" — ≥ 4N + 16 in every accepted arm. "Mutation build still accepts 4 Mi" — rejected. "(A3) mutated boundary differs" — 1 Mi accepted, 1 Mi + 1 rejected. "(A4) 200m arm does not OOM" — it OOMed. "Harness defect (sentinel/CRC/length)" — no such failure; every accepted arm reached `readBlocks` (EOF after the array). Cluster: "N > 64 Mi produces a large Block[] event, OOM or VM limit" — 0 events, no OOM line in the 1g runs or the 256m 64 Mi + 1 run. "N = 64 Mi rejected" — accepted (1g). "N ≤ 64 Mi decodes with no large Block[] event" — events present at exact sizes. "64 Mi at 256m does not OOM" — it OOMed. "Pristine fails / checksum or 'has size' error" — pristine runs start; no checksum or size error. "Mutation jar still accepts 4 Mi" — rejected; "(A7) mutated boundary differs" — 1 Mi accepted with 4,194,320 B, 1 Mi + 1 rejected.
5. **Observed vs. inferred.** The conclusion depends on: (a) the per-thread counter attributes the accepted arms' allocation to the `Block[]` (inferred from size: alloc − (16 + 4N) is 1,416 B in steady state, and the counter is exact on a known answer — observed); (b) the OOMs come from `new Block[67108864]` (cluster observed: `Caused by: java.lang.OutOfMemoryError: Java heap space at …AddCloseOp.readBlocks(FSEditLogOp.java:699)` in `logs/nn-h256m-n67108864.log.gz`; unit inferred: same op and code, cause `OutOfMemoryError` printed, and a 268,435,472 B array exceeds the 201,326,592 B max heap); (c) JFR records every humongous allocation (observed: 1 event per accepted arm at the exact predicted size, 0 in pristine runs).
6. **Deviations and gaps.** A1–A7 (prebuilt artifacts, same-copy mutation, harness hardening, a missing prediction row, wait condition) and A8 (runbook defect 1: `rollEdits` before the stop). Cluster tier restarted once; attempt 0 ran only the setup and is not evidence. Not observed: the array's lifetime (garbage at once; the NN exits). The unbounded `readCompactBlockArray` path (A3.8(b)) was not exercised — outside B1.
7. **Core question.** Usage follows the constraint: for counts up to `MAX_BLOCKS` the decoder allocates exactly `16 + 4N` bytes of heap however few bytes follow (unit: 3 values; NameNode: 16,777,232 and 268,435,472 B) (parts 1, 3), and for counts above it nothing is allocated — the "invalid number of blocks" rejection fires first, even for `Integer.MAX_VALUE` (8 GiB requested) (parts 3, 4). The discriminating arms show it is the check that prevents the allocation: at 200m/256m a count of exactly 64 Mi OOMs and kills NameNode startup with "Java heap space", while 64 Mi + 1 fails cleanly (part 3). The cap moves with the constant: at `MAX_BLOCKS = 1 Mi` the boundary is exactly 1,048,576 / 1,048,577 in both tiers (part 3). So `MAX_BLOCKS` caps the up-front edit-decode allocation at 256 MiB (+16 B).

**Conclusion (one line):** Unit — B2g rows 1 and 2 (with the mutation line of B2f) — **Confirmed**. Cluster — B3g rows 1 and 2 — **Confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/s3result-{x1g,x200m,mut-x1g}.txt` (maxHeap, args, coops, KNOWNANSWER 4194320 = 4194320 ×3, reflective and inlined MAX); `run1/unit/javap-mutated-jar.txt` (`1048576`); `run1/cluster/run-cluster.log` (segment opcodes, "bytes differing from pristine" 5/6/8, FLAGS lines 9 × 1073741824 + 5 × 268435456, "patched OP_CLOSE at offset 259: numBlocks 0 -> N" for each arm). |
| 2. Readings | yes | Recomputed alloc − expected from `s3result-*.txt`: +199,656, +1,416, +1,416 (1g), same at 200m for 4/16 Mi, +79,720 (mutation 1 Mi). `out/jfr-*.txt`: BIG events other than Block[] are `LightWeightGSet$LinkedElement[]` and `[B` from `BufferedInputStream.fill`, present in pristine runs too. |
| 3. Matched row | yes | `out/readings.txt` re-read line by line against B3f's 14 rows: outcomes and `BLOCKARR size=` values (16777232 ×2, 268435472, 4194320) match; `logs/nn-h256m-n67108864.log.gz` holds `got unexpected exception Java heap space` / `Caused by: java.lang.OutOfMemoryError: Java heap space`. |
| 4. Excluded rows | yes | `grep -c OutOfMemoryError` = 0 in all 1g logs and the 256m 64 Mi + 1 log; no "Checksum"/"has size" lines; `blockArrFromReadBlocks=0` in every rejected and pristine run. |
| 5. Observed vs. inferred | yes | (a)–(c) as stated; (b) re-read: the OOM stack in `logs/nn-h256m-n67108864.log.gz` starts at `readBlocks(FSEditLogOp.java:699)` ← `readFields:650` ← `decodeOp:5207`. |
| 6. Deviations and gaps | yes | Defect 1 and A8 recorded in §3; attempt-0 log in `run1/cluster-attempt0-defect/` shows only the setup (no `patched` line). |
| 7. Core question | yes | Follows B1 and the B2h/B3h controls: positive control (accepted arms allocate), discriminating heap arms, mutation boundary, pristine runs. |

### 5.2 Run 2?

**No** — 2026-11-25. The conclusion rests on direct observations (exact byte counts, JFR events with stacks, error messages), both tiers and the mutation agree, and the result neither refutes the case nor confirms a bypass of the traced check.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps on both tiers).

**Claim tested (B1):** When a process decodes an OP_ADD/OP_CLOSE whose block count is N: for N ≤ 67,108,864 (`MAX_BLOCKS`) it allocates a `Block[]` of `16 + 4N` bytes however few block bytes follow; for N > 67,108,864 it allocates no such array and fails with "invalid number of blocks: N". So the up-front allocation is capped at about 256 MiB, and the cap moves if the constant is changed.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g rows 1 and 2 (alloc = `16 + 4N` + 1,416 B steady state for 4/16/64 Mi; 2.6–3.0 KB with the rejection for 64 Mi + 1, 128 Mi, `Integer.MAX_VALUE`; at 200m 64 Mi OOMs, 64 Mi + 1 fails cleanly; mutation `MAX_BLOCKS = 1 Mi` moves the boundary to exactly 1,048,576 / 1,048,577) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | Confirmed — B3g rows 1 and 2 (NameNode startup replay: one `Block[]` of 16,777,232 / 268,435,472 B for 4 Mi / 64 Mi, none above with "invalid number of blocks"; at 256m 64 Mi → "got unexpected exception Java heap space", 64 Mi + 1 → clean rejection; mutated jar: 4,194,320 B at 1 Mi, rejection at 1 Mi + 1 and 4 Mi; pristine starts in every configuration) | caps | run 1 + self-check (after one restart for runbook defect 1) | 2026-11-25 |

**Positive control:** not required (positive estimate); present anyway — the accepted arms (B2h/B3h) and the pristine runs.

**Outcome class reason:** estimate `positive`, effect `caps` on both tiers → true positive.

**Findings beyond the verdict (for Jingsong; upstream/doc candidates, check JIRA first):**
- The cap is coarse and the allocation does not depend on the bytes present: an OP_CLOSE with a valid CRC and no block data after its count (only the permissions follow) makes the decoder allocate 268,435,472 B (measured on the NameNode). At a NameNode heap of 256 MiB a forged count ≤ `MAX_BLOCKS` OOMs and stops startup, while a larger count fails cleanly — a smaller claim does more damage than a larger one (A3.8(a) confirmed at runtime).
- `Reader.readOp` turns the `OutOfMemoryError` into an ordinary `IOException("got unexpected exception Java heap space")` (`FSEditLogOp.java:5081-5085`), so the NameNode reports an edit-log error, not an OOM.
- Memory holder worth an OOM look: the eager `new Block[numBlocks]` in `AddCloseOp.readBlocks` (`FSEditLogOp.java:699`), and the unbounded `FSImageSerialization.readCompactBlockArray` (`:509`; OP_ADD_BLOCK, OP_UPDATE_BLOCKS, OP_TRUNCATE), not exercised here (up to ~8 GiB from a VInt count).
- Environment lesson: `hdfs --daemon stop namenode` (SIGTERM) leaves the current edits segment in progress (1 MiB preallocated); `hdfs dfsadmin -rollEdits` before the stop gives a finalized segment (runbook defect 1, A8).
- Method lesson: a hard-coded constant read by a test is inlined at compile time; read it by reflection in mutation runs (A2a).

**Feedback filed:** `case-amended.md` — amendments A1–A7 (audit) and A8 (runbook defect 1), and section D filled. Not written to the repository (this run was told not to edit it); to file: copy `case-amended.md` over the case file (then record its new sha256 in `_INDEX.md` §4; the frozen pre-section-D version is `10fd2528…`; with section D filled it is `00d615b79ee28a07b7e56f6859590d27527c101a778e6004b4b184289ba94db7`), this file to `hadoop/stage4-runtime-verification/jingsong/results/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md`, small logs to `results/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous/run1/`, `harness/` to `harness/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous/`, and update the `_INDEX.md` row (stage 4: Confirmed — caps (unit + cluster), TP), `queue.csv` order 35 and `FLOWCHART.md` counts.
