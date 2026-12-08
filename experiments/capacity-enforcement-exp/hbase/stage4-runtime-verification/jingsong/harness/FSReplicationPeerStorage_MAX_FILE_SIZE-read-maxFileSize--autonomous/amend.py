#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A8 (2026-12-08) into case-amended.md, each next to the text it changes.
Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()

def after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + text)

T = "\n\n> **A{n} (2026-12-08, stage 4 audit, before any reading).** "

after("- Filesystem: local FS via `HBaseCommonTestingUtility.getDataTestDir(...)` (under `target/`), as `TestRotateFile` does.",
T.format(n=1) + "Environment and build, replacing the lines above where they differ. Node `pc99` (JDK 8 `1.8.0_514`, "
"Maven 3.6.3 online). Per-case source copy `/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1/src` "
"made with `copy-source.sh` (not `rsync` of a user tree). **No `mvn install`**: the `2.6.7` artifacts are already in `~/.m2` "
"from the node build, and a case copy must never install into the shared `~/.m2`. Run: "
"`mvn -B -pl hbase-client test -Dtest=TestRotateFileCapProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` "
"and the same with `-pl hbase-replication -Dtest=TestFSPeerStorageCapProbe` (script `unit-run.sh`). Both classes carry "
"`@Tag(SmallTests.TAG)` so they run in surefire's first part. Each class uses **one `@Test` that loops over the cases** "
"(fresh directory and fresh `RotateFile`/storage per case) instead of a `@ParameterizedTest`; the cases, assertions and "
"printed lines are those of B2c/B2f. The surefire fork's heap and GC (`-Xmx2200m -Xms1000m`, Parallel GC on JDK 8, from "
"`hbase-surefire.argLine`) are printed from inside the test (`ENV` line). Pass/fail is read from the surefire counts "
"(`Tests run / Failures / Errors`), not Maven's exit code.")

after("2. Write/read boundary, M = 16 MiB, through the public path: `rotateFile.read(); rotateFile.write(new byte[D]); rotateFile.read();` for D ∈ {M−12, M−11, M, M+1} = {16,777,204; 16,777,205; 16,777,216; 16,777,217}. Arithmetic: header = D + 12 (A3), so D = M−12 gives header M (accepted), D = M−11 gives M+1 (rejected).",
T.format(n=2) + "**Warm-up arm and baseline (method lesson of orders 7/14/16).** Before any measured case, each probe "
"class runs a discarded warm-up twice (empty-directory `read()`; a header-only file with L = 1 KiB and a rejected one with "
"L = M+1 at M = 1 MiB; a 1 KiB `write`+`read`; a rejected `write` of M+1 bytes at M = 2 KiB; for the peer-storage class an "
"`addPeer`/`listPeerIds`/`getPeerConfig` of a small peer and a rejected `listPeerIds`), so every class and code path the "
"measured window uses is loaded; nothing from it is printed as a reading. Before every measured call the test runs "
"`System.runFinalization()` + `System.gc()` twice. The B2h baseline Δ₀ (empty directory, M = 16 MiB) is read three times "
"after the warm-up. Each case uses its own directory (peer storage: its own root directory and storage instance, so a "
"crafted directory in one case cannot fail another). The 4·M value is 4 MiB / 64 MiB / 256 MiB for M = 1 / 16 / 64 MiB.")

after("- Print one line per case: `M, L or D, outcome, Δ`. Not observable: which object the bytes went to (only the per-thread total); bounded by keeping the read call the only work between the two samples.",
T.format(n=3) + "**Instrument resolution and retained copies counted from source.** `getThreadAllocatedBytes` on JDK 8 "
"counts every byte the thread allocates, inside or outside a TLAB, so a `byte[L]` adds exactly align8(L + 16) bytes "
"(16-byte array header): 1,048,592 for L = M−1 and M at M = 1 MiB; 16,777,232 at 16 MiB; 67,108,880 at 64 MiB; "
"268,435,472 for the control. Besides that array, one header-only `read()` allocates only small objects (two "
"`fs.open` calls on the checksummed local FS with their 4 KiB-scale stream and checksum buffers, an `EOFException` for "
"`-0` and a `FileNotFoundException` for `-1` with stack traces, the `Path`/`CRC32`/log objects) — tens of KiB; the "
"**allowance is 1 MiB** for all of them plus logging at DEBUG and JIT-time variation. A **successful** `read()` of a "
"D-byte payload (boundary row D = M−12) holds three D-sized arrays from source: `byte[D+12]` (`RotateFile.java:80`), the "
"protobuf parse copy of the `bytes` field (`:91`, `CodedInputStream` over an array copies with `ByteString.copyFrom`), and "
"`getData().toByteArray()` (`:129`): expected Δ ≈ 3·D + 72 B + small = 50,331,680 B + < 1 MiB (recorded; the frozen band "
"stays the filed [D, 4·D]). The rejected rows allocate none of these.")

