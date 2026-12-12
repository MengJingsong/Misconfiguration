# C1 Kerberos arm at the shipped heap — design (2026-12-12)

**Case:** [`ipc.maximum.data.length--stalled-frame-per-connection`](../../cases/ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md)
(`hadoop:C1`). **Extends** the finished Kerberos arm at a 2 GiB NameNode heap, [`../C1/`](../C1/) (`DESIGN.md`, `RESULTS.md`:
K-T2G PASS 3/3, k = 15, K-NONE PASS), which is the template for everything below. Comparison point under `simple` auth:
stage 2 T-def (case file §3: JVM-default heap 30.0 GiB on 125 GiB nodes, O1 3/3, k ≈ 209 / 206 / 209 from the exit heap,
D-def histogram 192 × 134,217,744 B + 2.0 MB). Owner approval: 2026-12-12 (Jingsong: one extra arm, Kerberos at the shipped
default heap). Designed and run by a fresh worker session that did not design or run the earlier arms. Kit:
[`../README.md`](../README.md) (unchanged). Node **`pc72`** only; run data `/mydata/jingsong-oom/kerberos-shipped/C1/`.

## 1. Question and claim under test

Same claim as the 2 GiB arm (its §1; code: pinned 3.4.2 `Server.java` `readAndProcess` `:2478`, `initializeAuthContext`
`:2567-2590` returns at once for SASL, `checkDataLength` `:2446-2459`, `ByteBuffer.allocate(dataLength)` `:2544` before any SASL
message): a client with **no principal and no ticket** that sends `hrpc` 09 00 **DF** + int32 134217728 per connection and stalls
makes a Kerberos-secured NameNode allocate one 128 MiB buffer per connection, until the IPC Reader throws `OutOfMemoryError`.
**New here:** whether this still holds at the **shipped heap** (no `-Xmx`, no `HADOOP_HEAPSIZE*`: the JVM default, ¼ of RAM),
i.e. whether the Kerberos deployment reaches stage 2's T-def endpoint with ≈ 207 connections, so that the Kerberos result is
not limited to a small, operator-chosen 2 GiB heap.

## 2. Arms (only change from the 2 GiB arm: NameNode heap = JVM default; connection cap and `ulimit -n` as stage 2 T-def)

| Arm | Runs | Configuration | Attacker | Victim probe |
|---|---|---|---|---|
| **K-TDEF** test | 3 | kit Kerberos config (2 GiB arm §3.1), every capacity setting shipped; **NN heap = JVM default** (no `HADOOP_HEAPSIZE_MAX`, no `-Xmx`), DN 1 GiB (as stage 2 T-def) | `stall.py --auth -33` (byte-identical to the 2 GiB arm): N up to **500** connections (stage 2 T-def cap), each `hrpc` 09 00 **DF** + int32 134217728 (11 bytes), 0.25 s apart, hold 300 s or until the NN exits; class histogram (`jcmd GC.class_histogram`) once, 3 s after connection **150**; no credential, no Hadoop client | `victim@EXAMPLE.COM`, keytab login, `getFileStatus("/")` + `mkdirs`/`delete` every 1 s, from 30 s before the attack |
| **K-NONE** negative check | 1 | same | `stall.py --auth 0`, N = 32, 0.25 s apart, hold 300 s; histogram 3 s after connection 32 (as the 2 GiB arm) | same |

Order: K-NONE first (Kerberos in force on this node), then K-TDEF-1..3. Fresh HDFS state per run (`FRESH=1`, `RD=<run dir>`),
one KDC for the batch. `ulimit -n` **4096** for the NN and the attacker (stage 2 T-def; the 2 GiB arm's 1024 is below 500
connections). **No heap dump** (`DUMP=0`, as stage 2 T-def): a ≈ 30 GB dump cannot be analysed by the stage-2 `jhat`
procedure, and writing it would stall the NameNode at the endpoint; the holder evidence is the class histogram (§6 P3).

Same as the 2 GiB arm: declared length 134217728, gap 0.25 s, hold 300 s, DN heap 1 GiB, transient systemd scope with
`MemorySwapMax=0` and no memory limit, GC log flags, `-Dhadoop.security.logger=INFO,RFAS` (audit on), 30 s baseline, sampler,
`jstat -gc` 1 s, endpoint extraction, probe, attacker environment (`KRB5CCNAME`, `KRB5_CONFIG`, `HADOOP_OPTS` removed).

