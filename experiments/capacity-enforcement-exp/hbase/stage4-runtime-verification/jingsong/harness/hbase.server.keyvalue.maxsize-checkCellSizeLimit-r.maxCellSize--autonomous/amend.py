#!/usr/bin/env python3
"""Order 74: insert the stage-4 audit amendments A1-A7 (2026-12-10, before any reading of run 1) into
case-amended.md, each right after the text it changes. Usage: amend.py <case-amended.md> (idempotence: refuses if
an amendment marker is already present)."""
import sys

P = sys.argv[1]
s = open(P).read()
if '**A1 (2026-12-10' in s:
    sys.exit('already amended')

AM = {}

AM['**B2a. Environment and build.**'] = """
> **A1 (2026-12-10, stage-4 audit; runbook, B2a/B2e).** Replaces the copy, build and run commands; claim, prediction
> and conclusions unchanged. (1) Source copy with the repository's
> `hbase/stage4-runtime-verification/jingsong/copy-source.sh pc75:<run>/src`, `<run>` =
> `/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize-run1`. (2) **No
> `mvn install`** (the node's shared `~/.m2` already holds every 2.6.7 module; installing from a case copy would
> change it). (3) Run, Maven online: `mvn -B -pl hbase-server test -Dtest=TestCellSizeLimitVerification
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dcap.out=<dir>/readings.txt`, scripted in `harness/unit-run.sh`; no `-DargLine`
> (the module default `-Xmx2200m -Xms1000m` is kept and printed by the probe). (4) Surefire counts are read from
> the report (`Tests run / Failures / Errors`), not Maven's exit code. (5) "Confirm with `jps`" becomes
> `ps -eo user,pid,comm | awk '$3=="java"'` empty and measure-lib `leftovers`.
"""

AM['**B2c. Workload.**'] = """
> **A2 (2026-12-10, stage-4 audit; B2b-B2e, workload and observables made exact).** (1) The probe is
> `harness/TestCellSizeLimitVerification.java`, JUnit 5 (`@Tag(MediumTests.TAG)`), one `@Test` method running the
> tables in the fixed order TS (table value 65536), TM (table 1048576), T0 (table 0), TSITE (no table value: site
> 1048576), TOVER (table 4194304); the names T64K/T1M/T_site/T_over above map to TS/TM/TSITE/TOVER. The work value
> W is 65536 for TS and 1048576 for all others. (2) Client configuration: `hbase.client.keyvalue.maxsize = 0`;
> `hbase.client.retries.number = 1` (instead of 0: a `DoNotRetryIOException` is never retried, so the outcome is
> the same, and a put is idempotent); `hbase.client.max.perrequest.heapsize` and `hbase.client.max.submit.heapsize`
> = 64 MiB, so the 4-put batch (≈ 4 × W bytes, above the 4 MiB default at W = 1 MiB) goes in one `multi` request.
> (3) The batch is run in **every** table (3 × (W − 31) + 1 × (W − 30), rows `r8000`–`r8003`), the Append steps only
> in TM (rows `r9000`, `r9001`; sizes 614,400 / 614,400 / 409,600 = W·600/1024 and W·400/1024). (4) Readings per
> put: operand (`estimatedSerializedSizeOf` of the client cell), outcome and the full exception text,
> `getMemStoreDataSize()` before and after; per table: `r.maxCellSize`, region count, a scan after
> `TEST_UTIL.flush` (row → value length), store-file bytes and count. (5) WAL size per put is **not** read in the
> unit tier (`AbstractFSWAL.getLogFileSize()` sums only rolled files, so it does not move per put); the WAL is
> measured in the cluster tier with `du` (A6). (6) **Every retained copy of the measured cell, traced before the
> freeze:** an accepted put is held once in the memstore (copied into an MSLAB chunk when ≤ 256 KiB
> (`hbase.hregion.memstore.mslab.max.allocation`), otherwise the decoded cell's own buffer), once in the WAL, and
> after the flush once in the HFile (VERSIONS = 1, so the flush writes one version per row). `MemStoreSize` data
> size counts the KeyValue length once per stored cell: **V + 27** for R = 5, F = Q = 1 (`KeyValue` length
> 8 + keyLen + V, keyLen = R + F + Q + 12; `Segment.getCellLength` = `getSerializedSize()`,
> `Segment.java:174-176`). An Append keeps the
> previous version in the memstore (applied with `store.add`, not upsert), so an accepted append adds the new
> cell's V' + 27 and the old version stays. A rejected request's RPC buffer and decoded `Put` exist only for the call
> (transient; the as-filed gap "not directly observable", unchanged). No other copy is on the measured path.
"""