after("`TestFSPeerStorageCapProbe`: L = 16,777,215 → `listPeerIds()` returns [] (EOF), Δ ≥ L; L = 16,777,217 and 1 GiB → `ReplicationException` \"Cannot get the list of peers\" caused by \"Invalid file length\", Δ < 1 MiB. Big peer → `addPeer` succeeds, then `listPeerIds()` throws `ReplicationException` (peer stored but unreadable).",
T.format(n=4) + "**Exact bands and verdict words (unit tier).** Claim rows (they decide the verdict): every "
"header-only row and the control of the table above, and the `TestFSPeerStorageCapProbe` (a) rows. Accepted rows "
"(L ≤ M, control): outcome null (peer storage: `[]`) and align8(L+16) ≤ Δ < align8(L+16) + 1 MiB (control: "
"Δ ≥ 268,435,472). Rejected rows (L > M): `IOException` whose message starts with the exact `Invalid file length <L>,` "
"(peer storage: `ReplicationException: Cannot get the list of peers` caused by it) and Δ < 1 MiB. Baseline Δ₀ < 1 MiB. "
"Secondary rows (recorded with their bands; a miss is reported as a finding and does **not** change the verdict, as B2g "
"calls them secondary): boundary D = 16,777,204 → write OK, `-0` length D+20 = 16,777,224, read returns D zero bytes, "
"D ≤ Δ ≤ 4·D; D = 16,777,205 / 16,777,216 → write OK, length D+20, read throws `Invalid file length` D+12 "
"(16,777,217 / 16,777,228), Δ < 1 MiB; D = 16,777,217 → write throws `Data size 16777217 is greater than max allowed size "
"16777216`, no file. Big peer: D = `toByteArray(cfg).length` ∈ [16,777,205, 16,777,216], `addPeer` OK, `-0` length "
"D+20, `listPeerIds()` and `getPeerConfig(\"big\")` throw `ReplicationException` caused by `Invalid file length <D+12>`, "
"Δ around `listPeerIds()` < 1 MiB.\n>\n> Verdicts: **Confirmed — caps** if every claim row is in its band (the threshold "
"then moves with M at 1, 16 and 64 MiB and the control moves). **Refuted — does not cap** if any rejected row (finite M) "
"shows Δ ≥ L. **Not confirmed** if the control shows Δ < 268,435,472, if an accepted row shows Δ < align8(L+16) "
"(allocation not reached), or if any other claim band is missed. No Partial row is used.")

after("- Variant jars (knob): in `/mydata/<user>/hbase-build`, edit `FSReplicationPeerStorage.java:221` to `64 * 1024 * 1024` (variant A) or `Long.MAX_VALUE` (control variant U), `mvn -pl hbase-replication install -DskipTests -Dhadoop.profile=3.0`, copy `hbase-replication/target/hbase-replication-2.6.7.jar` to `/mydata/<user>/jars/hbase-replication-<variant>.jar`; restore the line. Keep the stock jar from `$HBASE_HOME/lib/` as `hbase-replication-stock.jar`. Verify each: `javap -constants -p -cp <jar> org.apache.hadoop.hbase.replication.FSReplicationPeerStorage | grep MAX_FILE_SIZE`.",
T.format(n=5) + "**Environment, build and runtime (replaces the build lines above where they differ; script "
"`cluster-run.sh`).** No new build: the distribution is a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` "
"(built 2026-12-07 with `-Dhadoop.profile=3.0`) at `$R/cluster/hbase`. Variant jars are built in the per-case source copy "
"with `mvn -B -pl hbase-replication package -DskipTests -Dhadoop.profile=3.0` (**package, never install**), after the unit "
"tier, then the line is restored with `git checkout` and the module cleaned; every jar is checked with `javap` before use. "
"**Runtime JDK 8** (`1.8.0_514`, the node's HBase JDK; it has the JFR backport and its own `jfr` tool and "
"`jdk.jfr.consumer` API), not JDK 11: the JFR options are the same; GC logging uses the JDK 8 flags "
"`-Xloggc:<file> -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps` (`-Xlog:gc*` is JDK 9+), and the JFR "
"repository is put in the run folder (`-XX:FlightRecorderOptions=repository=…`, `disk=true`). Heap 2 GiB set explicitly "
"(`HBASE_HEAPSIZE=2g`); GC is `bin/hbase`'s JDK 8 default (CMS). All paths under "
"`/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1/cluster/` (`hb-run/root`, `wal`, "
"`tmp`, `zk`, `logs`, `pids`) instead of `/mydata/<user>/hb-run`; `HBASE_CONF_DIR` is a copy of the shipped conf with the "
"B3a properties. Start with `start-hbase.sh` (standalone, no ssh), stop with `stop-hbase.sh` and wait for the JVM pid. "
"`PeerProbe` is compiled with JDK 8 `javac` against `hbase classpath` (log4j jars prepended); its `remove <id>` first "
"waits ≤ 30 s until the peer is listed. A JFR reader `JfrExtract.java` (JDK 8 `jdk.jfr.consumer`) replaces the "
"`jfr print | grep` pipeline (same events, same stack filter, exact sizes).")

