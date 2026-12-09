# hbase:B4 stage 2 — running notes (for a resumed agent)

Times are pc85's clock (MST, UTC−7) unless marked.

- 2026-12-08 23:4x MST: freeze check OK (sha256 §1–§2 = `32315aa8…eea8288d`, the stated hash; file last committed in dfea230ad).
- 23:50:37 MST: node lock taken on `pc85`: owner = `jingsong-hbase-oom B4 ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes Tue Dec  8 11:50:37 PM MST 2026`.
  Before: no java process, no listener on 2181/16000–16030. Node: 32 cores, 125 GiB, swap 8 GiB partition (`/dev/sda99`,
  0 B used; the victim daemon runs in a systemd scope with `MemorySwapMax=0`).
- `/mydata/jingsong-oom-hbase/B4` created (sudo mkdir + chown jason92).
- 23:5x: source copy (`copy-source.sh pc85:/mydata/jingsong-oom-hbase/B4/src-I1`) started for the I1 build.
- 23:53 MST: I1 build: `src-I1` patched with `harness/I1-charge-parse-estimate.diff` (= design §2.9 block, inserted after
  `ServerRpcConnection.java:603`), `mvn -B -o -pl hbase-server package -DskipTests -Dmaven.javadoc.skip=true
  -Dhadoop.profile=3.0` BUILD SUCCESS 41.8 s (`B4/build-I1.log`). `B4/hbase-I1` = copy of the base distribution with the
  rebuilt `lib/hbase-server-2.6.7.jar` (sha256 in `harness/jars.sha256`). `B4/hbase-D2` = copy with `bin/hbase`'s
  `-XX:OnOutOfMemoryError="kill -9 %p"` removed (lines 894, 897; `harness/D2-bin-hbase.diff`). I2 not needed.
- Protobuf jars checked: `hbase-protocol-shaded-2.6.7.jar` sha256 `437f8ed7…`, `hbase-shaded-protobuf-4.1.14.jar`
  `7a3567be…` (= §2.2); `javap -p` shows the seven `QualifierValue` fields of §2.2.