AM['**B2f. Predictions.**'] = """
> **A3 (2026-12-10, stage-4 audit; B2f/B2g made exact, one prediction corrected from source).** (1) **Batch
> prediction corrected:** in a capped table **all four** batch puts are rejected and none is stored, not "3
> accepted, 1 rejected". `doBatchOp` calls `checkCellSizeLimit` for each mutation while building the array, before
> `region.batchMutate` (`RSRpcServices.java:1062`); the first over-limit put throws out of `doBatchOp`, and
> `doNonAtomicBatchOp` attaches that exception to **every** action of the batch (`RSRpcServices.java:993-1004`).
> The claim-relevant part is unchanged (the over-limit `r8003` is never stored); which of `r8000`–`r8002` are stored
> is **recorded only**. In T0 and TOVER all four are stored. (2) Append message: `Cell with size 1228831 exceeds limit
> of 1048576 bytes in region …` (S = 2 × 614,400 + 31, `HRegion.java:4109-4113`); RPC-check message:
> `Cell[<row>/f:q/LATEST_TIMESTAMP/Put/vlen=<V>/seqid=0] with size <V+31> exceeds limit of <L> bytes`
> (`RSRpcServices.java:973-976`). (3) Frozen bands, all exact unless stated (script `harness/analyze_unit.py`):
> V0 surefire `Failures: 0, Errors: 0`, START/END lines; V1 per table all lines present, one region, memstore
> never drops; K `r.maxCellSize` = 65536 / 1048576 / 0 / 1048576 / 4194304; P1 per put operand = V + 31 and accepted
> ⇔ (L ≤ 0 or operand ≤ L); P2 accepted memstore Δ = V + 27, rejected Δ = 0 (resolution 1 B: `MemStoreSize` is a
> byte counter); P3 rejection text as in (2); B batch: capped tables `r8003` not readable, memstore Δ = Σ(stored
> value + 27), each stored value equals its put's V; A (TM) `r9000` put Δ 614,427, append rejected with S =
> 1,228,831, Δ 0, value stays 614,400; `r9001` append accepted, Δ 1,024,027, value 1,024,000; F after the flush:
> rows = accepted puts + stored batch rows (+ 2 in TM), max value length = largest stored V (TS 65,505; TM and
> TSITE 1,048,545; T0 and TOVER 2,097,152), one store file whose bytes lie in [S, S + S/1000 + 64 KiB + 256 B ×
> rows] (S = Σ stored values; allowance: HFile block headers and 4-byte checksums per 16 KiB, index, file info and
> trailer, < 64 KiB fixed). (4) Verdict mapping, first match wins: invalid/missing line → Not confirmed (invalid);
> K fails → Not confirmed; a capped table stores an over-limit cell, keeps memstore bytes for a rejected put, or
> stores `r8003` → **Refuted — does not cap**; a capped table rejects an operand ≤ L → Refuted — caps (boundary
> shifted); a control table (T0, TOVER) rejects a write → Not confirmed; a rejection text other than (2) → Not
> confirmed (another check); TM `r9000` append accepted → Refuted — caps only on some paths (bypass); any other band
> fails → Not confirmed; all pass → **Confirmed — caps**.
>
> **A4 (2026-12-10, stage-4 audit; pre-freeze instrument check).** Before the freeze the same probe and scripts run
> once on another workload (`-Dcap.lsmall=8192 -Dcap.lmid=262144 -Dcap.lover=1048576 -Dcap.n=2`), so every band and
> the analyzer are tested end to end while no reading of the frozen workload exists.
"""

AM['**B3a. Environment and build.**'] = """
> **A5 (2026-12-10, stage-4 audit; runbook, B3a/B3c/B3e, plus the default value).** (1) No source build: the
> node's built 2.6.7 distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, environment.md §3) is copied to
> `<run>/hbase`; `$RUN` = `<run>/cluster/run`, rootdir `file://$RUN/tmp/hbase` (default `${hbase.tmp.dir}/hbase`,
> so WALs are `$RUN/tmp/hbase/{WALs,oldWALs}`), `HBASE_CONF_DIR/LOG_DIR/PID_DIR` under `$RUN`, `HBASE_HEAPSIZE=2G`,
> `HBASE_OPTS=-XX:+UseG1GC` (as filed), non-default ports (ZooKeeper 22181, master 26000/26010, RegionServer
> 26020/26030), `org.apache.hadoop.hbase.regionserver.RSRpcServices` logger at DEBUG (recorded only). (2) The
> JRuby `load.rb` is replaced by the same loop in Java, `harness/PutLoop.java` (compiled with `javac -cp $(hbase
> classpath)`, run as `hbase PutLoop <table> <V> <N> <rowStart> <class>` via `HBASE_CLASSPATH`): same puts, same
> client settings (`hbase.client.keyvalue.maxsize = 0`, retries 1), plus a DESC line (the table's
> `hbase.server.keyvalue.maxsize` value and region count) and a Get of every row of the class after its puts.
> Shell steps run from script files (`hbase shell -n <file>`). (3) Readiness = measure-lib `wait-log` for `Master has
> completed initialization`; stop = `stop-hbase.sh` + `wait-exit` on the JVM pid; end = `leftovers` on all ports.
> Scripted in `harness/cluster-run.sh`. (4) The online `alter` pass (B3e step 8) is run, in the site-0 phase, on table
> `csalt`. (5) **Added knob value, the default** (group A needs the default among the values): phase p4 with **no**
> site key (default 10,485,760) on table `csdef`: classes A–E, plus F = 10,485,729 (operand exactly 10 MiB) and
> G = 10,485,730 (operand 10 MiB + 1), N = 3 each, rows 500 / 600. Phases: p1 site 1048576 `cs1m`; p2 site 4194304
> `cs4m`; p3 site 0 `cs0` then `csalt`; p4 default `csdef`; a restart between phases.
"""

