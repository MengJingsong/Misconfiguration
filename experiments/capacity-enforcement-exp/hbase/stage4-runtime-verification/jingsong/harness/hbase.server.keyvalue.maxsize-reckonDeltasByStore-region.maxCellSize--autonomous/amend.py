#!/usr/bin/env python3
"""Order 76: insert the audit amendments A1-A6 (2026-12-09, stage-4 audit, before any reading of run 1) into
case-amended.md, each right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

RUN = '/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize-run1'
AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-09, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `-pl hbase-server -am install` would put the case build into the shared `~/.m2`, which already holds the node's
> 2.6.7 build). The probe is added to the per-case copy made by `copy-source.sh` (`""" + RUN + """/src`, node `pc75`)
> and run with Maven online: `mvn -B -pl hbase-server test -Dtest=TestAppendCellSizeCap -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dcap.out=<readings file>` (harness `unit-run.sh`; output under `""" + RUN + """/unit/`
> instead of `/mydata/hbase-s4/`). The surefire JVM keeps the module default `${hbase-surefire.argLine}`
> (`-Xmx2200m -Xms1000m`; the pre-freeze instcheck printed these arguments and `maxMemory` 2,051,014,656 B); no
> `-DargLine`. Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code. B2e step 4 (remove
> `target/test-data`) is done by the run folder's trim at the end.

"""
AM['**B2f. Predictions.**'] = """> **A2 (2026-12-09, stage-4 audit, before run 1) — B2c–B2e probe.** The as-filed class is replaced by the harness
> file `TestAppendCellSizeCap.java`: same package (so `region.maxCellSize` is readable), same workload
> (`createRegionAndWAL`, `region.append(new Append(r).addColumn(f, q, new byte[d]))` up to `max` times, stop at the
> first `IOException`), same knob values U0–U6 and the same `CAP` fields. Changes, none of which touches the claim:
> - JUnit 5 form (`@Tag(RegionServerTests.TAG)`, `@Tag(SmallTests.TAG)`, `org.junit.jupiter.api.Test`), as the
>   HBase 2.6.7 test classes are written (lesson of order 2), instead of `@Category` + `HBaseClassTestRule`; one
>   `@Test` method runs the arms in the fixed order u0…u6, put, so the readings file has one line per arm.
> - Each `CAP` line also prints `d`, `max` and `nfiles` (`getStorefilesCount()` after the flush); lines also go to
>   `-Dcap.out`. The `put` arm catches an `IOException` and prints it instead of failing the test.
> - `-Dcap.d` / `-Dcap.max` (defaults 1000 / 400 = the frozen workload) exist only so that the pre-freeze instcheck
>   runs another workload (d = 3000, max = 40) and no reading of the frozen workload exists before the freeze.
> - **Every copy of the measured cell traced** (lesson of the last Hadoop batch). The claim's quantity is the size of
>   one stored cell, not a heap total, so no heap-total band is set. The merged cell exists as: (1) the transient
>   `byte[old+delta]` built before the check, also on a rejected append (`HRegion.java:4098-4104`; not measured, as
>   filed); (2) memstore: the Append path applies cells with `delta = false` (`HRegion.java:3742`, `5162-5170`), i.e.
>   `store.add`, never `upsert`, so **every version stays in the memstore** until the flush and the memstore data size
>   is Σ over all successful appends of `Segment.getCellLength = getSerializedSize() = 23 + valueLen`
>   (`Segment.java:174-176`; the compared size adds 4); (3) one WAL entry per append; (4) after `flush(true)` of a
>   VERSIONS = 1 family only the newest version is written, one HFile with one cell; (5) the Get result. B2f bands use
>   (2), (4) and (5) exactly.
> - The `put` arm tests A3's scope note (`HRegion.put` is not size-checked in HRegion; RPC Puts are checked by
>   `RSRpcServices.checkCellSizeLimit` with the same key), not B1's claim on Appends: **recorded only**.

"""
AM['**B2h. Controls.**'] = """> **A3 (2026-12-09, stage-4 audit, before run 1) — B2f/B2g frozen bands and verdict mapping** (replace "≈" and
> "±2%"; script `analyze_unit.py`, frozen with this file; d = 1000, max = 400). Per arm, L = 0 / 4096 / 65536 /
> 262144 / 65536 / 0 / 10485760 for u0…u6; `K = min(400, floor((L−27)/1000))` for L > 0, else 400; an arm is
> *capped* when L > 0 and `floor((L−27)/1000) < 400` (u1–u4). All instruments are exact integers (resolution 1 B /
> 1 count; no JVM noise enters: no heap reading is banded).
> - **B0** (knob reached the operand): printed `maxCellSize == L`.
> - **B1** `ok == K`: u0/u5/u6 400; u1 4; u2/u4 65; u3 262.
> - **B2** `valueLen == 1000·ok` and `storedSize == valueLen + 27`: u0/u5/u6 400,000 / 400,027; u1 4,000 / 4,027;
>   u2/u4 65,000 / 65,027; u3 262,000 / 262,027.
> - **B3** (disallow branch, direct): capped arms fail with `DoNotRetryIOException: Cell with size S exceeds limit of
>   L bytes in region …` with `S = 27 + 1000(K+1)` (u1 5,027; u2/u4 66,027; u3 263,027) and L exact; other arms
>   `fail=none`.
> - **B4** (memstore heap accounting, A2 item 2) `memstore == Σ_{k=1..ok}(23 + 1000k)`: u0/u5/u6 80,209,200; u1
>   10,092; u2/u4 2,146,495; u3 34,459,026 (exact; the instcheck matched this formula to the byte at d = 3000).
> - **B5** (disk) `nfiles == 1` and `valueLen ≤ storefiles ≤ valueLen + 65,536` (one HFile holding one cell; fixed
>   HFile overhead — trailer, file info, root index, ROW bloom chunk — read 4,944–4,972 B in the instcheck).
> - Validity: surefire `Tests run ≥ 1, Failures 0, Errors 0`; every arm line present and parsable with d = 1000,
>   max = 400. `put`: recorded only (A2).
>
> Verdict mapping (B2g rows; first match wins): (1) validity fails, or a line is missing/malformed/NA → **Not
> confirmed** (invalid run); (2) B0 fails → **Not confirmed** (row "maxCellSize printed differs"); (3) a capped arm
> stores `valueLen > L − 27`, or `ok > K`, or is never rejected → **Refuted**, effect *does not cap* (rows "storedSize
> > L"); (4) a capped arm is rejected before K → **Refuted** as stated in B1, effect *caps* (row "Failure earlier than
> K"); (5) a control arm (u0/u5/u6) stops before 400 → **Not confirmed** (row "U0 also stops early"); (6) a capped
> arm's failure is not the HRegion message → **Not confirmed** (row "fail message lacks in region"); (7) any other
> band (B2, B3 values, B4, B5) fails → **Not confirmed**; (8) all pass → **Confirmed**, effect *caps* (rows "ok and
> valueLen match" + "U0/U5/U6 grow to 400,000 while U1–U3 stop at K").

"""
AM['**B3b. Knobs.**'] = """> **A4 (2026-12-09, stage-4 audit, before run 1) — B3a environment.** No source build or `mvn install` (shared
> `~/.m2`): the node's distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, built 2026-12-07 with
> `-Dhadoop.profile=3.0`) is copied to `""" + RUN + """/hbase` and run from there. Paths `/mydata/hbase-s4/run/…`
> become `""" + RUN + """/cluster/<mode>/…` (mode `instcheck` before the freeze, `run` for run 1): a per-mode copy of
> `conf/` with `hbase.tmp.dir` = `<mode>/tmp` (so `hbase.rootdir` = `file://<mode>/tmp/hbase` and the ZooKeeper data
> dir follow it), `hbase.cluster.distributed=false` and `hbase.unsafe.stream.capability.enforce=false` as shipped,
> and non-default ports (ZooKeeper 22181, master 26000/26010, RegionServer 26020/26030). `HBASE_HEAPSIZE=2G`,
> `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` are exported by the script (same effect as the `hbase-env.sh`
> lines); GC is `bin/hbase`'s JDK 8 default (CMS; no reading depends on it). Standalone `start-hbase.sh` /
> `stop-hbase.sh` (they need no ssh in standalone mode); readiness is measure-lib `wait-log` on `Master has completed
> initialization` (phase 2: only a line written after the restart), the stop waits for the JVM itself (measure-lib
> `wait-exit`) and `jps` is replaced by measure-lib `leftovers`. `AppendLoop` is the harness file of that name
> (A5), compiled with `javac -cp "$(hbase classpath)"` and run as `bin/hbase AppendLoop <table> <d> <max>` with
> `HBASE_CLASSPATH` = the client dir, so it reads the run's `conf/` (ZooKeeper port). The HRegion logger is set to
> DEBUG in `conf/log4j2.properties` (B3d "optional" made standard). The whole of B3e runs as one script,
> `cluster-run.sh <mode>`.

"""
AM['**B3f. Predictions.**'] = """> **A5 (2026-12-09, stage-4 audit, before run 1) — B3d/B3e observables and steps.**
> - `AppendLoop` prints, before the loop, `DESC table=<t> value=<v>`: the table descriptor's
>   `hbase.server.keyvalue.maxsize` read with `Admin.getDescriptor` (the knob as set; `describe` output is kept as a
>   record). Otherwise it is the as-filed client (retries 1, `setReturnResults(false)`, Get of `r/f:q` after the loop).
> - **No `major_compact`; flush only.** Reason (from source, not from a reading): a flush of a VERSIONS = 1 family
>   already writes only the newest version (the flush scanner applies the family's max versions), so after
>   `flush '<t>'` the store holds one HFile with one cell; a major compaction would leave the compacted-away files in
>   the store directory until the CompactedHFilesDischarger chore runs (~2 min; lesson of order 33), so a `du` right
>   after it would count them. Disk reading per table: the regular files in `<rootdir>/data/default/<t>/<region>/f/`
>   (their count, `stat -c %s` bytes) and `hbase hfile -s -f file://<f>`, block "Val length", line `max`.
> - Memstore (`memStoreSize` region metric from `/jmx` on the master info port 26010; standalone = one JVM): **recorded
>   only**. The region metric is refreshed every 45 s (`MetricsRegionWrapperImpl.PERIOD`) and `/jmx` caches 10 s, so
>   it is sampled every 5 s for 60 s after each table's appends and all samples are kept. WAL `du -sb` before/after
>   each table and the RS DEBUG `Cell with size` lines: **recorded only** (the client's exception text, which carries
>   the server frame `reckonDeltasByStore`, is the banded disallow evidence).
> - Step order as filed: phase 1 `t_256k`, `t_1m`, `t_def`, `t_off` (each: WAL du, appends, memstore samples, flush,
>   store files + `hbase hfile -s`, WAL du); then `alter 't_1m'` to 262144 and `AppendLoop t_1m 10000 5` (no flush);
>   stop; add the site property 262144; start; `create 't_site','f'`, `disable`/`drop`/re-`create 't_off'` (table
>   value 0); `t_site` and `t_off` as each phase-1 table; stop; leftovers.
> - Pre-freeze instcheck (`cluster-run.sh instcheck`): the same script on other tables and limits (d = 10,000,
>   max = 12; `i_64k` 65536, `i_def`, `i_off` 0; alter `i_64k` to 32768 then 3 appends; site 32768: `i_site`, `i_off`).

"""
AM['**B3h. Controls.**'] = """> **A6 (2026-12-09, stage-4 audit, before run 1) — B3f/B3g frozen bands and verdict mapping** (replace "≈";
> script `analyze_cluster.py`, frozen with this file; d = 10,000). Steps and expected values (`K = min(max,
> floor((L−27−V0)/d))`, 0 if `27 + V0 + d > L`; V0 = value stored before the step, 0 except the alter step):
>
> | Step | DESC value | L | max | ok = K | valueLen | failure S / L | HFile Val max |
> |---|---|---|---|---|---|---|---|
> | p1 `t_256k` | 262144 | 262144 | 150 | 26 | 260,000 | 270,027 / 262144 | 260,000 |
> | p1 `t_1m` | 1048576 | 1048576 | 150 | 104 | 1,040,000 | 1,050,027 / 1048576 | 1,040,000 |
> | p1 `t_def` | null | 10485760 | 150 | 150 | 1,500,000 | none | 1,500,000 |
> | p1 `t_off` | 0 | 0 | 150 | 150 | 1,500,000 | none | 1,500,000 |
> | alter `t_1m` | 262144 | 262144 | 5 | 0 | 1,040,000 (V0) | 1,050,027 / 262144 | — |
> | p2 `t_site` | null (site 262144) | 262144 | 150 | 26 | 260,000 | 270,027 / 262144 | 260,000 |
> | p2 `t_off` | 0 | 0 | 150 | 150 | 1,500,000 | none | 1,500,000 |
>
> Bands (all exact integers or strings; resolution 1 B / 1 count): **C0** DESC value as in the table; **C1** `ok`;
> **C2** `valueLen` (client Get); **C3** capped steps: the exception text contains
> `org.apache.hadoop.hbase.DoNotRetryIOException`, `Cell with size S exceeds limit of L bytes in region` with S and L
> as in the table, and the server frame `reckonDeltasByStore`; other steps `fail=none`; **C4** (not the alter step)
> after the flush exactly one store file, `hbase hfile -s` Val length `max` = valueLen, and
> `valueLen ≤ file bytes ≤ valueLen + 65,536` (fixed HFile overhead read 4,948–4,972 B in the instcheck).
> Validity: every step's DESC and APPEND lines present and parsable; measure-lib `leftovers` clean at the end.
> Recorded only: memstore samples (expected Σ_{k=1..ok}(23 + 10,000k): 3,510,598 / 54,602,392 / 113,253,450 B for
> ok = 26 / 104 / 150), WAL du, RS DEBUG lines.
>
> Verdict mapping (B3g rows; first match wins): (1) validity fails or a reading is missing/malformed/NA → **Not
> confirmed** (invalid run); (2) C0 fails → **Not confirmed** (knob not as set; row "check whether describe shows
> the value"); (3) a capped step stores `valueLen > L − 27` (client Get or HFile max; alter step: `valueLen > V0`), or
> `ok > K`, or is never rejected → **Refuted**, effect *does not cap* (rows "Any capped table stores a value > L −
> 27", "Capped tables also reach 1.5 MB"); (4) a capped step is rejected before K → **Refuted** as stated in B1,
> effect *caps*; (5) a control step (`t_def`, `t_off` p1/p2) stops before 150 → **Not confirmed** (row "t_off also
> stops early"); (6) a capped step's failure is not the HRegion message (e.g. `Cell[…]`) → **Not confirmed** (row
> "Failure text is Cell[...]"); (7) any other band fails → **Not confirmed**; (8) all pass → **Confirmed**, effect
> *caps* (rows "HFile max Val length and du follow L", "t_site stops at 26 … t_off does not", "After alter …").

"""


def main():
    p = sys.argv[1]
    s = open(p).read()
    for head, text in AM.items():
        assert s.count(head) == 1, head
        s = s.replace(head, text + head)
    open(p, 'w').write(s)


if __name__ == '__main__':
    main()
