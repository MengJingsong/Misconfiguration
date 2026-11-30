#!/usr/bin/env python3
# Insert the dated stage-4 audit amendments (2026-11-25, before any reading) into a copy of the case file.
import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()
D = "2026-11-25, stage-4 audit, before any reading"
A1 = f"""> **S4-A1 ({D}; B2a, B2e — node and paths).** Run on `ms0640` (Utah m400, aarch64, 8 cores, 62 GiB).
> `WORK=/mydata/jingsong-cass-s4/o64/work`. `$WORK/c509` and `$WORK/c509-unbounded` are `cp -a` copies of
> `/mydata/s4/cassandra-base` (a built `cassandra-5.0.9` tree whose `src/java`, `tools/stress/src`, `tools/bin` and `conf`
> are md5-equal to the repository's `systems/cassandra/source/`, except the build-generated `conf/hotspot_compiler`); they
> replace the two `rsync` lines. The `sed` and `grep` on the unbounded copy run as written. Leftover checks use
> `ps -u $(id -un) -o pid=,args= | awk '/QueueProbe/ && !/awk/'` in place of `pgrep -f`. A run is aborted when `/mydata`
> has less than 3 GiB free.
"""
A2 = f"""> **S4-A2 ({D}; B2a JVM options, B2d item 2).** Every unit-tier JVM (stock and unbounded) also gets
> `'-XX:CompileCommand=exclude,org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter$DiskWriter.run'`.
> Reason: B2f's "live `Buffer` = 3" and "`heapDeltaMiB` ≈ 2·S·k" assume that the `DiskWriter`'s local `b` (:216) keeps
> buffer B1 reachable while the listener blocks at :225. After the loop at :222-223, `b` is dead: HotSpot's interpreter
> still reports such a local as a GC root, but a JIT/OSR-compiled `run` (likely at S=64, where the loop runs about 60,000
> times) need not, so the reading would depend on JIT timing rather than on the hand-off (A3, "Stale local reference").
> Keeping `run` interpreted measures the worst case that B1 bounds (B1 held by the disk writer, B2 by the producer). It
> does not touch the producer, `put` or the queue. Not applied to B3, which runs the shipped tool as it is.
"""
A3 = f"""> **S4-A3 ({D}; B2d item 4, B2f `free` row).** In `free` mode the probe prints `heapUsedMiB` without a GC. "Peak
> heap-after-GC" is read from `gc.log`: the after-value `Y` of every `Pause Full (Heap Inspection Initiated GC) X->Y` line
> (one per `jmap -histo:live` sample, every 2 s); the reading is max `Y` over the run minus the run's `BASE heapMiB`. The
> bound `2·S·k (+10 %)` uses `k` from the same S's `stall` run.
"""
A4 = f"""> **S4-A4 ({D}; B2g, added row and a definition).** B2f's range for `k` ([1.2, 3.0]) estimates A2's
> heap/serialized factor; it is not part of B1. Added row: *Stock stall: everything in row 1 holds, but `k =
> heapDeltaMiB/(2S)` lies outside [1.2, 3.0]* → claim confirmed (row 1); the measured `k` is recorded as a finding (A2's
> estimate wrong). Row 1's "∝ S" means both ratios of B2f's relations lie in [3.2, 4.8].
"""
A5 = f"""> **S4-A5 ({D}; B3a, B3d, B3e — paths and lookups).** The build puts Byteman at
> `$WORK/c509/build/lib/jars/byteman-4.0.20.jar` (environment.md §4), not under `build/test/lib/jars/`, so the `ls` in
> B3a finds nothing as written; `BYTEMAN` is set to that path. `WORK` is as in S4-A1. The PID lookup in B3d and the
> leftover checks use `ps -u $(id -un) -o pid=,args= | awk '/org.apache.cassandra.stress.CompactionStress/ && !/awk/'`
> (the newest PID) in place of `pgrep`. The contingency of B3g row 3 (10 s delay) uses `$WORK/slow-diskwriter-10s.btm`,
> the same rule with `10000L`.
"""
A6 = f"""> **S4-A6 ({D}; B3f, B3g — reading rules).** (i) In runs 1–3 each sample's `Total` swings between the fixed
> overhead and overhead plus two buffers as the buffers fill, so "P flat after the first 2 samples (±10 %)" is judged on
> the trend: drop the first 2 samples, split the rest into a first and a second half by time; the second half's maximum
> `Total` must not exceed the first half's by more than 10 %. A stock run that fails this shows "P grows with GB written"
> (B3g row 2). (ii) B3g row 1's "P ∝ S" means `P(16) < P(64) < P(128)` with B3f's two difference ranges; if both
> differences are positive and `(P(128)−P(16))/(P(64)−P(16))` lies in [1.75, 2.92] (112/48 ± 25 %) but the absolute
> differences fall outside B3f's k-derived ranges, row 1 still applies and the implied `k` is recorded as a finding (as
> S4-A4). (iii) "`inPut.txt` > 0 in at least 50 % of samples" counts lines with a value ≥ 1 over all lines of the run.
"""
A7 = f"""> **S4-A7 ({D}; B2e — the PID that `jmap` reads).** `JPID=$!` is the PID of `timeout`, not of the JVM, so
> `jmap -histo:live $JPID` would fail and `histo.txt` would stay empty. `jmap` is given the JVM's PID from the probe's
> first output line (`PID=<n>` in `out.txt`, waited for); `kill -0 $JPID` and `wait $JPID` keep using the `timeout` PID.
"""
def ins_after(t, anchor, block):
    i = t.index(anchor); j = i + len(anchor)
    assert t.count(anchor) == 1, anchor
    return t[:j] + "\n" + block + t[j:]
t = ins_after(t, "`-Xms2g -Xmx2g -XX:+UseG1GC -Xlog:gc:file=$RUN/gc.log $JOPTS -Dcassandra.logdir=$RUN -Dlogback.configurationFile=$WORK/c509/conf/logback-tools.xml`.\n", A1 + "\n" + A2)
t = ins_after(t, "- `datadb-count.txt`.\n", A7)
t = ins_after(t, "observable;\nthe parked state stands in for it.\n", A3)
t = ins_after(t, "| `currentSize` at block ≤ S·2^20 | Mis-trace of the size check (:110); revisit A3. |\n", A4)
t = ins_after(t, "`$WORK/lib/`.\n", A5)
t = ins_after(t, "`OutOfMemoryError` before writing 1 GiB.\n", A6)
open(dst, "w").write(t)
