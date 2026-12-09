# B9 stage 2 — running notes (resume aid)

- 2026-12-09 02:40:03 EST session node: freeze check OK (sha256 36188f82…, = stated).
- 2026-12-09 00:38:49 MST (pc99 clock): node lock taken on pc99, owner line
  "jingsong-hbase-oom hbase:B9 hbase.server.scanner.max.result.size--tripped-multi-cap-adds-stringified-exception-per-action Wed Dec  9 12:38:49 AM MST 2026".
  Before: no java process, no listener on 2181/16000-16030; /mydata 688 GB free; 125 GiB RAM, 8 GiB swap.
- Run folder: pc99:/mydata/jingsong-oom-hbase/B9/ (harness/, runs/<RUN>/, dist-patched/, dist-diagb/, batch.log).
- 00:40–00:44 MST harness written (repo `harness/`, node copy `/mydata/jingsong-oom-hbase/B9/harness/`, classes in `harness/classes`);
  patched builds `build-patched.sh patched|diagb` → `dist-patched` (hbase-server jar sha256 d85d2a4f…), `dist-diagb` (4b50d8ac…),
  base c28a65af…; javap buildException calls in doNonAtomicRegionMutation: base 2, patched 1, diagb 2 (one is inside the
  `sizeIOE == null` branch, i.e. once per region action). Patched sources (rel/2.6.7 + the .diff) on the node only.
- Batches: `batch.sh <spec>` detached (`setsid -f nohup`), driver PID in `/mydata/jingsong-oom-hbase/B9/DRIVER.pid`, log `batch.log`;
  each run runs a private copy `runs/.run-<RUN>.sh`; per run `runs/<RUN>/` (run.log, endpoint.txt, attacker.log, probe.log,
  jmx.jsonl, jstat.log, nmt.log, jstack.log, logs/ incl. rs-vm-<pid>.log and gc-rs-<pid>.log).
- 00:45–00:49 cal-500k (spec-cal1.txt): RS up 120 s; resolved RS heap: MaxHeapSize 2,147,483,648, CMS+ParNew, NewSize 703,922,176,
  OldSize 1,407,909,888; B0 = 36.5 MB live; 6 stock rounds (≈ 25 s apart, client-side bound), responsesize 481,769,596 per round
  (= 104,860,300 cells + 376,909,296 pb = 753.97 B per refused action); probe 597/597 OK; harness OK.
- 00:50 batch spec-s.txt started (cal-1m, ts/cs/is ×3 interleaved, diag, raw-s, optional diag-b, i2-s).
- cal-1m (00:50–00:52): loop COMPLETED (responseTooLarge & TooSlow, processing 13,954 ms, responsesize 858,769,596 = cells +
  753,909,296 pb), then rs-vm log "# java.lang.OutOfMemoryError: Java heap space" + "Executing kill -9", RS gone +23.6 s (O1b
  candidate, serialization). Harness defect: -XX:LogFile %p expands to "pid<N>", so the rs-vm.log symlink and the endpoint
  grep pointed at rs-vm-<N>.log (missing). Fixed in run.sh (cp+mv) at 00:53 for runs from cs-1 on; cal-1m and ts-1 (already
  running with its private copy) get their symlink repaired by hand and their endpoint VM lines re-extracted.
- S batch readings to 01:26: T-S ts-1/2/3 RS killed (VM "Java heap space" + kill -9) at +34.2/+79.9/+22.1 s, no
  responseTooLarge (loop not completed); C-S cs-1/2/3 alive, 13 rounds each, responsesize 293,269,595 (= cells +
  188,409,295 pb, 753.9 B per refusal); I-S is-1/2 alive (6 rounds, responsesize 257,741,743 = cells + 152,881,443 pb,
  61.2 B per refusal), **is-3 died at +96 s (Java heap space) in round 6**. DIAG: RS gone +38.2 s, hprof 1,881,306,224 B
  (sha256 801727f9f38cb04e, deleted after analysis): OOM raised by `regionserver/pc99:16020` (report thread rendering the
  MultiRequest via TextFormat in MonitoredRPCHandlerImpl.generateCallInfoMap), handler in the refusal loop at 831,620 pairs.
- 01:28–01:30 amendment A1 written (amendments.md): new co-resident holder D10; I-S expanded to 6; diagnostic patch R
  (diag-r.diff, build-render.sh → dist-render 9f69b03a…, dist-patched-render 42c0e1f5…); TR-S ×3, IR-S ×3, TR-D ×1
  (+ IR-D if any I-D fails). run.sh gained BUILD=render|patchedrender (cp+mv).
- 01:31 chain.sh started (CHAIN.pid): after spec-s.txt finishes → spec-s2.txt (is-4..6, tr-s-1..3, ir-s-1..3) →
  spec-b.txt → spec-d.txt (+ tr-d-1 appended).
