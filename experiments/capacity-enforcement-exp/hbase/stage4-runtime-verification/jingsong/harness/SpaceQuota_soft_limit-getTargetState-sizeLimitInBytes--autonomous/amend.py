import sys
p = sys.argv[1]
s = open(p).read()
A1 = """> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc82`; run folder `$B` =
> `/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1`. Source: `copy-source.sh pc82:$B/src`
> (the repository's `systems/hbase/source/`, `rel/2.6.7`). **No `mvn install`** (it would overwrite the node's shared `~/.m2`
> 2.6.7 artifacts, which the node build already installed; environment.md §3): the test file is copied into
> `$B/src/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas/` and runs from the copy. The class stays
> `@Tag(LargeTests.TAG)` as filed, but the default profile runs only the Small and Medium groups (`pom.xml:718-719,1685`), so the
> filed command would skip it. Run command: `mvn -B -pl hbase-server test -PrunLargeTests -Dtest=TestSpaceQuotaCapS4
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.timeout=2400` (Maven online, JDK 8, fork heap `-Xmx2200m` from
> `hbase-surefire.argLine`, `pom.xml:728,739`). `HBaseJupiterExtension` limits a LargeTests class to 13 min and a MediumTests
> class to 6 min (`HBaseJupiterExtension.java:85-87`); the five methods need about 8 min. Step 0 is
> `mvn -B -pl hbase-server test -Dtest='TestTableQuotaViolationStore#testTargetViolationState' -Dhadoop.profile=3.0
> -DfailIfNoTests=false` (a SmallTests class, default profile). Results are read from the surefire counts and the printed lines
> (`unit-lines.txt`, `harness/analyze.py`), never from Maven's exit code; the test asserts only set-up. Methods run in the
> filed order sync2MiB, sync8MiB, sync32MiB, free8MiB, noQuota (`@Order`). **The optional B2e step 4** (free8MiB again with
> 3000 ms chores) **is not run**: it is optional, needs a second mini cluster, and at ~1.3 s per batch a 1 s-vs-3 s lag
> difference is a few batches and quantised by batch, so it cannot separate cleanly; the lag dependence is tested by the cluster
> tier's 5 s vs 60 s profiles (B3b). B2g's row "overshoot not larger with 3 s periods" is therefore not evaluated. Scripts:
> `harness/unit-run.sh`, `harness/TestSpaceQuotaCapS4.java`.

"""
A2 = """> **A2 (2026-12-08, stage-4 audit; workload, before any reading).** (1) Every table of both tiers is created with family `f`,
> `COMPRESSION => NONE`, `DATA_BLOCK_ENCODING => NONE`, **compactions disabled** and **`DisabledRegionSplitPolicy`**, instead of
> `TEST_UTIL.createTable(tn, Bytes.toBytes("f"))` / `create 'qt<L>', 'f'`. Why: B2h assumes one region and no split ("10 GB max
> file size"), but under the default `SteppingSplitPolicy` a table's only region splits at 2 × flush size = 256 MiB (the cluster
> runs at 512 MiB and the ~655 MB control pass it); the daughters hold reference files that `getHFilesSize` does not count
> (`HStore.java:1856-1859`) and the split parent is skipped (`FileSystemUtilizationChore.java:113-117`), which would reset the
> operand mid-run. With compactions enabled, ≥ 3 store files trigger minor compactions that rewrite the batch files (`.tmp`
> output, inputs moved to `archive/`) and change the operand by (new − old) (`HStore.java:1286-1321`), so `b` per batch would not
> be measurable; B2h's intent that only flushes change the size is kept by disabling them. Neither change touches the check or
> the definition of its operand. (2) Rows and values as filed (`%012d`, 102,400 `Random(42)` bytes; one RNG per test method).
> (3) The sync wait is `TEST_UTIL.waitFor(30000, 200, false, …)` (no exception on a timeout; the waited ms, or −1, is printed per
> row as `syncWaitMs`), and the synced row's snapshot is read right after the wait, before the 3 s sleep. (4) The FS walk skips
> `.tmp` and `*.crc` names under `<region>/f/` (the MiniDFS writes no `.crc` files).

"""
A3 = """> **A3 (2026-12-08, stage-4 audit; retained copies, frozen bands and verdict words, before any reading).** *Every byte source of
> the observed quantities* (pinned source): the operand `sum` = Σ `StoreFileReader.length()` of the region's HFiles
> (`StoreUtils.java:191-194`), i.e. exactly the HFile lengths, plus snapshot sizes (0: no snapshot is taken). One flushed batch
> file holds 10 cells of 102,400 B value plus ~40 B of key, lengths, tags length and mvcc each; one data block per cell (a cell is
> larger than the 64 KiB block) with a 33 B header and a 4 B checksum per 16 KiB; the root data index, a ROW bloom chunk (≥ 1 KiB
> after folding), file info and the 4,096 B v3 trailer (`FixedFileTrailer.java:159`). So b ≈ 1,031,000 B, and the band is
> b ∈ [1,024,000, 1,048,576): an allowance of 24.5 KB over the value bytes, ≈ 2.7 × the estimated ~9 KB overhead. A flush raises
> the RS size store by the file size at once (`HRegion.java:3022-3030`); the FS chore (1 s here) resets it to the absolute value
> (`FileSystemUtilizationChore.java:124`), so a chore that reads the new file between the commit and the increment counts it twice
> until its next run (≤ 1 s): the sync wait therefore waits for equality, and the final readings are taken ≥ 5 s after the last
> flush. Not in `sum` and not in the measured bytes: the WAL copy of every Put, the flush's `.tmp` file (renamed at commit), the
> memstore (empty after each flush; a rejected batch never enters it), `archive/` (nothing is compacted). No heap quantity is
> banded, so no JVM warm-up arm is needed. Resolution: every byte reading is an exact integer (store sizes, MiniDFS `getLen`, the
> Master snapshot); times in ms.
> *Consequence of b ∈ [1,024,000, 1 MiB):* ⌊L/b⌋ + 1 = **3 / 9 / 33** accepted batches for L = 2 / 8 / 32 MiB for every b in the
> range (32 × 1,048,575 < 32 MiB and 33 × 1,024,000 > 32 MiB), which is B2f's table.
> *Frozen bands.* Sync arms (L = 2, 8, 32 MiB): **U1** exactly one batch is rejected; it is batch k + 1 (k = accepted batches),
> its `stringifyException` contains `NO_INSERTS` or `SpaceLimitingException`, and the synced row of batch k is the first with
> `usage > L`. **U2** L < U_final ≤ L + b_last (U_final = final `hfileBytes`; b_last = the last accepted batch's increment).
> **U3** `inViolation` == (`usage > L`) on every synced accepted row. **U4** `usage == hfileBytes` on every synced accepted row,
> with no sync-wait timeout. **U5** final FS-walk bytes == final `hfileBytes` within 0.1 % (both are file lengths; the allowance
> covers no known effect). **U6** k = 3 / 9 / 33. Free-running (L = 8 MiB): **F1** a batch before 48 is rejected with the quota
> text; **F2** L < U_final ≤ L + 6·b̄ (b̄ = U_final / k_free); **F3** U_final − L ≥ that of `sync8MiB`. No quota: **C1** all 48
> batches accepted, none rejected; **C2** final `hfileBytes` ≥ 48 × 1,024,000 B (every accepted value byte on disk, above every L)
> and FS walk == `hfileBytes` within 0.1 %. Step 0: **S0** surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` for
> `TestTableQuotaViolationStore`. **Recorded only** (the claim does not need them): per-batch b, sync wait times, the free run's
> usage/inViolation per row, U_final/L (implied by U2 and U6).
> *Verdict words for B2g.* **Confirmed — caps**: S0, U1–U6 for all three L, F1–F3, C1–C2 (rows 1–3). **Refuted — does not cap**:
> with C1 holding, a sync arm reaches 48 batches without a rejection although its rows show `usage > L` (row 4, or row 5 with no
> enforcement), or k is the same for all three L (U_final does not move with L). **Partial** (does not settle; the cap acts but
> the mechanism or the bound differs from the trace): a rejection, but U2 or F2 missed (the cap is less bounded than stated);
> U3 failed with enforcement (row 5); U4 or U5 failed (row 6); a rejection while `usage ≤ L` or without the quota text (row 8);
> S0 failed; or any other band missed. **Invalid**: C1 fails (the workload stops by itself). **Not confirmed**: the class cannot
> run.

"""
A4 = """> **A4 (2026-12-08, stage-4 audit; runbook only, B3f/B3g unchanged by it).** **No build** (B3a's `mvn clean install` and
> `assembly` would overwrite the node's shared `~/.m2` artifacts): the node's built distribution is copied,
> `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $B/cluster/hbase-2.6.7` (= `$HB`; environment.md §3–4). `$RUN` = `$B/cluster/run`
> (`$B/cluster/instcheck` for the pre-freeze check). `HBASE_CONF_DIR=$RUN/conf`: a copy of the shipped `conf/` whose
> `hbase-site.xml` holds exactly B3a's properties for the profile, rewritten at every start; `hbase-env.sh` gets B3a's three
> exports; `JAVA_HOME` = JDK 8; `hadoop` off `PATH`; `ulimit -n 65536` in the starting shell (the node's soft limit is 1024; the
> control holds ~160 HFiles next to ~270 jars). `log4j2.properties`: `org.apache.hadoop.hbase.quotas` at DEBUG,
> `QuotaObserverChore` and `RegionServerSpaceQuotaManager` at TRACE (each chore's region sizes and target state, the decision, the
> RS enforcement), and the layout's `%.1000m` cut widened to `%.8000m`. Standalone `start-hbase.sh` starts the one master JVM;
> after `stop-hbase.sh` the script waits for the JVM pid itself (measure-lib `wait-exit`). Tables (A2 descriptor): `qt32m`,
> `qt128m`, `qt512m`, `qtnone`, `qt128d`. B3e step 3.3: 15 s after `set_quota`, one `list_quota_snapshots` (recorded). The
> writer runs as `TBL=… MAX_BATCHES=… PERIOD_S=4 $HB/bin/hbase shell -n $RUN/writer.rb < /dev/null`, `writer.rb` byte-identical
> to B3c; the shell echoes the script's source lines, so only printed lines matching `^<epoch>,<batch>,<bytes>,(ok|REJECTED)` are
> parsed. B3d's sampler runs every 2 s (data bytes exactly as filed; secondary: all table files including `.crc`/`.tmp`,
> `archive/`, `WALs`, `oldWALs`, `df`) and reads the Master JMX quota tag in the same loop; that JMX read replaces the 5 s
> `list_quota_snapshots` sampler (B3d's named alternative; one shell start takes several seconds). The JMX attribute is
> `tag.tableSpaceQuotaOverview`, value `[{table=<t>, usage=<n>, limit=<m>}]` (a metrics2 tag, not JSON). B3e step 3.6: after the
> writer exits, sampling continues 60 s (**150 s in the default-profile run**: the last report reaches the Master after up to one
> report and one observer period, 120 s, plus the 10 s JMX cache), then `flush`, then the final reading (data bytes, JMX,
> `list_quota_snapshots`). B3e step 5.2: the default profile omits the six period/delay properties (60 s periods; delays 30 s
> report, 15 s observer, 15 s refresher). Script: `harness/cluster-run.sh`. B4 cleanup: after the copies, the run folders' `root`,
> `tmp`, `zk`, the distribution copy and the source copy are deleted; logs, conf and small readings stay.

"""
A5 = """> **A5 (2026-12-08, stage-4 audit; retained copies, frozen bands and verdict words, before any reading).** *Byte sources:* the
> data bytes H (HFiles under `<table>/<region>/f/` without `.tmp`/`.crc`, B3d) are exactly `sum` once the last flush is reported
> (A3). One cluster batch file: 40 cells × ~102,440 B plus ~13 KB (40 block headers and checksums, index, bloom, file info, the
> 4 KiB trailer) ≈ 4.11 MB, so b ∈ [4,096,000, 4 MiB). Outside H and outside `sum`: WALs/oldWALs (every Put once more), `.crc`
> sidecars if the local file system writes them, the flush's `.tmp` file, the memstore (empty after each flush), `archive/` (no
> compactions), other tables. With the FS chore at its default 300 s, a FS-chore run that reads a just-committed file before the
> flush's increment would count it twice until its next run; that can only move the decision one batch earlier, and it is not
> allowed for (it would show as a K2 lower-bound or K4 failure). JMX values are cached up to 10 s; after the 60 s (150 s) quiet
> wait the reading is current. Resolution: bytes exact; writer times ms (epoch); Master log ms (UTC: node and JVM zone `Etc/UTC`).
> *Frozen bands, fast profile, L ∈ {32 MiB, 128 MiB, 512 MiB} (33,554,432 / 134,217,728 / 536,870,912 B):* **K1** the writer
> prints a `REJECTED` line containing `NO_INSERTS` or `SpaceLimitingException` before batch 200. **K2** L < U_final ≤ L +
> 25,000,000 B (U_final = final data bytes after the wait and the flush; B3f's 58 / 160 / 562 MB); this common bound is the test
> of "the overshoot is about the same and does not scale with L" (a proportional overshoot of 5 % would exceed it at 512 MiB).
> **K3** final Master JMX usage within 1 % of U_final. **K4** every `QuotaObserverChore` decision for the table follows the traced
> check: for each `Processing <t> with current=…, target=…` line, target `inViolation=true` iff the table's region sum in the
> preceding `Using N region space use reports` line is > L (no report = 0), and at least one in-violation chore exists (B3g rows
> 1 and 5). **K5** every `ok` line's time ≤ the first `<t> moved into violation` time + 2 refresher periods (10 s) + 2 s (the
> `ok` is printed after the put and its flush) (B3g row 4). *Control (`qtnone`, 160 batches):* **KC1** 160 `ok` lines and no
> `REJECTED`; **KC2** U_final ≥ 160 × 4,096,000 = 655,360,000 B. *Default profile, L = 128 MiB (`qt128d`):* **KD1** as K1;
> **KD2** L < U_final ≤ 345,000,000 B (B3f); **KD3** U_final − L > 2 × (U_final − L) of `qt128m` (B3f "clearly larger" and B3g
> "≫", made numeric); **KD4** as K4 on the default-profile Master log; **KD5** as K5 with 60 s refresher periods (decision +
> 122 s). **Recorded only:** the last accepted batch (B3f's "about batch 9–14 / 33–38 / 129–134"), the time from the first
> sample with data bytes > L to the Master decision (B3f's "≤ 10 s"), every `list_quota_snapshots` output, the default run's JMX
> usage, the RS enforcement time, WAL/oldWALs/archive/`.crc` sizes, `df`.
> *Verdict words for B3g.* **Confirmed — caps**: K1–K5 for all three L, KC1–KC2, KD1–KD5 (rows 1–3). **Refuted — does not
> cap**: with KC1 holding, no rejection and the writer reaches 200 batches with the Master in violation, or K5/KD5 failed with
> batches still accepted more than 2 refresher periods after the decision (row 4), or U_final does not move with L.
> **Partial** (does not settle): a rejection but U_final above the K2/KD2 bound (row 6: binds more loosely than predicted); K3
> missed (row 7 when > 5 %); K4/KD4 missed while Puts are refused (row 5); KD3 missed (overshoot not lag-driven); or any other band
> missed. **Invalid**: KC1 fails (row 8: the control stops early). **Not confirmed**: the tier cannot run.

"""
def ins(s, anchor, text):
    i = s.index(anchor)
    return s[:i] + text + s[i:]
s = ins(s, "**B2b. Knobs.**", A1)
s = ins(s, "**B2d. Observables and instruments.**", A2)
s = ins(s, "**B2h. Controls.**", A3)
s = ins(s, "**B3d. Observables and instruments.**", A4)
s = ins(s, "**B3h. Controls.**", A5)
open(p, 'w').write(s)
