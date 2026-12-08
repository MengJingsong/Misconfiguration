#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A7 (2026-12-08) into case-amended.md (a copy of the case as filed).
Each block is inserted directly after the anchor line it amends. Run once on a fresh copy of case-as-filed.md."""
import sys

P = sys.argv[1] if len(sys.argv) > 1 else "case-amended.md"
t = open(P).read()

B = "/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1"

A = {}

A["Run: `mvn -pl hbase-server test -Dtest=TestSpaceQuotaLimitCap#<method> -Dhadoop.profile=3.0`\n(surefire default heap is enough; data under `hbase-server/target/test-data`, local disk).\n"] = f"""
> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc99`, run folder `$B` = `{B}`.
> The source copy is `copy-source.sh pc99:$B/src` (from the repository's `systems/hbase/source/`, `rel/2.6.7`), not an rsync
> of `~/hbase-2.6.7`. **No `mvn install`** (it would overwrite the shared `~/.m2` 2.6.7 artifacts that the node build already
> installed): the test file goes to `$B/src/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/` and the whole class runs
> once with `mvn -B -pl hbase-server test -Dtest=TestSpaceQuotaLimitCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.timeout=2400` (Maven online; JDK 8; fork heap `-Xmx2200m` from `hbase-surefire.argLine`, root `pom.xml:728,739`).
> The class is tagged **`@Tag(MediumTests.TAG)`**, like `TestSpaceQuotaOnBulkLoad`, not `LargeTests`: the default profile runs
> only the Small and Medium groups (`pom.xml:718-719`), so a LargeTests class would be skipped even with `-Dtest`. Methods run
> in name order (`@TestMethodOrder(MethodName)`): `t1Cap2m`, `t2Cap8m`, `t3Cap32m`, `t4NoFlush`, `t5ControlNoQuota`,
> `t6BulkLoad`. The verdict is read from the printed lines (`unit-lines.txt`, `analyze.py`), not from JUnit assertions; the
> test asserts only set-up conditions. Script: `harness/unit-run.sh`.
"""

A["one region. Writer loop: batch = 16 Puts, row key `String.format(\"r%08d\", i)`, one 64 KiB value of\n"] = None  # placeholder (anchor checked below)

A["before `W` for every `L`. For `flushEach = false` use `L = 8 MiB`, `W = 32 MiB`, then after the\nloop call `admin.flush(tn)` and continue writing 4 more batches.\n"] = """
> **A2 (2026-12-08, stage-4 audit; workload, before any reading).** (1) **One region, no split:** every table of both tiers is
> created with `SPLIT_POLICY => DisabledRegionSplitPolicy`. Under the default `SteppingSplitPolicy` the only region splits at
> 2 × flush size = 256 MiB; its daughters hold reference files, which `getHFilesSize` does not count (`HStore.java:1856-1859`),
> and the split parent is skipped (`FileSystemUtilizationChore.java:113-117`), so a split would reset the operand mid-run (the
> cluster 1 GiB run and the 768 MiB control pass 256 MiB). (2) **Distinct table per run** instead of re-creating one name:
> unit `cap_2m`, `cap_8m`, `cap_32m`, `noflush_8m`, `ctl`, `bl_8m`. (3) **W = max(4·L, L + 24 MiB)** (2 → 26, 8 → 32,
> 32 → 128 MiB): at about one 1 MiB batch per second (Put + flush + 0.5 s sleep) and up to ~5 s of lag, the filed W = 8 MiB at
> L = 2 MiB could end just as the rejection arrives; reaching W now means "not capped". (4) **`testNoFlush`:** after the 32
> unflushed batches and the explicit `admin.flush(tn)`, keep writing batches (no flush) until the first rejection or 20
> batches, then flush, wait 5 s and take the final readings (the filed "4 more batches" ≈ 2.4 s is shorter than the lag, so it
> could show no rejection at all). (5) After every flush the test lists the table's HFiles on the MiniDFS and prints their total
> (`BATCH` line), so the flushed bytes at the first rejection are observed, not inferred.
"""

