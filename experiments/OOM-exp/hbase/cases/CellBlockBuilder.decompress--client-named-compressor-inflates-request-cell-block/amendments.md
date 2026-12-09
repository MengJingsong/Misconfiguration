# B3 — amendments after the freeze (stage 2)

Each amendment is dated and written before the readings it affects; the frozen §1–§2 are unchanged.

## A1 — 2026-12-09 ≈ 05:52 UTC: matched control payload = valid KeyValue cells (harness defect fix)

- **Evidence (R0, before any control-arm reading).** The frozen control payload (`DefaultCodec` over L raw bytes of
  `java.util.Random(219)`, C_ctl = 2,088,930 B, L = 2,088,284 B) was inflated on the event loop and dispatched as
  designed, but the handler then echoes the request's cell scanner into the `GetServerInfo` response
  (`ServerCall.setResponse(ServerCall.java:308)` → `CellBlockBuilder.buildCellBlockStream(:223)` → `encodeCellsTo(:186)`
  → `KeyValueCodec$ByteBuffKeyValueDecoder.advance`), the raw random block fails to decode as a KeyValue
  (`IllegalArgumentException: Overflow when reading key length … length=-314192452`, RS WARN at 05:48:11), and **no reply
  is sent**: the R0 control connection waited 120 s with no answer. The frozen prediction "every frame answered `OK`" can
  therefore not be met by that payload; it is a harness defect, not a property of the path under test.
- **Change.** The control payload's inflated bytes are a valid `KeyValueCodec` cell block: cells with row `r<i>`, family
  `f`, qualifier `q`, ts 1, type Put and a value of up to 65,536 random bytes from `java.util.Random(219)`, encoded with
  HBase's own `KeyValueCodec` encoder; the inflated length L is adjusted until the `DefaultCodec`-compressed length is
  within ± 0.1 % of C (`CellBomb --make ctlkv`). Same header, same compressor, same frame size ± 0.1 %, inflates to
  ≈ 2.09 MB, as frozen. The bomb, the arms, budgets, predictions and outcome rows are unchanged.
- **Consequence noted (not a design change).** A request whose cell block decompresses to ≤ `MAX_ARRAY_SIZE` is echoed back
  (re-encoded and recompressed) in the `GetServerInfo` response; for the 2 MB control this is a few MB of short-lived heap.
- **R0 rerun.** R0's control part is invalid under the old payload; R0 is rerun once from a clean start as **R0b** (bomb,
  then the A1 control), the one rerun the stopping budget allows for an invalid run. R0's bomb readings stand as recorded.

## A2 — 2026-12-09 ≈ 06:03 UTC: per-JVM instrument files and a VM-output copy (instrument fix; applies from T-2G-3)

- **Evidence (T-2G-1, the first run that reached the endpoint).** (a) After the RS died, the shipped
  `hbase-daemon.sh` `cleanAfterRun` (`bin/hbase-daemon.sh:98-110`) started `hbase zkcli delete <znode>` with
  `HBASE_OPTS="$HBASE_OPTS $HBASE_REGIONSERVER_OPTS"`, so that short JVM inherited `-Xloggc:$R/logs/gc-victim.log` and
  **overwrote the RS's GC log** (the file left holds a ParallelGC `zkcli` JVM). (b) The VM's own OOM text
  (`java.lang.OutOfMemoryError: Java heap space`, `Dumping heap …`, `# -XX:OnOutOfMemoryError="kill -9 %p"`,
  `Executing /bin/sh -c "kill -9 <pid>"`) is **not in the RS `.out`**: the outer `nohup` shell of `hbase-daemon.sh` holds
  the `.out` on a non-append descriptor at offset 0 and its `Killed` / `kill: … No such process` lines overwrite the
  JVM's lines (345 bytes left). This also explains phase-1 stage 4's "only `Killed` in the `.out`" (§1.3).
- **Change (instrument flags only, no effect before the failure, shipped scripts untouched).** The victim's
  `HBASE_REGIONSERVER_OPTS` (or `HBASE_MASTER_OPTS` in arm M) use `-Xloggc:$R/logs/gc-victim-%p.log` (per-pid file, JDK 8
  expands `%p`), and add `-XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/vm-victim-%p.log`, which
  copies the VM's tty output, including all of the lines above (checked on a 16 MiB toy JVM on pc82, ≈ 06:02 UTC). The
  endpoint check reads that file as well as the `.out`. The design's instruments, arms and predictions are unchanged.
- **Runs affected.** T-2G-1 and T-2G-2 ran without it (their V5 evidence is the HPROF trace with
  `java.lang.OutOfMemoryError.<init>` on the event-loop thread, the dump arrays, the SIGKILL `Killed` line and the
  process exit; their old-generation trend is from `jstat` only). Every later run has it.