AM['**B3d. Observables and instruments.**'] = """
> **A6 (2026-12-10, stage-4 audit; B3b/B3d instruments made exact).** (1) `hbase.hregion.memstore.flush.size =
> 536870912` (512 MiB) in every phase, so no automatic flush happens during a table's workload (max 180 MiB in
> `csdef`; global memstore limit 0.4 × 2 GiB = 819 MiB): the WAL is not archived mid-table and the explicit flush
> writes one HFile. `hbase.master.logcleaner.ttl = 86400000`, so no WAL file is deleted during a phase. (2) WAL:
> `du -sb` of `WALs` and `oldWALs`, summed, before and after **each class** (2 s settle after the client exits;
> the WAL is synced before a put returns). (3) Stored cells: the client's Get of every row of the class (readable
> count, min/max value length). (4) Disk: after `flush`, the single store file's bytes (`stat`) and
> `hbase hfile -s` "Val length" count and max. (5) Memstore `/jmx` region `memStoreSize`: **recorded only** (the
> region metric is refreshed every 45 s, `MetricsRegionWrapperImpl` PERIOD, behind a 10 s `/jmx` cache; one 60 s
> poll per table); the exact memstore bands are in the unit tier. RS DEBUG `exceeds limit` lines: recorded only.
> `GC.heap_info` (optional as filed) is not taken.
"""

AM['**B3f. Predictions.** Let MB = MiB.'] = """
> **A7 (2026-12-10, stage-4 audit; B3f/B3g made exact, the default phase added).** Effective L: `cs1m` 1048576
> (site), `cs4m` 4194304 (site), `cs0` 0, `csalt` 1048576 (table value by alter), `csdef` 10485760 (default).
> Predictions: `cs1m` and `csalt` A, B accepted (20 each), C, D, E rejected (20 each); `cs4m`, `cs0` all accepted;
> `csdef` A–F accepted, G rejected (3). Frozen bands (script `harness/analyze_cluster.py`): V validity (site file
> value per phase, master ready, every client log present, one region, one store file after the flush, leftovers
> clean); K DESC value = `null` (`csalt`: `1048576`); C1 per class operand = V + 31 and accepted/rejected = N/0 or
> 0/N as predicted (exact); C2 rejection text `Cell[r<row>/f:q/…] with size <V+31> exceeds limit of <L> bytes` (the
> RPC check); C3 readable rows = accepted, each value length = V (exact); C4 WAL per class: rejected Δ ≤ 64 KiB
> (allowance for a non-workload WAL entry; none is expected), accepted N(V + 27) ≤ Δ ≤ N(V + 27 + 2048) + 1 MiB
> (WAL entry headers, a possible roll); C5 HFile "Val length" count = accepted cells (`cs1m`/`csalt` 40, `cs4m`/`cs0`
> 100, `csdef` 103) and max = largest accepted V (1,048,545 / 3,145,728 / 3,145,728 / 1,048,545 / 10,485,729), file
> bytes in [S, S + S/1000 + 64 KiB + 256 B × cells], S = Σ accepted V (`cs1m`/`csalt` 31,456,660; `cs4m`/`cs0`
> 157,285,180; `csdef` 188,742,367). Memstore and RS DEBUG lines recorded only. Mapping, first match wins: invalid →
> Not confirmed; K or site value wrong → Not confirmed; a capped table stores an over-limit cell (accepted or
> readable in an over-limit class, HFile max > L − 31 or count > accepted) or a rejected class grows the WAL beyond
> the allowance → **Refuted — does not cap** (if only `csalt` fails so and `cs1m` passes → the alter path of A1 is
> wrong: Confirmed (site path), A1 corrected); a capped table rejects an operand ≤ L → Refuted — caps (boundary
> shifted); a control class (`cs4m`, `cs0`, `csdef` A–F) rejected or not stored → Not confirmed (another cap binds);
> another rejection text → Not confirmed; any other band → Not confirmed; all pass → **Confirmed — caps**.
"""

for anchor, text in AM.items():
    i = s.find(anchor)
    if i < 0:
        sys.exit('anchor not found: ' + anchor)
    j = s.find('\n', i)
    s = s[:j + 1] + text + s[j + 1:]
open(P, 'w').write(s)
print('inserted', len(AM), 'amendment blocks')