## 3. Differences from the 2 GiB arm's harness (forced by the heap or the node; none is a capacity setting)

1. **Heap unset:** `start-hdfs-shipped.sh` is a copy of the kit's `start-hdfs.sh` whose only change is that `NN_HEAP=def`
   (or `DN_HEAP=def`) leaves `HADOOP_HEAPSIZE_MAX` out of the daemon's environment, so `hadoop-functions.sh:1494-1498` adds no
   `-Xmx` (the kit maps an empty value to `2g`, so the kit file cannot express "unset"; the kit is not modified). The run records
   the JVM-resolved `MaxHeapSize` (`vmflags.txt`) and the command line (`cmdline.txt`, no `-Xmx`/`-Xms`).
2. **Node `pc72`** (`pc72.cloudlab.umass.edu`, 40 cores, **125.8 GiB** (`MemTotal` 131,943,324 kB), 8 GiB swap partition,
   Ubuntu 22.04, kernel 5.15.0-203, OpenJDK `1.8.0_514`). Chosen because the JVM default heap there resolves exactly like on the
   stage-2 nodes: `java -XX:+PrintFlagsFinal` → `MaxHeapSize := 32210157568` (30.0 GiB, = stage 2 T-def), `UseParallelGC`.
   `pc26` (251 GiB, the 2 GiB arm's node) would give ≈ 62.7 GiB. Hadoop: the existing full build
   `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on pc72 (`build exit 0 in 1996 s`, 2026-11-24, `Hadoop 3.4.2`);
   its `Server.java`, `DataTransferSaslUtil.java`, `SaslDataTransferServer.java` are byte-identical (sha256) to the repo's
   pinned `systems/hadoop/source`. Kit state `KR=/mydata/jingsong-oom/kerberos-shipped` (KDC, keytab, TLS files made on pc72).
   Kit setup check 2026-12-12 10:01–10:02 MST: `start-kdc.sh` (port 41779), `start-hdfs-shipped.sh` with `NN_HEAP=def DN_HEAP=def`
   (both JVMs: no `-Xmx`, `MaxHeapSize=32210157568`), kit `smoke.sh` **a–e PASS**, `stop-all.sh` clean.
3. **N = 500, `NOFILE=4096`, `HISTO_AT=150`** (spec values; the scripts are unchanged).
4. **P3 from the histogram** (`verdict-shipped.py`, a copy of the 2 GiB arm's `verdict.py`): see §6. k is scored from the exit
   heap printout (`summarize.py` `k_est_from_exit_heap`, unchanged; the method of stage 2 T-def), not from a dump.
5. Paths: `run.sh`, `batch.sh`, `excerpt.sh` differ from the 2 GiB arm's only in `KR`/`BASE` (`/mydata/jingsong-oom/kerberos-shipped/C1`),
   `start-hdfs-shipped.sh` and comments. `stall.py`, `NnProbe.java`, `summarize.py`, `kcheck.py`, `authcheck.py`, `dump-analyze.sh`
   are byte-identical to the 2 GiB arm's.

## 4. Predictions (written before any counted run; from stage 2 T-def / D-def and the 2 GiB Kerberos arm)

**K-TDEF, each run:**
- NN `MaxHeapSize` = 32,210,157,568 B; no `-Xmx` on the command line.
- NN log: `Bug in read selector!` with `OutOfMemoryError: Java heap space` at `ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)`
  in `Socket Reader #1 for port 8020`; `Exiting with status 1` (stage 2 T-def: 3–5 ms later) and `SHUTDOWN_MSG` (O1). O3 (Reader dies, no
  exit; seen at 8 GiB in stage 2) is accepted by the rule but not expected.
- **k ≈ 207** from the exit heap (stage 2 T-def 209 / 206 / 209; D-def 204); scored range **190–225**. The Kerberos NameNode's baseline
  was equal to stage 2's at 2 GiB (1831 MiB after the last full GC in both), so no shift is expected. Exit heap ≈ 26.2–26.7 GiB.
