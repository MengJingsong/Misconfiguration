# B6 stage 2 — running notes (resume aid)

- 2026-12-08 23:58:22 EST session node: freeze check OK (sha256 4bb72d6f…, = stated).
- 2026-12-08 21:56 MST (pc99 clock): node lock taken on pc99, owner line
  "jingsong-hbase-oom B6 hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap Tue Dec  8 09:56:01 PM MST 2026".
  Before: no java process, no listener on 2181/16000-16030.
- Run folder: pc99:/mydata/jingsong-oom-hbase/B6/ (harness/, runs/<RUN>/, dist-patched/, batch.log).
- 2026-12-08 22:00–22:05 MST: harness written (repo `harness/`, node copy `/mydata/jingsong-oom-hbase/B6/harness/`, classes in
  `harness/classes`); intervention build `build-patched.sh` → `/mydata/jingsong-oom-hbase/B6/dist-patched` (hbase-server jar
  sha256 ced028f2…, base c28a65af…; 9 RSRpcServices*.class replaced; javap: 0 calls to isRetryImmediatelySupported vs 1 in base).
  Harness fix (not a design change): javac classpath needs `lib/client-facing-thirdparty/*` too (slf4j, yetus annotations).
- Batches run via `batch.sh <spec>` detached (`setsid -f nohup`), driver PID in `/mydata/jingsong-oom-hbase/B6/DRIVER.pid`,
  log `batch.log`, per run `runs/<RUN>/` (run.log, endpoint.txt, attacker.log, probe.log, jmx.jsonl, jstat.log, nmt.log, logs/).
- 22:05 first run cal-1000 started (driver PID 4140666).
- 22:02–22:06 (pc99 clock, MST) cal-1000 done: survived, response 1,048,613,890 B delivered (1,000 results), B0 = 36.9 MB live.
  IPC /jmx values are cached ~10 s (metrics period) → amendment A1 (D3-hold diagnostic) written 22:12 before its run.
  Harness fixes: endpoint OOM grep matched `-XX:OnOutOfMemoryError` → now `java.lang.OutOfMemoryError`; leftover check prints what.
- 22:14 batch spec-s.txt started (d3-hold, cal-1500, cal-2000, ts/cs/is ×3 interleaved, diag).
- 22:07–22:10 d3-hold (A1): D3 CONFIRMED. During the 40-s hold nettyDirectMemoryUsage 24.0 → 1,028.0 MiB (+1,004 MiB ≈ the
  1,048,613,890-B response), NMT Internal 31 → 1,179 MB(KB 155,235 → 1,179,261), RSS +1.0 GiB; JDK BufferPool direct flat
  at 121.2 MiB (D2 pool); after the drain all back (nettyDM 28.0, Internal 155,211 KB, RSS −1,000 MiB).
- cal-1500 survived (1,572,904,500-B cell block delivered). cal-2000: heap build completed (heap used 1,974 MiB), then the
  Netty write copy failed: `OutOfDirectMemoryError: failed to allocate 2097227896 byte(s) of direct memory (used: 29360974,
  max: 2075918336)` in RS-EventLoopGroup (O3); RS up, probe 100 %, attacker got no response (hung to the 300-s timeout).
- ts-1 (22:23): RS SIGKILLed at +5.0 s (`Killed` in .out; no kernel OOM line, systemd-oomd inactive → the JVM's
  OnOutOfMemoryError kill -9). The JVM's own "# java.lang.OutOfMemoryError" lines are not in .out (stdio-buffered tty, lost
  to the kill). Its gc-rs.log was OVERWRITTEN by the `hbase zkcli delete` JVM that hbase-daemon.sh cleanAfterRun starts with
  the same HBASE_REGIONSERVER_OPTS → harness fix: -Xloggc:gc-rs-%p.log (+ symlink gc-rs.log) from is-1 on.
- Incident: run.sh was replaced in place (scp) while cs-1 was in its 120-s tail; the running bash re-read a shifted
  offset and ran the tail twice (an extra "attacker ended (exit 127)" line, 240-s tail). cs-1's attack phase had already
  finished (control response delivered at +1.0 s); its readings stand. From now on scripts are replaced with cp+mv only.
- cs-1: 100 results + 2,300 MultiActionResultTooLarge, cell block 104,860,300 B, responseTooLarge K = 106,593,178, RS up.
- hprof-stacks.py (thread stacks + thread obj ids from the dump) added to dump-analyze.sh, tested on a jrunscript dump.
- S arm done 23:02 (batch spec-s.txt): T-S ts-1/2/3 RS SIGKILLed at +5.0/+5.0/+6.0 s; DIAG at +7.6 s with hprof
  (2,103,961,253 B, sha256 aa331f4dff0c49d2, deleted after analysis). C-S cs-1/2/3 and I-S is-1/2/3: 100 results + 2,300
  MultiActionResultTooLarge, 104,860,300-B cell block, RS up, probe 100 %.
  DIAG dump: OOM stack HeapByteBuffer.<init> ← ByteBuffAllocator.allocateOnHeap:297 ← allocateOneBuffer:292 ←
  ByteBufferListOutputStream.allocateNewBuffer:61 ← write:151 ← KeyValue.write ← KeyValueCodec encoder ←
  CellBlockBuilder.encodeCellsTo:187 ← buildCellBlockStream:223 ← ServerCall.setResponse:308 ← CallRunner.run:160 (handler
  thread; responseTooLarge WARN in the same run from RpcServer.default.FPBQ.Fifo.handler=29,queue=2,port=16020).
  30,557 heap byte[66,560] (2,033,873,920 B) + 1,860 direct; one ByteBufferListOutputStream with allBufs 32,417 (≈ 2,057
  Gets encoded); 2,408 Result, 2,401 RegionScannerImpl; NettyServerCall id 1 retryImmediatelySupported=false.
  (jhat /histo/ parse and Thread.name query returned nothing: harness defect, not rerun.)
- 23:02 batch spec-b.txt started (b-4g k=4, b-8g k=7, b-16g k=13; N=1,900); next spec-d.txt (T-D/C-D/I-D ×3).
- B search (23:02–23:14): b-4g k=4 RS killed +9.6 s; b-8g k=7 +17.6 s; b-16g k=13 +37.7 s (all full heap after Full GC).
- 23:14 batch spec-d.txt started (driver 17437). td-1: RS killed +70.9 s, live heap after Full GC 29,408.6 MiB = capacity,
  worst-60-s STW 59.1 s, 30/30 connections EOF, probe 3 OK / 238 ERR after the multi.
- D arm done 23:50: T-D 3/3 exit +70.9/+71.4/+74.4 s; C-D 3/3 and I-D 3/3 survive (30 × 100 results + 1,800 refusals).
- 23:51 cleanup: no HBase/ZK/harness JVM, no listener, no b6-rs scope; dist-patched (406 MB) and patch-build/out deleted;
  /mydata/jingsong-oom-hbase/B6 = 53 MB (logs, harness, excerpts); node lock released (owner line was ours).
- §3/§4, Summary and header rows filled; freeze hash rechecked unchanged (4bb72d6f…). STAGE 2 COMPLETE.
