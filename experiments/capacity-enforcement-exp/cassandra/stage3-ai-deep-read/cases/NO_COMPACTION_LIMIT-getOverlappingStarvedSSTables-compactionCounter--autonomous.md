# NO_COMPACTION_LIMIT — verification solution  <!-- file: cases/NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | the given line (unit kind: capacity-set), **linked**: [`LeveledManifest.java:69`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/compaction/LeveledManifest.java#L69) (`private static final int NO_COMPACTION_LIMIT = 25;`); the check that reads it is [`LeveledManifest.java:359`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/compaction/LeveledManifest.java#L359) |
| Pinned source | `cassandra-5.0.9` |
| Session / date | Claude Opus 5.5 (`claude-opus-5-5`), Claude Code 2.1.330, 2026-11-24 |
| Estimate | `negative`. `NO_COMPACTION_LIMIT` counts LCS compaction rounds, not bytes. Once a level's round counter goes past it, the next compaction into a lower level takes one extra sstable from the highest non-empty level. It sets when stranded top-level data starts to be rewritten. It does not limit how much memory or disk the node uses. |
| Ground | The check compares `compactionCounter[i]` (a number of `getCompactionCandidates()` rounds that did not target level `i`) with 25. No byte, row or object count is compared against the limit ([`LeveledManifest.java:359`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/compaction/LeveledManifest.java#L359)). When the check passes, it adds **at most one** sstable to a compaction (`return withStarvedCandidate` at `LeveledManifest.java:384-385`), whatever the limit's value. The only resource it holds is `int[9]` (`LeveledManifest.java:90`). Its effect on disk goes through a side path: it starts reclaiming shadowed data in starved top-level sstables. The amount reclaimed depends on the workload (the stranded bytes), not on the value 25. With enough rounds, every finite value reaches the same disk usage. |

## A. Constraint trace

**A1. The constraint.** `NO_COMPACTION_LIMIT`, a Java **constant** (`private static final int`), declared at
[`LeveledManifest.java:69`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/compaction/LeveledManifest.java#L69).
- Unit: compaction rounds, i.e. calls to `LeveledManifest.getCompactionCandidates()` that reach the higher-level branch (`LeveledManifest.java:274-281`).
- Default: 25. It is a literal, not derived from anything, and is documented only by the javadoc at `LeveledManifest.java:64-68` ("If we go this many rounds without compacting in the highest level, we start bringing in sstables from that level into lower level compactions").
- How it can be set: **not settable**. There is no yaml key, `-D` property, JMX attribute or table option. It is a compile-time constant, so `javac` inlines it into `LeveledManifest.class` and reflection cannot change it. The only way to change it is to edit line 69 and recompile `LeveledManifest` (a rebuild and a restart).
- Related per-table options that are settable and decide when this code runs: `sstable_size_in_mb` (default 160, `LeveledCompactionStrategy.java:67`), `fanout_size` (default 10) and `single_sstable_uplevel` (`LeveledCompactionStrategy.java:52-55`).

**A2. What it caps.** Nominally nothing in bytes. The quantity compared is `compactionCounter[i]` (`LeveledManifest.java:78`, allocated as `new int[MAX_LEVEL_COUNT]` = 9 at `LeveledManifest.java:90`, `LeveledGenerations.java:57`). It counts how many higher-level compaction-candidate rounds have passed since level `i` was last a compaction target. The resource it can affect indirectly is **disk**: how long fully shadowed or overwritten data in the highest non-empty level ("starved" sstables) stays on disk before it is merged away. There is no heap or off-heap effect beyond the 9-int array.

**A3. Mechanism.**
1. `LeveledCompactionStrategy.getNextBackgroundTask` calls `manifest.getCompactionCandidates()` (`LeveledCompactionStrategy.java:137`).
2. `getCompactionCandidates()` scores each level `i` from the top down: `remainingBytes / maxBytesForLevel(i)` (`LeveledManifest.java:245-258`; `maxBytesForLevel` = `fanout^i × sstable_size`, `LeveledManifest.java:185-193`). For the first level with score > 1.001 (not the maximum level, not pre-empted by STCS in L0), it picks `getCandidatesFor(i)` (`LeveledManifest.java:274`) and the target `nextLevel = getNextLevel(candidates)` (`LeveledManifest.java:277`, usually `i+1`, `LeveledManifest.java:684`). It then calls `getOverlappingStarvedSSTables(nextLevel, candidates)` (`LeveledManifest.java:278`).
   - This is the **only** caller. L0→L1 compactions (`LeveledManifest.java:293-301`), STCS-in-L0 (`LeveledManifest.java:304-317`) and bootstrap STCS (`LeveledManifest.java:203-211`) do not advance the counters.
3. In `getOverlappingStarvedSSTables`:
   - Every level 1..8 counter is incremented, and the target level's counter is reset to 0 (`LeveledManifest.java:346-348`).
   - It then finds the **highest non-empty level** `i` (`LeveledManifest.java:355-357`) and applies the check
     [`LeveledManifest.java:359`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/compaction/LeveledManifest.java#L359): `if (compactionCounter[i] > NO_COMPACTION_LIMIT)`.
4. Outcome **true** (the 26th or later round in which level `i` was not the target):
   - It computes the token span [min first, max last] of the candidates (`LeveledManifest.java:365-373`). If the candidates span a single partition, it returns them unchanged (`LeveledManifest.java:374-375`).
   - Otherwise it scans level `i` for the first sstable whose range is fully contained in that span and is not compacting (`LeveledManifest.java:376-381`). It adds **that one sstable** to the candidate set, logs `INFO "Adding high-level (L{}) {} to candidates"` and returns (`LeveledManifest.java:383-385`).
   - The compaction then writes the merged output into `nextLevel`, which is lower than `i`. Stranded top-level data is moved down and merged with newer versions, so shadowed cells and tombstones can be purged.
   - The counter for `i` is **not** reset by this step. It resets only when `i` itself is a target (`LeveledManifest.java:348`), so every later round keeps adding one sstable while level `i` is non-empty.
5. Outcome **false**: candidates are returned unchanged (`LeveledManifest.java:389`).
6. Bypasses and overshoot:
   - The counter is in-memory only. It resets to 0 at node restart and whenever the strategy is rebuilt, including an `ALTER TABLE ... WITH compaction` (`CompactionStrategyManager.java:478-515` → `setStrategy`, which builds a new manifest at `LeveledManifest.java:81-91`).
   - Rounds are counted per candidate *selection*. If `tryModify` fails and the strategy loops (`LeveledCompactionStrategy.java:158-179`), the counter can advance without a compaction running.
   - If no top-level sstable fits inside the candidate span, nothing is added, even past the limit.
   - The maximum level (L8) is never compacted from (`LeveledManifest.java:262-267`).
   - The size added per round is one sstable. That is ≤ `sstable_size_in_mb` when the sstable was written at the current size, but it can be larger if the table's sstable size was lowered after the data was written.

**A4. Other consumers.** Other things that govern the same disk outside this constant:
- `maxBytesForLevel` (level byte targets via `sstable_size_in_mb`, `fanout_size`), which decides whether rounds happen at all.
- STCS in L0 when L0 has more than `MAX_COMPACTING_L0` = 32 sstables (`LeveledManifest.java:62`, `306`; disabled by `-Dcassandra.disable_stcs_in_l0`).
- `max_threshold` capping L0 candidate count (`LeveledManifest.java:552-556`).
- Tombstone compactions (`LeveledCompactionStrategy.java:140-150`), `gc_grace_seconds`, major compaction (`getMaximalTask`, `LeveledCompactionStrategy.java:182-192`).
- Memtable flushes and commit log, compaction write amplification (temporary output before the originals are deleted), snapshots.

**A5. Evidence beyond the source.**
- `CHANGES.txt:4607` "Make sure high level sstables get compacted (CASSANDRA-7414)", which introduced this mechanism. https://issues.apache.org/jira/browse/CASSANDRA-7414
- `doc/modules/cassandra/pages/managing/operating/compaction/lcs.adoc:37-43` "Starved sstables": "If these starved SSTables are not resolved within a defined number of compaction rounds, they will be included in other compactions. This situation generally occurs if a user lowers the `sstable_size` setting."
- Existing tests: `test/unit/org/apache/cassandra/db/compaction/LeveledCompactionStrategyTest.java:884-910` shows how a `LeveledManifest` is driven directly with `MockSchema` sstables. No existing test exercises the starvation path.

## B. Verification solution

**B1. Claim under test.** `NO_COMPACTION_LIMIT` does not cap memory or disk:
- Changing its value changes only *which round* first adds a starved top-level sstable to a compaction. It does not change *how many bytes* are added: exactly one sstable, of that sstable's own size.
- Among finite values, the table's quiescent on-disk size after enough rounds does not depend on it. It is set by the workload, and moves only between "mechanism active" and "mechanism effectively off".

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 11 (`java -version` shows 11), Apache Ant ≥ 1.10.
- Copy the tree to local disk. Never build in the shared tree.
  ```
  export W=/mydata/ncl-unit        # any local disk with >= 10 GB free
  mkdir -p $W && rsync -a ~/cassandra-5.0.9/ $W/cassandra-5.0.9/
  cd $W/cassandra-5.0.9 && ant realclean && ant build-test
  ```
- The test source goes in the copy at `test/unit/org/apache/cassandra/db/compaction/NoCompactionLimitProbeTest.java`. It must be in the same package because the `LeveledManifest` constructor is package-private.
- JVM options: those of `ant testsome` (unchanged).
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM1, paths and build on this host. Node `ms0617` (Utah m400, aarch64). One local copy for both tiers, used in turn: `cp -a /mydata/s4/cassandra-base /mydata/jingsong-cass-s4/o235/cassandra` (the node's pre-built `cassandra-5.0.9` copy; `LeveledManifest.java` and `MockSchema.java` md5-identical to the repo's `systems/cassandra/source/`). `W=C=/mydata/jingsong-cass-s4/o235/cassandra`; no `ant realclean` (the copy is already built); `ant testsome` builds incrementally. The unit tier runs first and restores line 69 to 25 before the cluster tier.


**B2b. Knobs.**
1. **K1, `NO_COMPACTION_LIMIT` ∈ {5, 25 (stock), 100}.** Set by editing line 69 of the copy, e.g. `sed -i 's/NO_COMPACTION_LIMIT = 25;/NO_COMPACTION_LIMIT = 5;/' src/java/org/apache/cassandra/db/compaction/LeveledManifest.java`. `ant testsome` recompiles it. Confirm with `grep -n "NO_COMPACTION_LIMIT =" src/java/org/apache/cassandra/db/compaction/LeveledManifest.java`. The values are below, at and above the stock value, so the trigger round moves by a known amount.
2. **K2, starved sstable size `S3` ∈ {1 MiB, 4 MiB, 16 MiB}.** Set as a test parameter. This is the positive control: it shows the bytes added follow the sstable's size, not K1.
3. **K3, L1 total bytes ∈ {11 × 1.1 MiB = 12.1 MiB (over target), 9 × 1.1 MiB = 9.9 MiB (under target)}.** This is a control for the byte cap that does gate rounds (`maxBytesForLevel(1)` = 10 MiB with `sstable_size_in_mb=1`, fanout 10).

**B2c. Workload.**
- Manifest: `new LeveledManifest(cfs, 1 /*MB*/, 10 /*fanout*/, new SizeTieredCompactionStrategyOptions())` on `MockSchema.newCFS()`.
- L1: 11 sstables, each 1,153,433 bytes (1.1 MiB), with non-overlapping token ranges `[100k, 100k+50]` for k = 0..10. Built with `MockSchema.sstable(gen, size, false, first, last, 1, cfs)` (`MockSchema.java:163`). L1 total = 12,687,763 B > 1.001 × 10,485,760 = 10,496,246 B, so L1's score is > 1.001 on every call.
- L2: empty. `getCandidatesFor(1)` therefore returns the single L1 sstable `[0,50]` (`LeveledManifest.java:577-588`), and `getNextLevel` = 2.
- L3: one sstable of size `S3` with tokens `[10,40]`, which is inside the candidate span (0,50] (`Range.contains`, `Range.java:73-86`). L3 score = `S3` / 1000 MiB < 1, so L3 is never a source. L3 is the highest non-empty level.
- Call `getCompactionCandidates()` 200 times. Nothing is marked compacting and `lastCompactedSSTables` does not move, so every call returns the same L1 candidate. `compactionCounter[3]` rises by 1 per call (target level 2 is reset), so the limit is reached at call K1 and passed at call K1+1. 200 > 100+1, so every K1 value is passed.

> **Amendment 2026-12-02 (stage-4 run 1, runbook defect; §9a unchanged, unit tier restarted):** in `setUp()`, replace `DatabaseDescriptor.daemonInitialization();` with `SchemaLoader.prepareServer();` (import `org.apache.cassandra.SchemaLoader`), as `LeveledCompactionStrategyTest` does. As written, `MockSchema.newCFS()` fails with a `NullPointerException` in `AbstractCommitLogSegmentManager.getCurrentPosition` (`ColumnFamilyStore.<init>`, `ColumnFamilyStore.java:509`) because the commit log is not started.

> **Amendment 2026-12-02 (stage-4 run 1, runbook defect; §9a unchanged, unit tier restarted):** in the run copy, change `MockSchema.readerBounds(long)` (`test/unit/org/apache/cassandra/schema/MockSchema.java:345-348`) to give each bound a distinct key, `new BufferDecoratedKey(new Murmur3Partitioner.LongToken(generation), ByteBufferUtil.bytes(generation))`. As shipped, every mock sstable's first and last key are `EMPTY_BYTE_BUFFER`; `DecoratedKey.equals` compares key bytes only (`DecoratedKey.java:68-77`), so the single-partition guard `min.equals(max)` (`LeveledManifest.java:374`) is true for any mock span and `getOverlappingStarvedSSTables` returns the candidates unchanged before the containment scan. Seen in the second attempt: `hasL3` false on all 600 `over` rows for N = 5, 25, 100 while counter3 = call index; a diagnostic (`NoCompactionLimitDiagTest`) showed L3 non-empty, counter3 past 25, span containing the L3 sstable, and it not compacting. Real sstables spanning more than one partition have distinct first and last keys, so this is a property of the mock, not of the mechanism. The unit tier runs in a second local copy (`/mydata/jingsong-cass-s4/o235/diag`) because the cluster tier was by then patching and building the first.

Test body (sketch, complete enough to type in):
```java
package org.apache.cassandra.db.compaction;
// imports: java.lang.reflect.Field, java.util.*, org.junit.*, org.apache.cassandra.config.DatabaseDescriptor,
// org.apache.cassandra.db.ColumnFamilyStore, org.apache.cassandra.io.sstable.format.SSTableReader,
// org.apache.cassandra.schema.MockSchema
public class NoCompactionLimitProbeTest {
  static final int MB = 1 << 20;
  @BeforeClass public static void setUp() { DatabaseDescriptor.daemonInitialization(); MockSchema.cleanup(); }
  static int[] counters(LeveledManifest lm) throws Exception {
    Field f = LeveledManifest.class.getDeclaredField("compactionCounter"); f.setAccessible(true); return (int[]) f.get(lm); }
  void run(String tag, int l1Count, int s3) throws Exception {
    ColumnFamilyStore cfs = MockSchema.newCFS();
    LeveledManifest lm = new LeveledManifest(cfs, 1, 10, new SizeTieredCompactionStrategyOptions());
    int gen = 1; List<SSTableReader> all = new ArrayList<>();
    for (int k = 0; k < l1Count; k++) all.add(MockSchema.sstable(gen++, (int)(1.1 * MB), false, 100L*k, 100L*k + 50, 1, cfs));
    SSTableReader l3 = MockSchema.sstable(gen++, s3, false, 10, 40, 3, cfs); all.add(l3);
    lm.addSSTables(all);
    for (int call = 1; call <= 200; call++) {
      LeveledManifest.CompactionCandidate c = lm.getCompactionCandidates();
      System.out.printf("PROBE,%s,%d,%d,%s,%d,%d,%d,%b%n", tag, s3, call, c == null ? "null" : String.valueOf(c.level),
        c == null ? 0 : c.sstables.size(), c == null ? 0 : SSTableReader.getTotalBytes(c.sstables),
        counters(lm)[3], c != null && c.sstables.contains(l3));
    }
  }
  @Test public void probe() throws Exception {
    for (int s3 : new int[]{ MB, 4*MB, 16*MB }) run("over", 11, s3);
    run("under", 9, MB);
  }
}
```

**B2d. Observables and instruments.**
- One `PROBE,...` line per call, giving: tag, `S3`, call index, candidate target level, candidate count, candidate bytes (`SSTableReader.getTotalBytes` = sum of `onDiskLength`, `SSTableReader.java:541-547`), `compactionCounter[3]` (via reflection), and whether the L3 sstable is in the candidate.
- Collect them with `grep '^PROBE' build/test/output/TEST-org.apache.cassandra.db.compaction.NoCompactionLimitProbeTest.xml` (or the matching `.log`/`-stdout` file under `build/test/`).
- Not observable here: real disk use. The candidate bytes are the bytes a compaction would read and rewrite, not live usage.

**B2e. Procedure.**
1. `cd $W/cassandra-5.0.9`, create the test file above.
2. For N in 5 25 100:
   - `sed -i -E "s/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = $N;/" src/java/org/apache/cassandra/db/compaction/LeveledManifest.java`
   - `grep -n "NO_COMPACTION_LIMIT =" src/java/org/apache/cassandra/db/compaction/LeveledManifest.java`
   - `ant testsome -Dtest.name=org.apache.cassandra.db.compaction.NoCompactionLimitProbeTest`
   - `grep -h '^PROBE' build/test/output/*NoCompactionLimitProbeTest* | sed "s/^/N=$N,/" > $W/probe-N$N.csv`
3. Restore: `sed -i -E 's/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = 25;/' ...`.
4. For each CSV, find the first call where `hasL3=true`, and the candidate bytes before and after it.
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM2, stale-class check. After each patch and build, confirm the compiled constant: `javap -constants -p -cp build/classes/main org.apache.cassandra.db.compaction.LeveledManifest | grep NO_COMPACTION_LIMIT` must print N (the constant is `private`, read only in `LeveledManifest`, so recompiling that class is enough).


**B2f. Predictions** (before any run).
- Tag `over`, any N, any S3:
  - Calls 1..N: level 2, 1 sstable, 1,153,433 B, `hasL3=false`, counter3 = call index.
  - Calls N+1..200: level 2, 2 sstables, 1,153,433 + S3 B, `hasL3=true`. Counter3 keeps rising; it is never reset.
  - First `hasL3=true` call: N=5 → 6, N=25 → 26, N=100 → 101.
  - Bytes added at the trigger, for S3 = 1/4/16 MiB: 1,048,576 / 4,194,304 / 16,777,216 B for **every** N. The added count is always exactly 1.
- Tag `under`: L1 is under its byte target and L0 is empty, so `getCompactionCandidates()` returns `null` for all 200 calls (`LeveledManifest.java:291-292`), and counter3 stays 0.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Trigger call = N+1 for each N; bytes added = S3 exactly for each N; count added = 1 | Claim confirmed: the limit changes timing, not size. |
| Bytes added or count added changes with N (e.g. more sstables added for small N, or bytes ∝ N) | Claim refuted: the limit bounds a byte quantity. |
| Bytes added tracks S3 (1/4/16 MiB) while staying flat across N | Positive control moved and K1 stayed flat. Claim confirmed. |
| Bytes added does **not** track S3 | Instrument or set-up broken (e.g. `onDiskLength` not honouring the size override). Not confirmed; fix before reading K1. |
| `hasL3` never true for any N | Limit never reached or containment failed (check token ranges). Not confirmed. |
| Trigger call ≠ N+1 | The patch did not take effect (check grep or a stale class) or the counter is advanced elsewhere. Investigate. |
| `under`: candidates non-null or counter3 > 0 | The level-byte gate does not work as traced. A3 step 2 is wrong. |

**B2h. Controls.**
- K2 (S3 sweep) shows that the measured operand moves with bytes.
- K3 (`under`) shows that the byte cap (`maxBytesForLevel`) decides whether rounds happen at all.
- Printing counter3 directly confirms the counted quantity is rounds.
- Re-grepping line 69 before each run rules out a stale build.
- Each `run` uses a fresh `MockSchema.newCFS()` and manifest, so no state carries over.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux node, JDK 11, Ant. Local disk with ≥ 20 GB free at `$C=/mydata/ncl-cluster`. Do not use shared storage.
  ```
  mkdir -p $C && rsync -a ~/cassandra-5.0.9/ $C/cassandra-5.0.9/ && cd $C/cassandra-5.0.9
  ant realclean && ant jar && ant stress-build
  ```
- `conf/cassandra.yaml` in the copy:
  - `data_file_directories: [$C/data]`, `commitlog_directory: $C/commitlog`, `hints_directory: $C/hints`, `saved_caches_directory: $C/saved_caches`, `cdc_raw_directory: $C/cdc` (write the expanded paths).
  - `listen_address`/`rpc_address: 127.0.0.1`, seeds `127.0.0.1`.
  - `concurrent_compactors: 1`, so rounds are serial and countable.
  - `compaction_throughput: 0MiB/s`, so compaction keeps up.
- `conf/cassandra-env.sh`: `MAX_HEAP_SIZE=2G`, `HEAP_NEWSIZE=400M`.
- `conf/logback.xml`: unchanged. `debug.log` has no threshold, and TRACE for one class is turned on at runtime.
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM1 (cluster): data, commit log, hints, saved caches, cdc under `/mydata/jingsong-cass-s4/o235/cluster/{data,commitlog,hints,saved_caches,cdc}`; arm folders `/mydata/jingsong-cass-s4/o235/cluster/arm-N/`. `ant jar` only (stress is already built in the copy). The node is started with `ulimit -n 100000` and, where `systemd-run --user --scope` works, inside a scope with `MemorySwapMax=0` (the node has 8 GiB swap).


**B3b. Knobs.**
- **K1, `NO_COMPACTION_LIMIT` ∈ {5, 25 (stock), 50, 1000000 ("effectively off")}.** For each arm: patch line 69 in `$C/cassandra-5.0.9` with the `sed` of B2e, `grep` to confirm, `ant jar` (incremental), then start the node on a **wiped** data dir. The 1000000 arm is the positive control for the mechanism itself.
- Fixed table options: `sstable_size_in_mb` 1 → 4 (ALTER between phases), `fanout_size` 10, `single_sstable_uplevel false` (every round is a real, logged compaction), compression off (bytes predictable).

**B3c. Workload.** This creates starvation the way the docs describe (an sstable-size change), with overwrites so stranded data is reclaimable.
1. Schema (cqlsh):
   ```
   CREATE KEYSPACE keyspace1 WITH replication = {'class':'SimpleStrategy','replication_factor':1};
   CREATE TABLE keyspace1.standard1 (key blob PRIMARY KEY, "C0" blob, "C1" blob, "C2" blob, "C3" blob, "C4" blob)
     WITH compression = {'enabled':'false'}
     AND compaction = {'class':'LeveledCompactionStrategy','sstable_size_in_mb':'1','fanout_size':'10','single_sstable_uplevel':'false'};
   ```
2. **Phase 1, fill L1..L3.**
   - `tools/bin/cassandra-stress write n=200000 -pop seq=1..200000 -col n=FIXED\(1\) size=FIXED\(1000\) -rate threads=8 throttle=5000/s -node 127.0.0.1`
   - About 200k × ~1.05 KB ≈ 210 MB. With 1 MiB sstables: L1 target 10 MiB, L2 100 MiB, so L3 receives ≈ 100 MB, i.e. ≈ 90–110 one-MiB sstables.
   - Then `nodetool flush keyspace1 standard1` and wait for `nodetool compactionstats` to show 0 pending.
3. **ALTER**:
   - `ALTER TABLE keyspace1.standard1 WITH compaction = {'class':'LeveledCompactionStrategy','sstable_size_in_mb':'4','fanout_size':'10','single_sstable_uplevel':'false'};`
   - New targets: L1 40 MiB, L2 400 MiB, L3 4 GiB. L3 can no longer be a source, and L2 (≈100 MB) is far from its target, so L3 is only a target if L2 exceeds 400 MiB. This rebuilds the manifest, so the counters restart at 0 (A3 step 6).
4. **Phase 2, five overwrite passes** of the same 200k keys:
   - `for p in 1 2 3 4 5; do tools/bin/cassandra-stress write n=200000 -pop seq=1..200000 -col n=FIXED\(1\) size=FIXED\(1000\) -rate threads=8 throttle=5000/s -node 127.0.0.1; done`
   - That is ≈ 1.05 GB written, about 40 s per pass.
> **Amendment 2026-12-02 (stage-4 step 0, before any cluster reading):** AM7, every `cassandra-stress write` above (phase 1 and phase 2) also takes `no-warmup`. By default stress first runs 25% of `n` (≤ 50,000 writes) of the same population as a warmup (`StressAction.java:71,105-107`), which would put overwrites into phase 1 and break B3f's premise that phase 1 has none. Phase 2 still writes exactly 5 × 200,000.
   - L1 fills past 40 MiB and L1→L2 rounds begin. Expected rounds ≈ (1.05 GB − 40 MB) / 4 MiB ≈ 240 (accept 150–350).
   - Each L1 4 MiB sstable spans about 1/10 of the ring, and each L3 1 MiB sstable about 1/100, so about 10 L3 sstables fall inside a typical candidate span. Nearly every round past the limit can add one.
   - Reaching the limit needs N+1 rounds: 6 / 26 / 51 ≪ 240. Draining ≈ 100 L3 sstables needs ≈ 100 more rounds, so all finite arms should drain within the run.
5. Quiesce: `nodetool flush`, wait for 0 pending compactions, then 60 s idle.
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM3, quiesce stop condition. After `nodetool flush`, poll `nodetool compactionstats` every 10 s; quiet = `pending tasks: 0` and no active compaction row, on 3 consecutive polls. Hard timeout 20 min per wait (on timeout, record it as a deviation for that arm and continue). Then 60 s idle. The same wait is used after phase 1 and after `nodetool compact`.
> **Amendment 2026-12-03 (owner ruling 2026-12-03, made after cluster attempt 1's readings; cluster tier restarted from the start as attempt 2; attempt 1 stays as recorded and is not used for the new verdict):** AM8a, drain horizon (replaces B3c step 4's pass count and its "nearly every round" premise).
>
> - **Hit-rate premise, from attempt 1.** Only ≈ 45 % of the L1→L2 rounds past the limit found an L3 sstable fully inside the candidate span (T / (R − N) = 0.448 / 0.447 / 0.449 for N = 5 / 25 / 50), not "nearly every round". In 30-round windows the rate stayed 0.3–0.6 down to 7 L3 sstables left (arm 5). Phase 2 gave ≈ 37 L1→L2 rounds per pass (R = 186–188 for 5 passes).
> - **Arithmetic.** Draining the ≈ 88 phase-1 L3 sstables at 0.45 needs ≈ 196 eligible rounds; for N = 50 that is ≈ 246 rounds ≈ 6.6 passes. At a pessimistic tail rate of 0.30 it is 88 / 0.30 + 50 ≈ 343 rounds ≈ 9.3 passes. So: **at least 10 passes** (≈ 370 rounds), and a **hard cap of 14 passes** (≈ 520 rounds; covers a rate down to ≈ 0.19 for N = 50). L2 holds one version of every key (≈ 207 MB, attempt 1) and stays far under its 400 MiB target, so more passes do not make L3 a target (`to level=3` stays 0).
> - **Passes.** Phase 2 writes the same 200,000 keys pass by pass (same stress command, `no-warmup`), p = 1, 2, …, at most 14.
> - **Drain check** after every pass: wait until compaction is quiet (poll `nodetool compactionstats` every 10 s; quiet = `pending tasks[: ]+0( |$)` and no `keyspace1` row on 2 consecutive polls; timeout 5 min — a reading whose wait timed out does not count for the stop rule), then read the L3 sstable count from `SSTables in each level` and log `PASS p L3=x`.
> - **Drain criterion** (applied after pass p only when p ≥ 10 and the wait ended quiet):
>   - **drained (D):** L3 count ≤ **3** (≤ ≈ 3.1 MB of stranded data, ≈ 1.2 % of Q, a quarter of the ±5 % band);
>   - **stalled (S):** L3 count > 3 and the same at the quiet readings after passes p−3, p−2, p−1 and p (unchanged over **K = 3** passes): the arm has reached its asymptote for this workload;
>   - otherwise continue; after pass 14 with neither: **not drained by the cap (X)**.
>   - The arm stops at the first pass that meets D or S (or at 14), and only then is quiesced and Q read. The mechanism-off arm (N = 1000000) is expected to stop as S at pass 10 with its phase-1 L3 count.
> - **Time.** Attempt 1 took ≈ 12.6 min per arm with 5 passes (≈ 9 min outside the passes); a pass plus its drain-check wait ≈ 70 s, so 10 passes ≈ 21 min and the 14-pass cap ≈ 25 min per arm.



**B3d. Observables and instruments.**
- (1) **Actual disk**, sampled every 10 s from phase 1 to the end into `$C/arm-N/disk.csv`:
  - `du -sb $C/data/keyspace1`
  - `nodetool tablestats keyspace1.standard1`: `Space used (live)` and `SSTables in each level` (`TableStatsPrinter.java:94,100`).
- (2) **Rounds and triggers**:
  - `grep -c "to level=2" $C/cassandra-5.0.9/logs/system.log` counts L1→L2 rounds (`CompactionTask.java:274`).
  - `grep -c "to level=3"` should be 0 during phase 2 (validity check).
  - `grep "Adding high-level (L3)" logs/system.log` gives the trigger times and count (`LeveledManifest.java:383`).
- (3) **Counter**:
  - Turn on `nodetool setlogginglevel org.apache.cassandra.db.compaction.LeveledManifest TRACE` right after the ALTER.
  - `grep "CompactionCounter: 3:" logs/debug.log` gives per-round counter values (`LeveledManifest.java:349-353`).
- (4) **Heap**, for completeness: `nodetool info | grep Heap` every 10 s. No difference is expected.
- (5) **End-state floor**: after the reading, `nodetool compact keyspace1 standard1`, then `Space used (live)` again.
- Not directly observable: per-key shadowing inside sstables. It is inferred from the live size and from the before/after major compaction.
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM4, per-level bytes. At P1, Q and F also record `SSTable bytes in each level` (`TableStatsPrinter.java:96`), so the L3 residual and `Q_L23` = L2 + L3 bytes are direct readings. Sampling: `du -sb` every 10 s; `tablestats` and `nodetool info` every 30 s (each `nodetool` call starts a JVM on an 8-core node).
> **Amendment 2026-12-03 (owner ruling 2026-12-03, made after cluster attempt 1's readings; cluster tier restarted from the start as attempt 2; attempt 1 stays as recorded and is not used for the new verdict):** AM8b, per-pass record. After every phase-2 pass, `arm.log` gets `PASS p L3=x wait=… rounds=R_p T=T_p` (R_p, T_p counted in `system.log` since the ALTER) and, at the stop, `DRAIN-STOP {drained|stalled|cap} after pass p`. The per-pass L3 curve is the drain observable; Q, Q_L23 and F are read as before (AM4).



**B3e. Procedure** (per arm N, in order 25, 5, 50, 1000000).
1. Patch line 69 to N, `grep` to confirm, `ant jar`.
2. Clean state: `rm -rf $C/data $C/commitlog $C/hints $C/saved_caches $C/cdc logs/*`.
3. `bin/cassandra -p $C/cassandra.pid`. Wait for `nodetool status` to show `UN`.
4. Start the disk sampler in the background (`while true; do ...; sleep 10; done > $C/arm-N/disk.csv &`, saving its PID).
5. Schema, phase 1, quiesce, then record `SSTables in each level` and `Space used (live)` (= **P1**).
6. ALTER, then `setlogginglevel ... TRACE`, then phase 2, then quiesce. Record **Q** (= `Space used (live)`), the L3 sstable count, the rounds `R`, the trigger count `T`, and the first trigger's round index.
7. `nodetool compact keyspace1 standard1`, wait, then record **F** (the floor).
8. Stop: `kill $(cat $C/cassandra.pid)`, kill the sampler, then `pgrep -f CassandraDaemon` and `pgrep -f cassandra-stress` should be empty. Copy `logs/` to `$C/arm-N/`.
> **Amendment 2026-12-03 (owner ruling 2026-12-03, made after cluster attempt 1's readings; cluster tier restarted from the start as attempt 2; attempt 1 stays as recorded and is not used for the new verdict):** AM8c, step 6 becomes: ALTER, `setlogginglevel … TRACE`, then phase 2 as passes with the drain check and stop rule of AM8a, then `nodetool flush`, quiesce (AM3, with the 5.0.9-tolerant `pending tasks[: ]+0( |$)` regex), and record Q, L3 left, R, T, the first trigger's round and the stop state (D / S / X) with its pass. Arm order 25, 5, 50, 1000000, then the N = 25 repeat (AM6) if less than 3 h has elapsed. Run data `/mydata/jingsong-cass-s4/o235-c2/` (a fresh `cp -a` of `/mydata/s4/cassandra-base`); harness `cluster-arm2.sh`, `drainwait.sh`.


**B3f. Predictions** (before any run).
- **P1** is the same across arms within ±5% (≈ 200–230 MB). With no overwrites in phase 1, a triggered pull reclaims nothing.
- Phase 2 `to level=3` count = 0 in every arm. Otherwise the arm is invalid (L3 was targeted normally) and is rerun with 4 passes.
- First "Adding high-level (L3)" happens at L1→L2 round N+1 after the ALTER (TRACE `CompactionCounter: 3:` reaches N+1 there): rounds 6 / 26 / 51. For N = 1000000 there are no triggers.
- Each trigger adds exactly one 1 MiB L3 sstable. `T` ≤ `R − N`.
- End L3 sstable count: ≈ 0 (≤ 5) for N ∈ {5, 25, 50}; ≈ phase-1 L3 count (90–110) for N = 1000000.
- **Q**:
  - Q(5), Q(25), Q(50) are equal within ±5%.
  - Q(1000000) ≥ Q(25) + 50 MB, because ≈ 100 MB of fully shadowed L3 versions are still stranded.
  - No finite-N arm differs from another by more than one L3 sstable's worth per remaining L3 sstable.
- **F** is equal across all four arms within ±5% (≈ 210 MB, one version per key), and F ≤ every Q.
- Heap is not distinguishable across arms.
> **Amendment 2026-12-03 (owner ruling 2026-12-03, made after cluster attempt 1's readings; cluster tier restarted from the start as attempt 2; attempt 1 stays as recorded and is not used for the new verdict):** AM8d, predictions restated for attempt 2 (before any attempt-2 reading). They replace the L3, Q and round bullets above; P1, `to level=3`, one sstable per trigger, F and heap stay as written.
>
> - P1 ≈ 212.1 MB in every arm (±5 %), layout `[0, 10, 100, ≈88, 0, …]`; `to level=3` = 0 in phase 2.
> - First trigger at round N+1, or within a few rounds after it when round N+1's span holds no fully contained L3 sstable (attempt 1: 6 / 27 / 51); counter3 contiguous, no reset.
> - Hit rate T / (rounds from N+1 to the drain) ≈ 0.45 (accept 0.25–0.65). Each trigger removes one L3 sstable (L3 count falls by exactly T).
> - **Drain:** every finite arm (N = 5, 25, 50) is **D** at pass 10 (L3 ≤ 3; T = phase-1 L3 count − L3 left ≈ 85–88), R at the stop ≈ 370 (accept 300–450). The off arm keeps its phase-1 L3 count at every pass and stops as **S** at pass 10, with T = 0.
> - **Q:** Q(5), Q(25), Q(50) within ±5 % of each other (max / min ≤ 1.05), ≈ 245–255 MB (L1 ≈ 40 MB + L2 ≈ 207 MB + L3 ≤ 3 MB); Q_L23 within ±5 % too. Q(1000000) ≥ Q(25) + 50 MB (≈ +90 MB: the ≈ 88 stranded L3 sstables).
> - F ≈ 211.6 MB, equal across arms within ±5 %, F ≤ every Q. Heap not distinguishable.
> - The N = 25 repeat, if run: Q within ±5 % of the first N = 25 arm.


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Q(5) ≈ Q(25) ≈ Q(50) (±5%) and Q(1000000) clearly higher; F equal in all arms | Claim confirmed. The limit sets when stranded data is reclaimed; finite values do not cap or set the disk use. The mechanism works (the off arm differs). |
| Q rises steadily with N among finite arms (e.g. Q(50) − Q(5) > 10% with every arm's R > N + L3 count) | Claim refuted: usage follows the limit at practical horizons. |
| Q flat across all four arms including 1000000, while F < Q (reclaimable bytes exist) | The mechanism never acted. Check `T`, the containment, and whether `to level=3` > 0. Not confirmed. |
| Q flat across all arms and F ≈ Q | The workload has nothing to reclaim (the positive control did not move). Not confirmed; raise the overwrite passes. |
| Trigger round ≠ N+1 | Patch not active, or the counter advanced by failed `tryModify` loops (A3 step 6). Note it and recount from the TRACE lines. |
| `to level=3` > 0 in phase 2 | L2 overflowed and L3 was targeted, resetting the counter. Arm invalid; rerun with fewer passes. |
| Heap differs systematically across arms | Unexpected. Investigate; this would contradict A2. |
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM5, two rows the table did not state.
>
> | Observation | Meaning |
> |---|---|
> | Q differs among finite arms by more than 5% but `Q_L23` (L2 + L3 bytes) agrees within 5% | The difference is in L0/L1 residual (fresh data not yet compacted down, set by flush timing, up to the 40 MiB L1 target), not in stranded L3 data. Read the finite-arm comparison on `Q_L23`; the L0/L1 residual is not evidence for either row. |
> | A finite arm ends with more than 5 L3 sstables and `R − N` < its phase-1 L3 count | That arm did not reach the "enough rounds" horizon of B1. Its Q is not evidence for the Refuted row. If fewer than two finite arms reach the horizon, the cluster tier is Not confirmed (horizon too short). |
>
> Effect mapping (README verdict wording): Confirmed → `does not cap`; Refuted → `caps`; Not confirmed / Invalid → `undetermined`. The same mapping applies to B2g.
> **Amendment 2026-12-03 (owner ruling 2026-12-03, made after cluster attempt 1's readings; cluster tier restarted from the start as attempt 2; attempt 1 stays as recorded and is not used for the new verdict):** AM8e, readings for attempt 2. This table replaces the table above and AM5 for attempt 2 (AM5's two rows are folded in: rows 1 and 7). D / S / X are the drain states of AM8a; "rises with N" means value(5) < value(25) < value(50).
>
> | # | Observation | Meaning |
> |---|---|---|
> | 1 | Every finite arm **D**; Q(5), Q(25), Q(50) within ±5 % (or, if not, Q_L23 within ±5 % with the difference in L0/L1 residual); off arm keeps ≥ 80 L3 sstables and Q(1000000) ≥ Q(25) + 50 MB; F equal ±5 % and F ≤ every Q | **Confirmed — does not cap.** Once the stranded data is reclaimed, every finite value gives the same disk use; the limit only set when reclamation started. |
> | 2 | Every finite arm **D**, Q_L23 differs by > 5 % among finite arms and rises with N | **Refuted — caps.** Disk use follows the limit even after the drain. |
> | 3 | Every finite arm **D**, Q_L23 differs by > 5 % but does not rise with N | **Not confirmed.** Run-to-run spread is larger than the band; size it with the N = 25 repeat and record. |
> | 4 | At least one finite arm **S**, none **X**; the finite arms' L3 left within 3 sstables of each other and Q (or Q_L23) within ±5 % | **Confirmed — does not cap.** The asymptote does not depend on N; the residual is set by sstable geometry. |
> | 5 | At least one finite arm **S**, none **X**; L3 left rises with N by more than 3 sstables (5 → 50) and Q_L23 rises with N by > 5 % | **Refuted — caps.** The stranded residual at the asymptote follows N (this would contradict A3 step 4: the counter is never reset). |
> | 6 | At least one finite arm **S**, none **X**; L3 left or Q_L23 differs beyond rows 4/5's bounds but not monotonically in N | **Not confirmed.** Geometry noise; record. |
> | 7 | Any finite arm **X** (L3 still changing at pass 14) | **Not confirmed** (horizon too short), whatever Q shows: the arm did not reach B1's "after enough rounds". Record the per-pass L3 curve and hit rate. |
> | 8 | Off arm loses more than 2 L3 sstables, or logs any "Adding high-level" line | The patch is not active there. That arm is **Invalid**; check `javap` and rerun it. |
> | 9 | Q flat across all four arms including the off arm, while F < Q | The mechanism never acted. **Not confirmed**; check T and containment. |
> | 10 | Off arm keeps ≥ 80 L3 sstables but Q(1000000) − Q(25) < 50 MB | The stranded L3 bytes are not reclaimable as assumed (positive control did not move). **Not confirmed**; compare with F. |
> | 11 | F differs by > 5 % across arms, or F > some Q, or P1 differs by > 5 % | Arms did not start or end alike. The affected arm is **Invalid**; investigate. |
> | 12 | `to level=3` > 0 in phase 2 | L3 was targeted normally (counter reset). That arm is **Invalid**; if it recurs, the tier is **Not confirmed**. |
> | 13 | First trigger round ≠ N+1 | Note it and recount from the TRACE lines. Not a failure if counter3 is contiguous and the rounds from N+1 to the first trigger found no contained L3 sstable. |
> | 14 | The N = 25 repeat's Q differs from the first N = 25 arm by > 5 % | The ±5 % band is narrower than run-to-run spread; rows 1 and 4 cannot be read. **Not confirmed**. |
> | 15 | Heap differs systematically across arms | Unexpected; investigate (contradicts A2). |
>
> Effect mapping unchanged (AM5): Confirmed → `does not cap`; Refuted → `caps`; Not confirmed / Invalid → `undetermined`.



**B3h. Controls.**
- The positive controls are the N = 1000000 arm (the same workload with the mechanism off moves disk) and the major-compaction floor F (the reclaimable bytes exist, and the instruments see them).
- Each arm has a fresh data dir and the same stress commands and seeds (`-pop seq`), so arms differ only in line 69.
- `concurrent_compactors: 1` and `single_sstable_uplevel false` make rounds countable.
- The `to level=3` check rules out normal L3 targeting.
- The P1 equality check rules out differences in the starting level layout.
- If time allows, run the stock N=25 arm twice to measure the run-to-run spread used for the ±5% band.
> **Amendment 2026-12-02 (stage-4 step 0, before any reading):** AM6, arm order 25, 5, 50, 1000000 as B3e; the repeat of N=25 runs only if the 3-hour cap leaves room.
> **Amendment 2026-12-03 (owner ruling 2026-12-03, made after cluster attempt 1's readings; cluster tier restarted from the start as attempt 2; attempt 1 stays as recorded and is not used for the new verdict):** AM8f, controls kept: the N = 1000000 arm (mechanism off: its L3 count must not fall) and the major-compaction floor F (the reclaimable bytes exist). The N = 25 repeat (AM6) now also checks the ±5 % band against run-to-run spread.



**B4. Risks and cleanup.**
- **Disk**: the unit tier uses < 1 GB (mock sstable files under the copy's `build/test`). The cluster tier peaks at about 1.5 GB of data plus commit log under `$C`; a single node with 20 GB local disk is enough. Do not point any directory at shared storage.
- **Shared source**: only the copies under `$W` and `$C` are patched and built. `~/cassandra-5.0.9` is never modified.
- **Processes**: after each arm, kill the Cassandra PID, the sampler and any stress. Then check that `pgrep -f CassandraDaemon`, `pgrep -f cassandra-stress` and `pgrep -f NoCompactionLimitProbeTest` print nothing.
- **Cleanup**: `rm -rf $C/data $C/commitlog $C/hints $C/saved_caches $C/cdc` between arms. At the end, keep `$C/arm-*/` and `$W/probe-*.csv` for the results, then `rm -rf $W $C` once they are copied out.
- **Restore** line 69 to 25 in any copy that is kept.

## C. Sources read

```
src/java/org/apache/cassandra/db/compaction/LeveledManifest.java
src/java/org/apache/cassandra/db/compaction/LeveledCompactionStrategy.java
src/java/org/apache/cassandra/db/compaction/LeveledGenerations.java
src/java/org/apache/cassandra/db/compaction/CompactionStrategyManager.java
src/java/org/apache/cassandra/db/compaction/CompactionTask.java
src/java/org/apache/cassandra/io/sstable/format/SSTableReader.java
src/java/org/apache/cassandra/dht/Range.java
src/java/org/apache/cassandra/tools/nodetool/stats/TableStatsPrinter.java
test/unit/org/apache/cassandra/db/compaction/LeveledCompactionStrategyTest.java
test/unit/org/apache/cassandra/db/compaction/LeveledGenerationsTest.java
test/unit/org/apache/cassandra/schema/MockSchema.java
tools/stress/src/org/apache/cassandra/stress/settings/SettingsSchema.java
doc/modules/cassandra/pages/managing/operating/compaction/lcs.adoc
CHANGES.txt
NEWS.txt
conf/cassandra.yaml
conf/cassandra-env.sh
conf/logback.xml
bin/cassandra.in.sh
build.xml
https://issues.apache.org/jira/browse/CASSANDRA-7414 (cited, not fetched)
```

## D. Stage-4 feedback

**2026-12-02, stage 4 run 1** (Claude Opus 5.5, as Jingsong; node `ms0617`, Utah m400, aarch64; results `~/writeup-ext/out/o235/results.md`, not yet committed). The frozen versions are recorded in the results file, §1.

- **Unit tier — Confirmed, `does not cap`.** For N = 5 / 25 / 100, the first pull came at call N+1 (6 / 26 / 101). Each pull added one sstable whose bytes equalled S3 exactly (1 / 4 / 16 MiB) for every N, counter3 = call index throughout, and `under` gave `null` on all 200 calls. Two runbook defects fixed (dated amendments above):
  1. `setUp()` needs `SchemaLoader.prepareServer()`.
  2. `MockSchema` bounds all have empty keys, and `DecoratedKey.equals` compares keys only, so the single-partition guard (`LeveledManifest.java:374`) blocks every mock pull. Give the bounds distinct keys.
  - Collection only: test stdout reaches the console as one log line per `printf` fragment, not as `^PROBE` lines.
- **Cluster tier — Not confirmed, effect `undetermined`.** Q = 260.1 / 270.8 / 280.5 / 347.6 MB for N = 5 / 25 / 50 / 1000000, F = 211.6 MB in every arm, `to level=3` = 0, R ≈ 186–188, T = 81 / 72 / 62 / 0, first pull at round 6 / 27 / 51.
  - Only ≈ 45% of the rounds past the limit found an L3 sstable fully inside the candidate span. B3c step 4 assumed "nearly every round".
  - So no finite arm drained (L3 left: 7 / 16 / 26 of 88), and at this horizon Q rose with N by 7.8% (5 → 50), all of it in L3 residual.
  - That falls between B3g's Confirmed band (±5%) and its Refuted example (> 10%). No row fits.
  - For stage 3: B3c/B3f need a drain horizon. Either ≥ 10 overwrite passes (L2 stays near 207 MB, far under its 400 MiB target, so `to level=3` stays 0), or a stop rule "until the finite arms' L3 count stops falling", with the hit-rate premise stated. B3g needs a row for "Q follows N only through undrained L3 at the run's horizon".
  - Minor: `compactionstats` in 5.0.9 prints `pending tasks   0`, not `pending tasks: 0`. Stress warms up with 25% of `n` on the same keys unless given `no-warmup` (AM7).
- **Outcome class:** weak true negative (estimate `negative`; unit `does not cap`; cluster could not settle). The Estimate line is left as filed.

**2026-12-03, stage 4 cluster attempt 2** (Claude Opus 5.5, as Jingsong; node `ms0617`; owner ruling 2026-12-03; results `~/writeup-ext/out/o235/results-r2.md` §1.2, §4A, §5.3, not yet committed). Frozen version with AM8 (before any attempt-2 reading): sha256 `a269c0dae2577c81e633a80a0c056ab9536f6fc4bf2ba4fa4a416aae9ab42929`.

- **Design change (AM8a–f):** ≥ 10 overwrite passes, cap 14; drain check after each pass (quiet compaction, then L3 count); stop when drained (L3 ≤ 3) or stalled (unchanged over 3 passes); predictions and readings restated so drained / stalled / not-drained outcomes each have a row. Positive controls kept (off arm, floor F).
- **Cluster tier attempt 2 — Confirmed, `does not cap`** (AM8e row 1). Every finite arm drained to L3 = 0 by pass 6 (N = 5, 25) or 8 (N = 50) and stopped as drained at pass 10; Q = 254.37 / 254.35 / 254.35 MB for N = 5 / 25 / 50 (max/min 1.00006; N = 25 repeat 254.38 MB), off arm stalled at 88 L3 sstables with Q = 348.9 MB (+94.5 MB), F = 211.6 MB in all five arms, `to level=3` = 0, R = 431–432, T = 88 / 88 / 88 / 0 / 88, first pull at round 6 / 27 / 51 / — / 27.
  - Attempt 1's 7.8 % spread is the transient at passes 1–5 (pass-5 L3 left 4 / 11 / 21), as section D of 2026-12-02 supposed.
  - Pull rate to the last pull 0.35–0.39 (attempt 1's 0.45 was measured before the tail); the 10-pass floor covered it.
  - Minor: arm wall time ≈ 27 min, not ≈ 25; the per-pass drain wait is ≈ 60 s on every other pass.
- **Outcome class:** **true negative** (unit and cluster both `does not cap`); replaces the weak true negative of 2026-12-02. The Estimate line is left as filed.