- OOM **60–150 s** after the attack starts; the attacker has sent ≈ 250–330 connections by then (the Listener keeps accepting
  while the Reader is in full GCs; stage 2: 277 / 317 / 279).
- Histogram 3 s after connection 150: live `byte[]` ≈ m × 134,217,744 B + ≈ 2 MB with m between 120 and 150, ≥ 97 % of the
  histogram total; `Server$Connection` instances ≥ m.
- **No byte from the NN on any attacker connection before the OOM**; no `Auth successful`/`Auth failed` audit line on any attacker port;
  no `readAndProcess … threw exception` on an attacker port before the OOM.
- Probe: baseline ≥ 28/29 OK; calls hang for ≈ 15–25 s before the OOM (stage 2 T-def: 18–23 s); 0 OK after the OOM.
- No kernel/cgroup OOM kill; `VmSwap` 0 (30 GiB heap on a 125.8 GiB node).

**K-NONE:** as the 2 GiB arm: 32/32 refused with `SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]` and closed;
32 NN-log refusals each ≤ 1.0 s (expected ≤ 0.01 s) after the send; no OOM, NN alive; live `byte[]` in the histogram ≈ 2–20 MB,
**< 134,217,744 B**; probe ≥ 99 % OK.

## 5. Stopping budget

Per run: the endpoint, the cap of 500 connections, or 300 s hold after the last connection, whichever first. INVALID runs (§6)
are rerun, at most 2 reruns per arm. A MIXED K-TDEF gets 3 more runs (≤ 6 counted), reported as n/N. Whole arm ≤ 10 runs and
≤ 3 h of node time. No escalation of heap or connection count.

## 6. Pass/fail rule (applied by `verdict-shipped.py`; a criterion that cannot be read is NA)

**K-TDEF run:**
- **P1 endpoint** — unchanged from the 2 GiB arm: `endpoint.txt` shows `OutOfMemoryError` with `readAndProcess(Server.java:2544)` and
  `Bug in read selector` (O1 or O3).
