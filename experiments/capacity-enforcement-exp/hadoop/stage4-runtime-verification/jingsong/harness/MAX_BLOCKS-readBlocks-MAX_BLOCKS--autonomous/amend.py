#!/usr/bin/env python3
# Inserts the stage-4 audit amendments (2026-11-25) into case-amended.md after fixed line numbers
# of the case file as filed (sha256 35813d8e...). Insert bottom-up so the numbers stay valid.
import sys
p = sys.argv[1]
L = open(p, encoding='utf-8').read().split('\n')
ins = {
95: """
> **Amendment A1 (2026-11-25, stage-4 audit, before any reading).** On the stage-4 node (`pc72`) the tree is the per-case copy made by `copy-source.sh` (`/mydata/jingsong-s4/MAX_BLOCKS-readBlocks-MAX_BLOCKS-run1/src`, `rel/release-3.4.2`), not `~/hadoop-3.4.2`. The `-am install` build is replaced by the node's prebuilt 3.4.2 artifacts in `~/.m2` (Jingsong's `environment.md` §3): the module is compiled and tested offline with `mvn -o -B -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestReadBlocksMaxBlocks -Dmaven-surefire-plugin.argLine="…"`, which compiles the module's own main and test classes from the copy. Nothing is `install`ed, so a mutated `hadoop-hdfs` never reaches the shared `~/.m2`. JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`) builds and runs the tests. B1, B2f and B2g are unchanged.""",
213: """
> **Amendment A2 (2026-11-25, stage-4 audit, before any reading).** Harness changes that leave B1, B2f and B2g unchanged; the test that runs is the one in the results file's `harness/unit/`:
> - (a) `MAX` is read by reflection (`AddCloseOp.class.getField("MAX_BLOCKS").getInt(null)`). `MAX_BLOCKS` is a compile-time constant that `javac` inlines into the test class, so a test class left uncompiled after the mutation would keep the old value. The test also prints the inlined value, to show which build it was compiled against.
> - (b) The N list is the absolute values of B2b (4194304, 16777216, 67108864, 67108865, 134217728, 2147483647) in every build, not expressions of `MAX`. As written, the mutation run would test 1 Mi, 1 Mi + 1 and 2 Mi instead of the values B2f's mutation line predicts for.
> - (c) Extra N values can be appended with the system property `s4.extraN` (used only in the mutation run, A3).
> - (d) Each arm also prints the exception's cause class (to show an OOM inside the wrapped `IOException`), and the test prints once the JVM version, GC names and the input arguments, so the heap actually in force is on record.""",
217: """
   > **Amendment A3 (2026-11-25, stage-4 audit, before any reading).** The mutation runs in the same per-case copy, not a second tree built with `install`: `sed` changes `FSEditLogOp.java:687` to `static final public int MAX_BLOCKS = 1024 * 1024;`; the module's tests run offline as in step 2 (`-Xmx1g`) with `-Ds4.extraN=1048576,1048577`; the mutated constant is confirmed by the test's reflective `MAX_BLOCKS=1048576` line and by `javap -constants` on `target/classes`. `mvn -o -B -pl hadoop-hdfs-project/hadoop-hdfs package -DskipTests -Dmaven.javadoc.skip=true` then makes the mutated jar for B3e.9, copied out of `target/`. Finally the file is restored with `git checkout`, the module recompiled (`mvn -o … compile`) and `git status` must be clean. Two arms are added at the mutated boundary; their predictions are under B2f.""",
230: """
> **Amendment A3, added predictions (2026-11-25, before any reading).** Mutation build, extra arms: N = 1,048,576 (= the mutated `MAX_BLOCKS`) is accepted, alloc ≥ 4,194,320 B, `EOFException`; N = 1,048,577 is rejected with "invalid number of blocks: 1048577.  The maximum number of blocks per file is 1048576", alloc < 1 MiB. They are read with B2g rows 1, 4 (a rejection of 1,048,576 is the off-by-one row, at the mutated limit) and 6.""",
242: """| (A4, 2026-11-25) At `-Xmx200m`, N = 64 Mi does not OOM | The heap in force is larger than intended (check the `maxHeap` line). The discriminating row is not shown: Not confirmed for it; rerun with a smaller heap. |""",
274: """
> **Amendment A5 (2026-11-25, stage-4 audit, before any reading).** Build and paths on `pc72`: instead of rsync + `mvn package -Pdist` + tar, the distribution is a `cp -a` copy of the node's base build (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`, same tag, environment.md §4), so `HADOOP_HOME=$RUN/hadoop` with `RUN=/mydata/jingsong-s4/MAX_BLOCKS-readBlocks-MAX_BLOCKS-run1/cluster`. The daemon runs on JDK 11 (`/usr/lib/jvm/java-11-openjdk-amd64`, which has `jfr`); `JAVA_HOME` is set in `$HADOOP_CONF_DIR/hadoop-env.sh` and `HDFS_NAMENODE_OPTS` is exported per run by the runner. `core-site.xml` also sets `hadoop.security.authentication=simple`. The mutated jar of B3e.9 is the one A3 makes. Everything else in B3a holds.""",
339: """      > **Amendment A6 (2026-11-25, before any reading).** The loop as written waits only for an exit. The runner waits until the NameNode process has exited or its log shows `NameNode RPC up at` (the edits are replayed before the RPC server starts, so a replay failure exits first), at most 60 s; for a pristine run it then waits for `hdfs dfsadmin -safemode get` to answer before step 6.""",
343: """      > **Amendment A6 (cont.).** The `.out` file (it holds the `-XX:+PrintCommandLineFlags` line) and the GC log are kept per run too (`nn-$TAG.out`); the JFR file is written at JVM exit (`dumponexit=true`), so step 9 runs after the NameNode has exited.""",
349: """   > **Amendment A7 (2026-11-25, stage-4 audit, before any reading).** Step 9.3 also runs N = 1,048,576 and N = 1,048,577 with the mutated jar (`HEAP=1g`). B3f lacked a prediction for the mutated-jar pristine run; the rows added under B3f give it and the two boundary arms.""",
365: """| (A7) 1g, mutated jar | pristine | starts, `/s4/f` listed | none ≥ 1 MiB |
| (A7) 1g, mutated jar | 1,048,576 | same failure kind as 4 Mi with the original jar (`EOFException` or "Unexpected block size") | one event, 4,194,320 B |
| (A7) 1g, mutated jar | 1,048,577 | "invalid number of blocks: 1048577.  The maximum … is 1048576" | none ≥ 1 MiB |""",
378: """| (A7, 2026-11-25) Mutated jar rejects 1,048,576, or accepts 1,048,577 | The mutated boundary differs from the trace: claim wrong at the boundary. |""",
}
for ln in sorted(ins, reverse=True):
    L[ln:ln] = ins[ln].split('\n')
open(p, 'w', encoding='utf-8').write('\n'.join(L))