A["usage); bulk load each with `BulkLoadHFiles.create(conf).bulkLoad(tn, dir)`.\n"] = """
> **A3 (2026-12-08, stage-4 audit; bulk-load sub-test, before any reading).** The filed B (≈ 10 MiB) is larger than L = 8 MiB by
> itself, so its rejection would not show the `limit - usage` term, and B loaded right after A could be checked against a
> RegionServer snapshot that still says usage 0. Replaced by: **A** = 80 cells × 64 KiB (≈ 5.25 MB) loaded first; then wait
> (≤ 30 s) until the RegionServer snapshot (`copyQuotaSnapshots().get(tn)`) has `usage ≥ len(A)`; then **B** = 80 cells
> (≈ 5.25 MB; B ≤ L, but B > L − usage ≈ 3.1 MB) must be rejected; then **C** = 32 cells (≈ 2.1 MB ≤ L − usage) must be
> accepted (the disallow is the arithmetic, not "everything after A"). The HFiles are written by the test with
> `HFile.getWriterFactoryNoCache(conf)` (64 KiB block, no compression, `Random(42)` values, `BULKLOAD_TIME_KEY` file info,
> as `HFileTestUtil` does), because `HFileTestUtil.createHFile` does not give a chosen byte size. Table `bl_8m`, same
> descriptor as A2.
"""

A["- Not directly observable: the RS-side enforcement state between refreshes (inferred from\n  rejections); the exact lag split per chore.\n"] = """
> **A4 (2026-12-08, stage-4 audit; retained copies and noise, counted before the freeze).** Every byte source of the observed
> quantities, traced in the pinned source: (a) the operand `sum` = Σ `StoreFileReader.length()` of the region's HFiles
> (`StoreUtils.java:191-194`), i.e. exactly the HFile file lengths: the 16 cells of a batch (key 9 + 1 + 1 + 8 + 1 + 4 B
> lengths, 2 B tags length, mvcc vlong, value 65,536 B), one 33 B block header and 4 B checksum per 16 KiB per data block, the
> block index, the ROW bloom chunk, file info and trailer — about 0.3 % over the value bytes; (b) a flush adds its output size
> at once (`HRegion.java:3024-3029`) and the FS chore resets the absolute value every period (`FileSystemUtilizationChore.java:
> 124`): a chore that reads the new file between the flush commit and the increment counts it twice until its next run (≤ 1 s
> here), so a single poll can be high by one flush; the final readings are taken ≥ 5 s after the last flush; (c) the table
> directory on the MiniDFS also holds `.tabledesc` and `.regioninfo` (< 2 KB, in `getContentSummary` but not in `sum`);
> (d) memstore and WAL bytes are not in `sum` until flushed; every accepted batch is flushed before the final reading;
> (e) nothing is archived (compactions disabled, no snapshots). Allowances therefore: HFile bytes vs accepted value bytes
> ×[1, 1.03]; reported usage vs HFile bytes ±1 %; contentSummary vs HFile bytes [0, +1 %]; no allowance on counts. No heap
> quantity is banded, so no JVM warm-up arm is needed (the order-7 lesson concerns heap baselines).
"""

A["- Bulk load: A (6 MiB ≤ 8 MiB − 0) accepted; then B (10 MiB > 8 MiB − ~6 MiB) rejected with\n  `SpaceLimitingException` \"… exceed the limits of a space quota\", table HFile bytes unchanged by B.\n"] = """
> **A5 (2026-12-08, stage-4 audit; frozen bands and verdict words, before any reading).** B2f stated exactly. Per
> L ∈ {2, 8, 32} MiB: **U1** a batch is rejected with `SpaceLimitingException` ("Puts are disallowed due to a space quota")
> before W; **U2** `L < usage_final ≤ L + 10 MiB` (Master snapshot after the final flush + 5 s); **U3** |usage_final − HFile
> bytes| ≤ 1 % and contentSummary length ∈ [HFile bytes, 1.01 × HFile bytes]; **U4** accepted value bytes ≤ HFile bytes_final ≤
> 1.03 × accepted value bytes; **U5** no rejection while flushed usage ≤ L: the HFile bytes printed after the last accepted batch
> are > L, and every poll with `inViolation = true` has `usage > limit`; **U6** all 3 post-violation single Puts rejected;
> **U7** the overshoots `usage_final − L` differ pairwise by ≤ 5 MiB ("similar within ±5 MiB"); **U8** a poll shows
> `getLimit() == L` before the writer starts. `testNoFlush`: **N1** none of the 32 unflushed batches is rejected and every poll
> before the flush shows usage < 1 MiB; **N2** the largest poll after the flush is in [32 MiB, 1.03 × 32 MiB + 1 MiB per batch
> accepted after the flush]; **N3** a rejection within the 20 post-flush batches; **N4** final HFile bytes ≥ 32 MiB = 4·L.
> Control: **C1** all 32 batches accepted; **C2** HFile bytes_final ∈ [32 MiB, 1.03 × 32 MiB]. Bulk load (A3): **BL1** A
> accepted; **BL2** B rejected with `SpaceLimitingException` / "exceed the limits of a space quota" and HFile bytes unchanged
> by it; **BL3** C accepted. **Recorded, not banded** (the claim does not need them; order-3 lesson): the delay from the first
> poll with usage > L to the first rejection (expected ≤ 5 s) and the flush-to-rejection delay in `testNoFlush`.
"""