- Harness on node: `/mydata/jingsong-oom-hbase/B4/harness/` (copy of `harness/` here, installed by copy-then-mv;
  `classes/ParseCal.class` compiled with JDK 8 javac against `lib/*`). Runs: `B4/runs/<run>/` (`run.log` = the run's console).
- 23:58–00:07: harness smoke runs `runs/_smoke/smoke` (RS) and `smoke-m` (HMaster), 2 GiB, tiny frames (N = 4000 /
  V = 7990): both answered `NotServingRegionException` on both ports; observer get/list OK; HMaster IPC bean
  `name=Master,sub=IPC` present. Not design readings. Fix found: the RPC port listens on the node FQDN, not localhost
  (attacker uses `--host $(hostname -f)`).
- 23:5x: CAL-1M by hand (`cal.sh`; first attempt aborted on a missing slf4j classpath entry, re-run clean).
- 00:07: chain started detached: `harness/chain.sh >> B4/batch.log` = CAL-16M, CAL-134M, then `batch.sh spec-a.txt`,
  then `batch.sh spec-b.txt` (driver PID in `B4/DRIVER.pid` while a batch runs). To stop: `touch B4/STOP` (ends before the
  next run). To resume: rerun `batch.sh` with the same spec; existing run folders are skipped (delete a half-done one first).
- Cal results: 1 M → 56 B per QualifierValue, 1,000,001 instances; 16 M → 60.6 B/element live rise, parse 2.8 s;
  134 M → 60.1 B/element, 8.05 GB live, parse 27.0 s (16 GiB heap, one 19.7 s CMS foreground GC inside).

## Run log
- 00:09–00:12 R0: F8 and V = 7,999,990 both → `NotServingRegionException` in < 10 ms; RS up; observer 123/123.
- 00:12–00:23 T-2G-1..3: RS killed (`rs-vm-pid*.log`: `Java heap space` + `Executing … kill -9`) +55.7 / +86.8 / +55.9 s
  after the frame's last byte; last jstack shows `RS-EventLoopGroup-1-8` in `QualifierValue.newBuilder ← … ←
  ProtobufUtil.mergeFrom ← processRequest`. 00:16: H1 (GC log per pid; `amendments.md`) — T-2G-1/2 GC logs lost, U from jstat.
- 00:23–00:32 C1-1..3: no OOM, `NotServingRegionException` +0.2 s, old gen ≤ 33.6 MiB, observer 62/62 each.
- 00:32–00:41 C2-1..3 (F16): no OOM, NSRE +2.4/+3.0/+2.8 s, peak old gen 457–460 MiB, back to B; observer 64/64.
- 00:41–00:53 B-search: F32 (+3.8 s NSRE, peak OU 922 MiB), F48 (+5.6 s, OU 1,305 MiB), F64 (+17.6 s, survived with 3
  concurrent-mode failures, 1,690 MiB after the last full GC) all survived; F96 killed +59.2 s (`Java heap space`).
  00:55: bisection run B-F80 (N = 40 M, the design's "+1 bisection") put at the head of `spec-b.txt` (spec A still
  running). summarize.py: GC log chosen by the victim pid (zkcli's log no longer confused with the RS's).
- 00:53–01:05 I1-1..3: `CallQueueTooBigException` "B4-I1: param of 128000025 wire bytes, parse estimate 4096000800 B …"
  +0.1 s, no parse in any jstack, old gen ≤ 33.6 MiB, observer 100 %. I1-thru: F16 accepted → NSRE +2.6 s; observer
  put+get of 1 KiB 63/63.
- 01:04– D2-diag: no OOM after 10 min, GC thrash (216 full GCs); histograms before each full GC: 33,595,561 QualifierValue
  = 1.88 GB. 01:15: amendment A1 (`amendments.md`): one diagnostic run D2-crash (`CrashOnOutOfMemoryError`, no hook)
  after B-F80 at the head of spec B.
- 01:18 D2-diag ended at its budget: no response in 600 s, no OOM, RS alive but stalled (260 full GCs, 80 CMF/promotion
  failures); histo-post (live) 33,598,007 QualifierValue = 1.88 GB + Object[] 165 MB. Killed by run.sh's stop (-9 after 30 s).
- 01:18–01:22 D-hist (16 GiB, F256): `jmap -histo` every ≈ 3–6 s: QualifierValue 3.5 M → 22.7 M → … → 134,000,001
  (7,504,000,056 B = 56 B each) at +41 s after the first frame byte; NSRE +39.2 s after the last byte; no OOM; peak old
  gen 8.47 GiB.
- 01:22–01:26 T-4G (F256): killed +52.7 s (`Java heap space`), 4 full GCs, last full GC 3,495 MiB after.
- 01:26–01:49 T-8G (2 × F256): **no OOM and no response within the 1,200-s budget**; 121 full GCs, ≈ 100 % STW from
  uptime ≈ 390 s; observer 50/200. The post-run `jcmd GC.class_histogram` at +1,260 s made the RS raise `Java heap space`
  at +1,280 s and the hook killed it: after the budget, induced by the instrument, not counted. H2 (`amendments.md`):
  post-run histogram only when every attacking call was answered; installed 01:49:46 (T-16G, started 01:49:11, still
  has the old step).
- 01:49–02:11 T-16G (4 × F256): killed at +1,137 s after the last byte (`Java heap space` + `kill -9`), within the
  1,200-s budget, after ≈ 18 min of back-to-back full GCs; observer failing.
- 02:11: batch A done; chain moved to batch B (B-F80, D2-crash, T-def-1..3, I1-def, T-M-2G-1..3, C1-M, T-M-def-1..3).
- 02:11–02:15 B-F80 (N = 40 M, 80 MB): killed +88.3 s → 2 GiB boundary between F64 (survives) and F80 (fails).
- 02:15–02:19 D2-crash (A1): JVM aborted by `CrashOnOutOfMemoryError` +65.0 s; `hs_err_pid3015950.log`: "fatal error:
  OutOfMemory encountered: Java heap space", Current thread = JavaThread "qtp895705623-158" (Jetty info server) in
  `ArrayTernaryTrie.<init>` ← `HttpParser.parsedHeader` ← `HttpConnection.onFillable`: the first failing allocation
  served an HTTP request on 16030 (the harness's /jmx sampler). 02:20: amendment A2 (`amendments.md`): T-2G-q1..q3 +
  D2-crash-q without sampler.py/jst.py, in `spec-c.txt`, started by `harness/after.sh` (PID in `B4/AFTER.pid`) when
  the chain ends.
- 02:19– T-def-1 (shipped default heap, 8 × F256).
- 02:19–02:52 T-def-1: **no OOM within 1,800 s** (O5): 8 parsing event loops, old gen 28.8 GiB full, 17 full GCs,
  100 % STW 60-s windows, observer 72/285, answered 0/8; HISTO_POST skipped (H2); RS killed by run.sh's stop.
- 02:53: amendment A3: spec C trimmed to T-2G-q1, T-2G-q2, D2-crash-q; `spec-d.txt` = T-def16-1..3 (k = 16), to be
  started by hand after spec C **only if** T-def is not 3/3.
- 02:52–03:26 T-def-2: no OOM within 1,800 s (O5), answered 0/8, RS killed by the stop. A3's condition for spec D (T-def
  not 3/3) is met. 03:27: `harness/after2.sh` started (PID in `B4/AFTER2.pid`): runs spec D after spec C ends.
- 03:26–03:59 T-def-3: no OOM within 1,800 s (O5), answered 0/8. T-def = 0/3 OOM, 3/3 service loss.
- 03:59–04:02 I1-def: all 8 × F256 refused before the parse (`CallQueueTooBigException` "B4-I1 … parse estimate
  8576000800 B", 8 refusals), old gen 33.7 MiB, observer 68/68.
- 04:02– HMaster arms (T-M-2G-1..3, C1-M, T-M-def-1..3), then spec C, then spec D.
- 04:02–04:17 T-M-2G-1..3: HMaster killed +61.5 / +81.7 / +53.9 s (`Java heap space` + `kill -9`); C1-M: NSRE +0.2 s, no OOM.
- 04:17–05:35 T-M-def-1, -2: no OOM within 1,800 s (O5; STW 1.00); T-M-def-3: **HMaster killed +536.7 s** (`Java heap
  space` + `kill -9`, 5 full GCs). T-M-def = 1/3 OOM exit, 2/3 service loss.
- 05:35– spec C (T-2G-q1, T-2G-q2, D2-crash-q), then spec D (T-def16-1..3) via after2.sh.
- 05:35–05:52 spec C: T-2G-q1 killed +181.1 s, T-2G-q2 killed +153.7 s (quiet: no /jmx, no jstack sampler; `Java heap
  space` + `kill -9`); D2-crash-q aborted +143.9 s, `hs_err` Current thread = **`RS-EventLoopGroup-1-8`** in
  `QualifierValue$1.parsePartialFrom` ← `ColumnValue$Builder.mergeFrom` ← … ← `ProtobufUtil.mergeFrom` ←
  `ServerRpcConnection.processRequest` ← `NettyRpcServerRequestDecoder.channelRead0`.
- 05:52– spec D (T-def16-1..3).
- 05:52–06:25 T-def16-1 (16 × F256, 4.29 GB sent in 17.8 s): **no OOM within 1,800 s** (O5): 16 distinct parsing event
  loops, old gen 28,804/28,804 MiB, 21 full GCs, STW 1.00 (mean 0.98), answered 0/16, observer 71/295; RS killed by the stop.
- 06:25–06:59 T-def16-2, 06:59–07:33 T-def16-3: same as T-def16-1 (no OOM within 1,800 s, O5; 23 / 23 full GCs, STW
  1.00, answered 0/16, observer 71/296, 67/293). T-def16 = 0/3 OOM, 3/3 service loss. Spec D done 07:33:00.
- 07:34 cleanup: no java/driver/scope of ours, no listener on 2181/16000–16030; excerpts + `summary-all.jsonl` copied to
  `logs/`; `hbase-I1`, `hbase-D2`, `src-I1` deleted; D2-diag GC log gzipped; node lock removed 07:34:15 (owner line ours).
  Left: `/mydata/jingsong-oom-hbase/B4/` 127 MB. §3–§4, Summary and header rows written; freeze hash re-checked
  (`32315aa8…` unchanged).
