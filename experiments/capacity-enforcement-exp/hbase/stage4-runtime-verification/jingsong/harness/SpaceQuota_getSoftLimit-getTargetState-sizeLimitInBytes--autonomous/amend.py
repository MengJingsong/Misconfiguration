#!/usr/bin/env python3
"""Writes amendments A1-A7 (stage 4, 2026-12-08) into a copy of the case file, next to the text they change.
usage: amend.py case-as-filed.md case-amended.md"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()

def after(anchor, block):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + '\n\n' + block.strip('\n') + '\n', 1)

R = '/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1'

after("- Before that, run the existing boundary test once: `mvn -pl hbase-server test -Dtest=TestNamespaceQuotaViolationStore -Dhadoop.profile=3.0`.", f"""
> **A1 (2026-12-08, stage 4 audit; runbook only, B2f/B2g unchanged by it).** Node `pc85`, run folder `$B` = `{R}`.
> - Source: a per-case copy made with `copy-source.sh pc85:$B/src` (the repository's `systems/hbase/source/`, `rel/2.6.7`) instead of
>   `rsync ~/hbase-2.6.7`; `/mydata/nsq-unit/src` reads `$B/src`.
> - **No `mvn ... install`.** It would overwrite the shared `~/.m2` `2.6.7` artifacts; every module is already there (environment.md §3),
>   so `mvn -pl hbase-server test` compiles the copy's test class without an install.
> - The class keeps `@Tag(LargeTests.TAG)`. The default surefire groups run only Small and Medium tests, so the run adds `-PrunLargeTests`
>   (LargeTests get a 13-min class timeout from `HBaseJupiterExtension`; the probe takes about 8 min, over the 6-min Medium timeout).
> - **No `-DargLine`.** It replaces `${{hbase-surefire.argLine}}` (heap, jacoco); the MiniDFS/MiniZK data are under `target/test-data`
>   in the copy on `/mydata` anyway, so nothing reaches `/tmp` beyond surefire's own files. Default surefire heap (`-Xmx2200m`).
> - Commands (harness `unit-run.sh`, Maven online, JDK 8): boundary test `mvn -B -pl hbase-server test -Dtest=TestNamespaceQuotaViolationStore
>   -Dhadoop.profile=3.0 -DfailIfNoTests=false`; probe `mvn -B -pl hbase-server test -PrunLargeTests -Dtest=TestNamespaceSpaceQuotaCapProbe#probe
>   -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1`. Results are read from
>   the surefire counts, not Maven's exit code.
""")

after("(Small compile errors in this sketch, such as an import, are fixed in place. They do not change the design.)", """
> **A2 (2026-12-08, stage 4 audit; instruments only).** The test as run is `harness/TestNamespaceSpaceQuotaCapProbe.java`. Changes to the
> sketch, none of which changes the workload, the waits or an observable's meaning:
> - import fix: `org.junit.jupiter.api.*` collides with `org.apache.hadoop.hbase.Tag`; the four JUnit annotations are imported by name.
> - accepted/rejected Puts are counted per action from `RetriesExhaustedWithDetailsException.getNumExceptions()` (the sketch counted the
>   whole list as rejected on any failure);
> - each `NSQ` line is printed to stdout with that prefix (and logged), and gains `synced=<snapshot reached direct within 30 s>`,
>   `rsViolation=<RegionServer's copy of each table's snapshot, recorded only>` and `t=<ms since start>`; an `ENV` line (JDK, heap, chore
>   periods, compaction, split policy, file system), an `NSQSTART` line (region count) and an `NSQEND` line (final values) per namespace;
> - a second method `instcheck()` (namespace `icns2`, L = 2 MiB, ≤ 8 rounds; control `icfree`, 5 rounds) for the pre-freeze instrument
>   check (A4); the frozen run executes only `probe()`.
""")

after("- `fsLen` ≥ `direct`, larger by less than 1 % (`.regioninfo` and `.tabledesc`).", """
> **A3 (2026-12-08, stage 4 audit, before any reading of `probe()`): exact unit bands and verdict words.** Analysis script
> `harness/analyze_unit.py` (known-answer tested, A4).
>
> *Bytes counted from source (every copy on the measured path).* The operand is Σ `HStore.getHFilesSize()` = Σ store-file reader lengths
> (`HStore.java:1856-1859`), i.e. the HFile lengths. Per round: 64 cells, each a KeyValue of 4+4 length bytes + 22-byte key (8-byte row,
> 1-byte family, 1-byte qualifier, timestamp, type) + 16,384-byte value + 2-byte tags length (HFile v3) + mvcc vlong (≤ 9 B);
> per 64 KiB data block a 33-byte header and 4 checksum bytes per 16 KiB; per HFile a fixed v3 trailer of 4,096 B
> (`FixedFileTrailer.java:172-179`), file info, root data index, bloom meta and one ROW bloom chunk (≈ 1–2 KB). Each round flushes
> 10 stores (2 tables × 5 regions, every region gets rows because the reversed counter's first digit cycles 0–9), so 10 HFiles.
> c′ = 1,048,576 + 64·(41…49) + 10·(≈ 2 blocks · 45 + 5,100…7,000) ≈ 1.050–1.07 MiB; **band c′ ≤ 1.08 MiB**. Nothing else enters the
> operand: no compaction (off), no split (disabled), no snapshots (snapshot term 0), memstore not counted until flushed (every round
> is flushed before it is read). The one transient extra copy in source is the flush/FS-chore race (`HRegion.java:3022-3029` adds the
> flushed size after the store file is visible, so an FS-chore run in between counts the file twice until its next run, ≤ 1 s); it is
> covered by the per-round wait for `snapshot == direct` and by reading every value after it; a transient early violation is recorded,
> not banded. MiniDFS lengths: `fsLen − direct` = `.tabledesc` + 10 `.regioninfo` (≈ 1 KB), band [0, 1 %·direct] (as filed).
> Instrument resolutions: `direct`, `s.getUsage()`, `target.sum` and `fsLen` are exact byte counts; Put counts are exact per action.
>
> *Bands (each must hold for L = 4, 8, 16 MiB, with `k*` = the first round whose `direct` exceeds L):*
> - **U0 (validity):** in every round of the quota namespaces the Master snapshot reached `direct` within 30 s (`synced=true`).
> - **U1:** rounds 1..k* accept 64/64 Puts; every later round rejects 64/64 with a message containing `NO_INSERTS`; at least one
>   rejected round. (Source arithmetic expects k* = 4, 8, 16 for c′ in (1.0, 1.0667] MiB; k* itself is recorded, the rule is banded.)
> - **U2:** final `direct` in (L, L + 1.08 MiB], and final `s.getUsage()` = final `target.sum` = final `direct` exactly.
> - **U3:** in every round `target.limit` = L and `target.inViolation` = (`target.sum` > L).
> - **U4:** in every round (quota namespaces and control) 0 ≤ `fsLen − direct` ≤ 1 % of `direct`.
> - **U5:** `TestNamespaceQuotaViolationStore` passes (surefire: Tests run ≥ 1, Failures 0, Errors 0).
> - **C1 (validity):** `freens` accepts 64/64 Puts in all 40 rounds and ends at `direct` ≥ 40 MiB.
>
> *Verdict words (B2g rows mapped):* **Refuted** if a B2g refuting row holds: U3 or U5 fails (comparison wrong); a round with
> `target.inViolation=true` is followed by more than 2 rounds with accepted Puts; the finals are flat (largest − smallest ≤ 1 MiB) or
> not below the control's final by more than 1 MiB; a final exceeds L + 2·1.08 MiB. **Not confirmed** if U0 or C1 fails or a line is
> missing or malformed (reporting did not happen / the control stopped). **Confirmed — caps** if U0–U5 and C1 all hold. Otherwise
> (a band missed with no refuting row, e.g. one extra accepted round) **Partial — caps**, which does not settle the tier.
""")

after("4. `grep '^.*NSQ,' hbase-server/target/surefire-reports/*TestNamespaceSpaceQuotaCapProbe*-output.txt > /mydata/nsq-unit/rounds.csv`.", """
> **A4 (2026-12-08, stage 4; pre-freeze instrument check).** Before the freeze, `unit-run.sh instcheck` ran `instcheck()` (L = 2 MiB,
> control 5 rounds) and `analyze_unit.py` end to end on its real output, and `cluster-run.sh instcheck` ran small namespaces through every
> cluster observable (A7) with `analyze_cluster.py`; the synthetic known-answer inputs are in `harness/known-answer/`. Step 4 greps
> `^(ENV|NSQSTART|NSQ|NSQEND)[ ,]` into `$B/unit/run/unit-lines.txt`; step 5 is `analyze_unit.py`. Step 6 is `measure-lib`
> `leftovers` plus the run folder trim.
""")

after("  For the lag variant (B3b), remove the five chore period/delay pairs, which restores the 60 s and 300 s defaults. All of these keys need a full restart.", f"""
> **A5 (2026-12-08, stage 4 audit; runbook only).** `/mydata/nsq-cl` reads `$B/cluster` (`$B` = `{R}`).
> - **No build:** the per-node distribution built on 2026-12-07 (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, same `-Dhadoop.profile=3.0`)
>   is copied to `$B/cluster/hbase` (environment.md §4). The filed `mvn clean install` would overwrite the shared `~/.m2`.
> - **Daemons:** `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails on the nodes, so `start-hbase.sh`
>   cannot start the pseudo-distributed daemons); stop with `hbase master stop --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`,
>   waiting for each JVM pid (`measure-lib wait-exit`). Readiness: `measure-lib ready hbase master|regionserver`, then `exists 'hbase:quota'`.
> - `ulimit -n 65536` for the daemons (soft limit 1024; the tier keeps up to ≈ 2,000 HFiles open). `HBASE_HEAPSIZE=1g` as filed.
> - `conf/hbase-site.xml` is rewritten from scratch at every start (no knob carries over from the instcheck); the 5 s set is the
>   filed table (all five period/delay pairs) plus `hbase.regionserver.compaction.enabled=false` and the split policy.
> - Logging (recorded only, not banded): `org.apache.hadoop.hbase.quotas` DEBUG and `QuotaObserverChore` TRACE, message width 20,000.
""")

after("- **Control:** `NS=freens` with the paced-mode settings of `L = 256 MiB` (37 rounds, 296 MiB).", """
> **A6 (2026-12-08, stage 4 audit; runbook only).**
> - **A distinct namespace per run** instead of re-creating `capns`: `capns64`, `capns128`, `capns256`, control `freens`, lag runs
>   `caplag5` (5 s chores) and `caplagdef` (default chores). A dropped `capns:t1` can leave its table snapshot row and the RegionServer's
>   enforcement behind until the next chores, and a re-created table of the same name would inherit it. Cleanup between values is as
>   filed (`LIMIT => NONE`, drop, `drop_namespace`, 15 s), with `disable`/`drop` per table (`disable_all`/`drop_all` ask for `y` on stdin).
>   `freens` is not dropped (as filed).
> - **Writer** (`harness/writer.rb`): the filed script plus `RATE_S` for the rate-held mode (each round padded to `RATE_S` = 2.0 s by
>   the filed `sleep([2.0 - (Time.now.to_f - t0), 0].max)` before the snapshot line), and the first field as epoch seconds with ms.
> - **H** (HFile bytes) is `find root/data/<ns> -type f -path '*/f/*' ! -path '*/.tmp/*' ! -name '.*.crc'` (local-FS checksum
>   sidecars excluded); the sampler (`cluster-run.sh`, every 5 s) writes `epoch, H, du -sb, du -sB1, WAL dir, archive, JMX`
>   (`tag.namespaceSpaceQuotaOverview`, `numNamespaceInQuotaViolation`) to `disk-<ns>.csv`.
> - The final reading is taken 30 s after the writer exits (B3e step 4): `FINAL` line (H, file count, du, WAL, archive, JMX) and
>   `list_quota_snapshots`. The Master's INFO decision lines are extracted to `master-decisions-<phase>.txt` (log time zone from the
>   JVM's `user.timezone`).
""")

after("  - in both cases writes are eventually rejected, and the final usage is below the attempted 800 MiB.", """
> **A7 (2026-12-08, stage 4 audit, before any reading of the run): exact cluster bands and verdict words.** Analysis script
> `harness/analyze_cluster.py` (known-answer tested and run end to end on the instcheck, A4).
>
> *Bytes counted from source.* Per 8 MiB round: 512 cells (as A3, 41–49 B over the value each), about 13 data blocks per HFile
> (33-byte header, 4 checksum bytes per 16 KiB) and 10 HFiles with the 4,096-byte v3 trailer plus ≈ 1–3 KB of index, bloom and file
> info: c′ ≈ 8.06–8.10 MiB, **band c′ ≤ 8.15 MiB**. The operand (`sum`) is exactly the HFile lengths (no compaction, split, snapshot
> or MOB; WALs in a separate `hbase.wal.dir`; the archive is outside `data/<ns>`). `du -sb data/<ns>` adds 4 KiB per directory
> (≈ 50: namespace, 2 tables, 10 regions with `f`, `.tmp`, `recovered.edits`) plus `.regioninfo`/`.tabledesc`: band [0, 1 MiB] over H.
> Resolutions: H, du and the JMX usage are exact byte counts (JMX cached ≤ 10 s, read 30 s after the last flush; the flush/FS-chore race
> of A3 heals within one 5 s chore); writer epochs ms; Master log ms; Put counts per 64-Put batch (the filed writer).
>
> *Paced runs (each L = 64, 128, 256 MiB; A = number of leading fully accepted rounds):*
> - **V1 (validity):** the final JMX overview lists the namespace with `limit` = L.
> - **K1:** rounds 1..A accept 512/512; every later round rejects 512/512 with `NO_INSERTS`; A is the crossing round:
>   H·(A−1)/A ≤ L < H (rounds are equal to < 0.2 %, and L sits ≥ 0.07 rounds from a round boundary at all three L).
> - **K2:** final H in (L, L + 8.15 MiB].
> - **K3:** `du -sb data/<ns>` − H in [0, 1 MiB].
> - **K4:** final JMX namespace usage = H within 0.1 % (paced runs and `caplag5`).
> - **K5 (direct disallow evidence):** the Master's first `<ns>:t1|t2 moving into violation of namespace space quota with policy
>   NO_INSERTS` line lies after the end of round A−1 and no later than the end of the first rejected round.
> - **KC (validity):** `freens` accepts 512/512 in all 37 rounds and ends at H ≥ 296 MiB.
>
> *Lag variant (rate-held, `caplag5` then `caplagdef`; R = accepted value MiB / time from writer start to the last accepted round):*
> - **KT1:** with 5 s chores, some round is rejected with `NO_INSERTS`, overshoot H − 256 MiB in (0, 1.02·R·18 s] (filed R·(15 s + 2 s);
>   + 1 s for chore execution and RPCs, ×1.02 for HFile bytes over value bytes), and H < 800 MiB.
> - **KT2:** with default chores, the same with the bound 1.02·R·183 s (filed R·(3·60 s + 2 s), + 1 s).
>
> *Recorded only (not banded):* the writer's per-round snapshot (taken right after its flush, before the Master can see it), WAL and
> archive bytes, `du -sB1`, file counts, the Master's TRACE lines, the default-chore run's JMX usage.
>
> *Verdict words (B3g rows mapped):* **Refuted** if: the finals are flat across L (spread ≤ 8.15 MiB) or not below the control's
> final by more than 8 MiB (evaluated only when KC holds); a writer line shows `inViolation=true` and 2 or more later rounds accept Puts; a paced final exceeds
> L + 16.3 MiB; a lag overshoot exceeds its bound; the default-chore overshoot is not larger than the 5 s one; or a namespace was
> rejected with `NO_INSERTS` while its H ≤ L. **Not confirmed** if V1 or KC fails, a writer or final reading is missing (quota not
> enabled, another limit binding). **Confirmed — caps** if V1, K1–K5 (each L), KC, KT1, KT2 and K4 (`caplag5`) all hold. Otherwise
> **Partial — caps** (does not settle the tier).
""")

open(dst, 'w', encoding='utf-8').write(s)
print('ok', len(s))