A["| Bulk load B accepted | Secondary check at `DefaultViolationPolicyEnforcement.java:72` not effective |\n"] = """
> **A5 (cont., 2026-12-08; verdict words for B2g).** **Confirmed — caps**: U1–U8 for all three L, N1–N4, C1–C2 and BL1–BL3
> (row 1). **Confirmed — caps only on some paths (bypass)**: as row 1 but BL2 fails (B loaded past `limit − usage`; B1's
> writer claim held, bulk load bypasses it). **Refuted — does not cap**: row 2 (U1 fails with usage ≫ L) or row 3 (an
> overshoot ≥ 2·L, or U7 fails with the overshoot rising with L) while C1 holds. **Partial** (does not settle): rows 4–6 (the
> mechanism differs from the trace: U5, U3 beyond 5 %, N1) or any other U/N/C/BL band missed. **Invalid**: row 7 (C1 fails).
> **Not confirmed**: row 8 (U8 fails) or the test cannot run.
"""

A["**B3a. Environment and build.** One Linux host, JDK 8, Maven ≥ 3.5. Build in the local copy:\n"] = None

A["(`hbase.wal.dir` defaults under `hbase.rootdir`, so it is on `$RUN` too.) All changes need a\nrestart; the quota itself is set online.\n"] = f"""
> **A6 (2026-12-08, stage-4 audit; runbook only).** **No build**: the node's built distribution is copied,
> `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $RUN/hbase-2.6.7` with `RUN` = `{B}/cluster` (never `mvn install` or
> `assembly` from a case copy; `environment.md` §3–4). `HBASE_CONF_DIR=$RUN/conf` (copy of the shipped `conf/`, with the
> hbase-site.xml above, `$RUN` expanded) and `HBASE_HEAPSIZE=2G`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` exported in `$RUN/conf/hbase-env.sh`;
> `JAVA_HOME` = JDK 8; `hadoop` off `PATH`; **`ulimit -n 65536`** in the shell that starts the daemon (soft limit 1024 on the
> node, hard 1048576): at L = 1 GiB the region holds ≈ 270 HFiles, each with a data stream and, on the checksummed local
> file system, a `.crc` stream, next to ≈ 270 jars. `log4j2.properties` adds `org.apache.hadoop.hbase.quotas` at DEBUG and
> `QuotaObserverChore` at TRACE (the Master's per-chore region sizes and the `moved into violation` decision); the
> layout's `%.1000m` message cut is widened to `%.8000m` so the region-size line is never cut. Standalone
> `start-hbase.sh` starts only the master JVM (no ssh); after `stop-hbase.sh` the script waits for the JVM pid itself.
> Distinct tables per run (A2): `qcap_64m`, `qcap_256m`, `qcap_1g`, `qctl`, `qtime_256m`, each created with
> `SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'`; after its final readings each table is
> unquota'd, disabled and dropped (frees its file descriptors). The writer runs as `hbase shell -n $RUN/w.rb < /dev/null`
> (stdin closed so the shell exits after the script). Script: `harness/cluster-run.sh`, `w.rb` as filed.
"""