- 01:26–01:38: raw-s RS killed +227.4 s (Java heap space) after GC thrash (128 Full GCs, worst 60 s stopped 54.8 s), raw
  request 27,886,420 B = 11.15 B/action; diag-b: loop done in 374 ms (one pair reused), responsesize 1,990,172,444, then
  Java heap space, RS killed +15.1 s (serialized copy alone); i2-s (reject flag true): multi rejected ("Rejecting large
  batch operation … 2500000 … Size Threshold: 5000"), client retries every ≈ 10 s, RS up, probe 601/601.
- 01:38–01:57: is-4 alive (6 rounds); tr-s-1 RS killed +198.5 s (Java heap space, handler in the refusal loop, 96 Full
  GCs); ir-s-1 alive; **is-5 died +19.6 s** in round 1 after its loop completed (358 ms): the handler waited in
  `CallRunner.run:154` markComplete while the report thread rendered the request (jstack 13.3/15.5 s), live 975 MiB after
  Full GC → the D10 holder again; tr-s-2 RS killed +199.1 s.
- 02:02–02:15: is-6 died +19.1 s exactly like is-5 (loop done, handler in markComplete behind the render, live 976 MiB);
  tr-s-3 (DIAG dump) RS killed +223.2 s; hprof 2,494,331,178 B (sha256 241e38c005858455, deleted): 1,682,897 refusal pairs
  (832.0 B each, 1.40 GB), D5 ≈ 2.96 M Action/Get/TimeRange/ByteInputByteString (616 MB), char[] only 5.8 MB (render
  removed); first OOM raised by a Jetty thread (/jmx sampler request) with the heap full; ir-s-1/2/3 alive.
  S tallies: T-S 3/3 OOM, C-S 0/3, I-S 3/6 survive (3 deaths via D10), TR-S 3/3 OOM, IR-S 3/3 survive.
- 02:15 spec-b started; b-4g (k = 3) in GC thrash from ≈ +60 s (239 Full GCs, 547 s in Full GC by +650 s), no OOM yet.
- 02:15–02:55 B search: b-4g (k = 3) RS killed +959.8 s (Java heap space) after GC thrash (257 Full GCs, worst 60 s
  stopped 64.6 s); b-8g (k = 6) **no endpoint within the 1,200-s budget**: GC thrash from ≈ +100 s (Full GC 1,108 s of
  1,226 s; probe p99 12.9 s), RS alive at +1,202 s; histogram at the window end: 6,644,225 byte[] (4.74 GB) + 6.64 M
  ROE/NBP/LBS = 5.54 GB of refusal pairs, D5 15.0 M raw Get/Action/ByteInputByteString 2.40 GB, char[] 0.31 GB; the VM
  raised "Java heap space" + kill -9 ≈ 1.5 min after the window, during the harness stop (not counted). Search stopped at
  the first budget without an endpoint per §2.9 (b-16g not run: STOP file at 02:54, chain ended after b-8g; STOP removed
  and chain restarted with spec-d.txt only at 02:56, CHAIN.pid 277184).
- 02:56–03:49 D arm (chain spec-d.txt): td-1 and td-2 **no endpoint within 1,200 s**: all 30 handlers in buildException,
  GC thrash (34/35 Full GCs, ≈ 1,167 s of the last 1,200 s stopped; single Full GC pauses up to ≈ 74 s), RS alive at the
  window end; histogram then: 22.03 / 22.05 M byte[690] (15.7 GB) + ROE/NBP/LBS ≈ 2.6 GB = **18.3 GB of refusal pairs**,
  D5 75.0 M raw Get/Action/ByteInputByteString 12.0 GB, char[] 0.73 GB (render), total live 31.6 GB (29.5 GiB of 30 GiB);
  probe 92/240, 78/228 after the start. cd-1 survives (30/30 responses: 100 results + 249,900 refusals each, value 690 B,
  753.9 B pb per refusal; peak heap 16.6 GiB; probe 808/810); id-1 survives (30/30: 2,499,900 refusals at 61.2 B, value
  0 B; peak heap 23.6 GiB; probe 723/725).

## 04:05 — T-D outcome reread (O5 found)
- td-1 and td-2 RS logs: ZooKeeper session (negotiated 90,000 ms) expired during back-to-back 40–69 s CMS Full GCs:
  master `Processing expiration` + `ServerCrashProcedure (carryingMeta=true)` at +189.5 s (td-1) / +349.2 s (td-2);
  RS `***** ABORTING region server … received expired from ZooKeeper` at +212.7 s / +357.9 s, `STOPPED`, MemStoreFlusher
  exiting ≈ 1 min later; the JVM itself stayed up thrashing (handlers still in the loops) to the end of the 1,200-s window.
  So T-D = O5 (RS aborted, regions handed to crash recovery) during O4 (GC service loss), no OOM. No other run aborted.
- Excerpts made for b-8g, td-1, td-2, cd-1, id-1.

## 04:00–04:41 — D arm finished, cleanup
- cd-2, cd-3 survive (30/30, 753.9 B pb per refusal, peak heap 16.7 / 16.4 GiB); id-2, id-3 survive (30/30, 61.2 B per
  refusal, peak 25.6 / 25.7 GiB). I-D 0/3 failures → no IR-D runs (A1 rule).
- td-3: as td-1/2 (no OOM in 1,200 s; 96.9 % of +60…+1,200 s stopped; master expiration +377.8 s, RS ABORTING +422.4 s,
  JVM kept thrashing to the window end; histogram 18.3 GB pairs, D5 12.0 GB, char[] 0.80 GB).
- tr-d-1 (TR-D, render build): no OOM; master expiration +145.3 s, RS ABORTING +190.9 s, `Region server exiting …
  HRegionServer Aborted` +226.9 s, process gone +228.8 s (A1 predicted an OOM: not met).
- 04:38:39 BATCH DONE spec-d; chain ended. Excerpts for all runs copied to `logs/<run>/` (+ stw-windows.txt,
  rs-abort-lines.txt, master-expiry-lines.txt for td-1/2/3 and tr-d-1; `harness/stw.py`), plus batch.log, spec files,
  deleted-dumps.txt.
- Cleanup: no java, no listener on 2181/16000–16030, no b9-rs scope; dist-patched, dist-diagb, dist-render,
  dist-patched-render deleted; /mydata/jingsong-oom-hbase/B9 = 304 MB kept. Lock /mydata/s4/NODE-LOCK (owner line ours)
  removed 04:40:47 MST.
- §3.1 D rows, §3.2 notes 3/11, §4, header rows, Summary written; freeze hash rechecked = 36188f82….