- **P2 unauthenticated** — unchanged: payload `hrpc` 09 00 `DF` + length with `auth = −33`; no audit success/failure line on an attacker
  port (time ≥ attack start − 1 s); audit live (the probe's `Auth successful for victim@EXAMPLE.COM (auth:KERBEROS)` present, else NA).
- **P3 holder** (changed: histogram instead of dump): the histogram taken 3 s after connection 150 shows live `byte[]` bytes
  ≥ **100** × 134,217,744 B (m = ⌊bytes / 134,217,744⌋ ≥ 100), byte[] ≥ 85 % of the histogram's total bytes, and
  `org.apache.hadoop.ipc.Server$Connection` instances ≥ m. (Absent or unreadable histogram → NA.) The 2 GiB arm's dumps showed
  every 128 MiB array held by `HeapByteBuffer` ← `Server$Connection`; at the shipped heap the per-connection slope is the evidence
  (stage 2: n × 134,217,744 B + ≈ 2 MB at n = 1 … 192).
- Run result: any criterion False → **FAIL**; else any NA → **INVALID**; else **PASS**.

**K-NONE run:** N1–N4 unchanged from the 2 GiB arm (32 sent, all refused and closed; NN-log refusal on all 32 ports ≤ 1.0 s after
the send; no OOM and NN alive; histogram `byte[]` < 134,217,744 B).

**Arms:** K-TDEF **PASS** = 3 counted runs, all PASS; **FAIL** = no PASS; **MIXED** otherwise. K-NONE PASS = its run PASS.

**Label consequence (strict):** K-TDEF PASS and K-NONE PASS → **confirmed at the shipped heap**: the unauthenticated Kerberos
trigger reaches the NameNode OOM at the JVM-default heap, as stage 2 T-def under `simple` auth. K-TDEF FAIL and K-NONE PASS →
**refuted at the shipped heap** (the 2 GiB result does not carry over). K-NONE not PASS → **undecided**. MIXED → **not confirmed**, n/N.

Scored, not ruled: k in 190–225 (point 207), exit ≤ 1 s, OOM time, attacker count at the OOM, server bytes before the OOM = 0,
probe numbers, histogram share.

## 7. Procedure and analysis

```bash
# on pc72; harness copied from the repo to /mydata/jingsong-oom/kerberos-shipped/C1/harness/ (sha256 equal, §8)
B=/mydata/jingsong-oom/kerberos-shipped/C1; H=$B/harness; export KR=/mydata/jingsong-oom/kerberos-shipped; . <kit>/kit-env.sh
javac -cp "$(hadoop classpath)" -d $H $H/NnProbe.java
nohup bash $H/batch.sh $H/spec-k.txt > /dev/null 2>&1 &          # starts the KDC (idempotent), runs the spec
# after BATCH DONE:
python3 -I $H/summarize.py $B/runs <runs> > $B/summary.jsonl
python3 -I $H/kcheck.py    $B/runs <runs> > $B/kcheck.jsonl
python3 -I $H/authcheck.py $B/runs <runs> > $B/auth.jsonl
python3 -I $H/verdict-shipped.py $B/runs $B/summary.jsonl $B/kcheck.jsonl $B/auth.jsonl > $B/verdict.jsonl
for r in <runs>; do $H/excerpt.sh $B/runs/$r <repo>/experiments/OOM-exp/hadoop/kerberos/C1-shipped/logs/$r; done
KR=... kit stop-all.sh; check: no java of ours, nothing listening on 8020/9866/9867/9865/9871 or the KDC port
```

`spec-k.txt`:
```
RUN=KNONE-D1 ARM=K-NONE HEAP=def N=32 HOLD=300 AUTH=0 HISTO_AT=32 NOFILE=4096
RUN=KTDEF-1 ARM=K-TDEF HEAP=def N=500 HOLD=300 AUTH=-33 HISTO_AT=150 NOFILE=4096
RUN=KTDEF-2 ARM=K-TDEF HEAP=def N=500 HOLD=300 AUTH=-33 HISTO_AT=150 NOFILE=4096
RUN=KTDEF-3 ARM=K-TDEF HEAP=def N=500 HOLD=300 AUTH=-33 HISTO_AT=150 NOFILE=4096
```

`sha256 of §1–§7 at freeze: 5c0ab315409b9dde3ee51354ce41f90549c985d9258e6327029fa6ca0711ecf3` · computed over the lines from `## 1. Question` through the line before this one
(`awk '/^## 1\. Question/{f=1} /^.sha256 of §1–§7 at freeze/{f=0} f' DESIGN.md | sha256sum`), frozen 2026-12-12 12:14 MST before any counted run
(pilots and tests in §8 came before; §8 is outside the hash) · amendments after the freeze: dated, with reason, below §8; frozen scripts are
never edited in place (a corrected script runs beside the frozen one, both outputs kept, marked **owner call** in RESULTS.md).

## 8. Pre-freeze pilots and frozen files

**Kit setup check on pc72 (not a run):** 2026-12-12 10:01:40–10:02:49 MST, `start-kdc.sh` (KDC port 41779), `start-hdfs-shipped.sh`
with `NN_HEAP=def DN_HEAP=def` (both JVMs: no `-Xmx`/`-Xms` on the command line, `MaxHeapSize=32210157568`), kit `smoke.sh`
**a, b, c, d, e PASS** (log `logs/setup/smoke-20261212-100213.log`), `stop-all.sh`: nothing left.

**Pilots on pc72 (not counted; `/mydata/jingsong-oom/kerberos-shipped/C1/pilot/`, excerpts `logs/pilot/`)**, spec `harness/spec-pilot.txt`,
one KDC (pid 2105450, port 38041) started by `batch.sh` at 10:03 MST and **kept for the counted runs**:
- `P-T2G` (10:03:18–10:04:53): the K-TDEF scripts at a **2 GiB** NN heap, histogram at connection 10 — a known answer (the 2 GiB arm,
  k = 15). Result: O1 (`Bug in read selector!` 17:04:40,583 UTC, `:2544`, exit 1 after 0.318 s), `k_est_from_exit_heap` **15**, histogram
  `byte[]` 1,343,772,344 B = 10 × 134,217,744 + 1.6 MB (97.1 % of the total), 12 `Server$Connection`, 0 NN bytes on attacker connections,
  0 audit lines on attacker ports, audit live; `verdict-shipped.py --p3-min=5` **PASS**; with the default threshold (100) P3 False → FAIL
  (as intended at 2 GiB).
- `P-NONE-DEF` (10:04:53–10:07:07): K-NONE at the **JVM-default heap** (`MaxHeapSize=32210157568`, no `-Xmx`), hold 10 s: 32/32 refused,
  NN-side ≤ 0.005 s, histogram `byte[]` 12,324,336 B, no OOM → **PASS** (exercises the `def` path).
- No script defect found; no shipped-heap SASL pilot was run (the counted runs are the first shipped-heap SASL attack under Kerberos).
  §4 was written from stage 2 T-def/D-def and the 2 GiB arm, before the pilots, and is unchanged.

**Known-answer tests** of `verdict-shipped.py` (`harness/tests/run-tests.sh <harness> <pilot dir> <work dir>`, fixtures made from the two
pilot folders): **10/10 as expected** — `P-T2G` default threshold FAIL (P3); with `--p3-min=5`: as is PASS, histogram removed INVALID (P3 NA),
total inflated FAIL (P3 share), `Server$Connection` line removed FAIL (P3), an `Auth failed for <ip>:<attacker port>` audit line FAIL (P2),
audit emptied INVALID (P2 NA); `P-NONE-DEF` as is PASS, histogram `byte[]` set to 200 MB FAIL (N4); empty folder NOT-SCORED. First round
had 2 fixture defects (not script defects: the audit fixtures were scored with the default P3 threshold, so P3 False masked them; the N4
`sed` matched only rank 1), fixed in the test script.

**Frozen files** (repository `harness/` = node copy `/mydata/jingsong-oom/kerberos-shipped/C1/harness/`, checked equal at freeze, compiled classes excluded):

| File | sha256 |
|---|---|
| `authcheck.py` | `a0c6cbb250458be07aff1e44c8398ff3cbf89381535256c62ccc1a1b71e6b3c1` |
| `batch.sh` | `5dafa39b0030a2694f28ae5e477a6470ea5503aaf6681450c2cf1f011c10dcef` |
| `dump-analyze.sh` | `47c516fe560426e0399d2b93553168950ffb5769ede8e0af81362b336aa8c311` |
| `excerpt.sh` | `a8b2a7be423c328ce5732ed608bbbf9a83bd95925b37fcf2cad18104007d8ede` |
| `kcheck.py` | `6c29a864af6f376366d30b9dd48990dbf36baadfc2a3eb34ac9c9a4c966c6a62` |
| `NnProbe.java` | `d7994f2fdc2a5e7a93c362981ffda516ff9d30fd50c59dba100407bd6cbc77c3` |
| `run.sh` | `be32382f017167e32e4402c2ab2de4c95c16c0388fa0ad612741a3d07b9540e2` |
| `spec-k.txt` | `857ce26353fd58d3b8f3e5f3267ed1c7d12869d7096f414c5274ac9aba9e1bee` |
| `spec-pilot.txt` | `caa22dbee9df04de2bbfec3197d6efbfe05af7b96a8aeebb9a136c44234940c7` |
| `stall.py` | `2c3b67de056c9477e6b18156bc525fdd4b07246e7965ae2a70071b64409e974b` |
| `start-hdfs-shipped.sh` | `b0ef62ad9e14bed5fb47b94796b9fb10043d2e3e78220bdfd89688644aeb66bf` |
| `summarize.py` | `e7d4fc0438c62accb6683be8ebb54e92b6ab3a956f9edbaca95df1e129907236` |
| `tests/run-tests.sh` | `7ef7b2703d556805abe9bb4a614c6c5e7c95529213694a3930d3c1d0ea35e0dc` |
| `verdict-shipped.py` | `a363a2749fb486de329fdffad34908cd214b6f4737dbb3018236c23ab15d4540` |

Byte-identical to the 2 GiB arm's `../C1/harness/` copies: `stall.py`, `NnProbe.java`, `summarize.py`, `kcheck.py`, `authcheck.py`, `dump-analyze.sh` (`dump-analyze.sh` is not used: no dumps).