after("Duration ≈ 2 min per (jar, L); 12 combinations plus restarts ≈ 40 min.",
T.format(n=6) + "**Workload completed and made exact.** (1) Data directories (`root`, `wal`, `tmp`, `zk`) are wiped "
"before each jar's start, so every jar starts from an empty peers directory and no procedure is replayed. (2) Control U is "
"run with all four L, like the other jars (B3f gave only 512 MiB). (3) Per case, the JFR recording `cap` is dumped after "
"step 4 and only allocation events with start time in the case window [start of step 1, end of step 4 + 2 s] (epoch ms) "
"are read; for each event whose stack contains `org.apache.hadoop.hbase.util.RotateFile` the reader prints type, "
"`allocationSize`, top frame and line, and it also prints every other allocation ≥ 1 MiB in the window (unattributed). "
"(4) `jstat -gc <pid> 1000` runs during each case (stopped at its end); the master log is grepped per case for the exact "
"`Invalid file length <L>, either less than 0 or greater then max allowed size <cap>` and for "
"`update peer storage for peer p<L> failed`. (5) In an accepted case, `FSReplicationPeerStorage.addPeer` reads the crafted "
"file **twice** (the existence check `:99` and `write()`'s initialising `read()` `:231`), so two `byte[L]` allocations are "
"expected per add. (6) The optional `addbig` is run once with the stock jar after its four cases, then HBase is restarted on "
"the same data; it is **recorded only** (no verdict weight). From source, the RegionServer's refresh of the new peer "
"(`ReplicationPeers.addPeer` → `getPeerConfig`) also reads the file and fails, so the add may not return OK within 60 s; "
"the bands below are on the stored file length (D+20) and the restart failure (`Invalid file length` D+12).")

after("In rejected cases, repeated retries produce no growth in old gen attributable to the probe. Optional `addbig` (stock): add returns OK, peer file length = D+20; restart → master initialization fails citing `Invalid file length D+12`.",
T.format(n=7) + "**Exact bands (cluster tier).** Instrument: JFR `allocationSize` is the exact object size of every "
"allocation outside a TLAB (and of the allocation that opened a new TLAB); a ≥ 16 MiB array cannot fit an existing TLAB "
"on this heap, so it is always one of the two events; the accepted cases and control U show that the instrument sees these "
"arrays. Allowance: size band [align8(L+16), align8(L+16) + 64 B] (header layout only). Claim observables: (i) accepted "
"case (L ≤ cap: stock L = 16,777,215; A L = 16,777,215 / 16,777,217 / 50,331,648; U all four L): ≥ 1 event at "
"`RotateFile.read(Path)` line 80 with size in the band (16,777,232 / 16,777,240 / 50,331,664 / 536,870,928); expected count "
"2 (A6 (5)), recorded. (ii) Rejected case (stock L = 16,777,217 / 50,331,648 / 536,870,912; A L = 536,870,912): no "
"allocation event with a `RotateFile` frame of ≥ 1 MiB in the window, and ≥ 1 master-log line with the exact "
"`Invalid file length <L>, either less than 0 or greater then max allowed size <cap>` (cap 16777216 / 67108864). "
"(iii) Baseline p0 per jar: no `RotateFile` event ≥ 1 MiB. Recorded, not banded (consequences, not needed by the claim): the "
"probe's `OK`/`TIMEOUT`, the retry count, `jstat`/GC-log old-gen changes, unattributed allocations ≥ 1 MiB.\n>\n> Verdicts: "
"**Confirmed — caps** if (i)–(iii) hold for every case of stock, A and U (the threshold then moves with the jar: "
"16,777,217 and 48 MiB rejected by stock, accepted by A; 512 MiB rejected by A, accepted by U). **Refuted — does not cap** "
"if any rejected case shows a `RotateFile` allocation ≥ L. **Not confirmed** if U shows no 536,870,928-byte event, if an "
"accepted case shows no event in the band (instrument or workload did not reach the read), or if a rejected case lacks the "
"exact log line (read path not taken). Optional `addbig`: recorded only.")

after("| Optional `addbig`: master fails on restart | Confirms the write/read framing inconsistency (secondary) |",
T.format(n=8) + "**Reading of these rows.** The rows above map to the verdict words of A7. \"Allocations ≈ L\" means "
"the A7 size band; \"none for L > cap\" means no `RotateFile` event ≥ 1 MiB plus the exact log line. The probe outcome "
"columns of B3f are recorded only (A7).")

open(dst, "w").write(s)
print("amended ->", dst)