A["- Not directly observable: per-chore lag; RS memstore contents of the table (inferable from\n  `/jmx` `Hadoop:service=HBase,name=RegionServer,sub=Regions` memstore size if needed).\n"] = """
> **A7 (2026-12-08, stage-4 audit; instruments and retained copies).** `hbase.rootdir` is `file://`, i.e. Hadoop's checksummed
> `LocalFileSystem`, which writes a sidecar `.<file>.crc` (8 B header + 4 B per 512 B ≈ 0.78 %) next to every file. **H** is
> therefore the HFile bytes only: `find $RUN/hbase/data/default/<t> -path '*/f/*' -type f ! -name '*.crc'`; the `.crc` bytes
> are sampled separately. `du -sb` of the table dir counts the HFiles, their `.crc` sidecars, `.tabledesc`/`.regioninfo` and
> directory entries (4 KiB each), so du ∈ [H, 1.01 H] for H ≥ 64 MiB (0.78 % + < 0.1 %). The operand is exactly H once the
> last flush is reported (A4 (a), (b)). Sampler every 5 s to `$RUN/out/du-<t>.csv`: time, H, crc bytes, `du -sb` of the table
> dir, of `WALs`, `oldWALs`, `archive`, `df -B1`, and the Master JMX `tableSpaceQuotaOverview` tag. The decision is observed
> in the Master log (TRACE `Processing <t> with current=…, target=…`, DEBUG `moved into violation`).
"""

A["5. Timing run: `stop-hbase.sh`, remove the eight chore properties, `start-hbase.sh`, repeat step 3\n   for `L = 256M` only with `MAXMB=1024`.\n"] = """
> **A6 (cont., 2026-12-08; waits).** The step-3 wait for `list_quota_snapshots` to show the table is ≤ 60 s with 5 s chores
> (FS chore 10 s + report 5 s + observer 5 s + refresher 5 s, plus a shell start per check) and **≤ 600 s in the timing run**:
> the Master ignores a table until its region has a size report (`QuotaObserverChore.java:703-728`), and a new region gets one
> only from the FS chore (default delay 60 s, period 300 s) or a flush, then 60 s each for report, observer and refresher.
> If the wait times out the writer still runs (its first flush creates the report) and the timeout is recorded.
"""

A["- WAL and archive directories grow independently of the quota (not counted).\n"] = """
> **A7 (cont., 2026-12-08; frozen bands and verdict words, before any reading).** 5 s chores, per L ∈ {64, 256, 1024} MiB:
> **K1** the writer prints `REJECTED` with "Puts are disallowed due to a space quota" before MAXMB; **K2** `L < H ≤ L + 48 MiB`
> (H after the 60 s wait); **K3** du of the table dir ∈ [H, 1.01 H]; **K4** JMX and `list_quota_snapshots` usage within 2 % of H;
> **K5** the post-run shell Put fails with "Puts are disallowed due to a space quota"; **K6** the Master's `moved into violation`
> for the table follows a chore whose summed region sizes for it are > L, and no such line appears while the sum is ≤ L.
> The K2 band (overshoot ≤ 48 MiB at every L) is the "overshoot roughly the same" test: a proportional overshoot would exceed
> 0.1 · L ≈ 102 MiB at 1 GiB; no separate spread band. Control: **KC1** `DONE accepted_mb=768`, no `REJECTED`; **KC2**
> H ∈ [768 MiB, 1.03 × 768 MiB]. Timing run (default chores, L = 256 MiB): **KT1** `REJECTED` before MAXMB; **KT2** H − L >
> the 5-s run's H − L at 256 MiB; **KT3** H ≤ L + 400 MiB; **KT4** post-run Put fails as K5. **Recorded, not banded:** WAL,
> oldWALs and archive sizes, the expected 100–360 MiB default-period overshoot, rejection times.
> **Verdict words for B3g.** **Confirmed — caps**: K1–K6 for all three L, KC1–KC2, KT1–KT4 (row 1). **Refuted — does not cap**:
> row 2 (no rejection, H ≈ MAXMB) or row 3 (H − L ≥ 0.1·L at 1 GiB and rising with L) while KC1 holds. **Partial** (does not
> settle): rows 4–6 (K6, K3 beyond 5 %, KT2) or any other band missed. **Not confirmed**: row 7 (control stops early, or the
> quota never appears and no rejection happens), or the tier cannot run.
"""

out = t
for anchor, block in A.items():
    if anchor not in out:
        sys.exit("anchor not found: " + anchor[:80])
    if out.count(anchor) != 1:
        sys.exit("anchor not unique: " + anchor[:80])
    if block is None:
        continue
    out = out.replace(anchor, anchor + block, 1)
open(P, "w").write(out)
print("amended", P)
