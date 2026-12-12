# B32 Kerberos arm at the shipped heap — design (2026-12-12)

**Case:** [`DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver`](../../cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver.md)
(`hadoop:B32`). **Extends** the finished Kerberos arm at a 2 GiB DataNode heap, [`../B32/`](../B32/) (`DESIGN.md`, `RESULTS.md`:
K-SASL1 frozen MIXED 5/6, owner call 1 lenient PASS 5/5 counted, k = 15 ×6; K-PLAIN PASS), the template for everything below.
Comparison point under `simple` auth: stage 2 T-def (case file: JVM-default heap 30.0 GiB on 125 GiB nodes, O1 3/3,
k = 185 / 183 / 185 after 24.7–24.8 GB over loopback, DataNode up in full-GC thrash, probe `TIMEOUT`s) and
[`stage3b-client-trigger/B32.md`](../../stage3b-client-trigger/B32.md) (Tdef-net-1 over the LAN, k = 173). Owner approval:
2026-12-12 (Jingsong: one extra arm, Kerberos at the shipped default heap). Designed and run by a fresh worker session that did
not design or run the earlier arms. Kit: [`../README.md`](../README.md) (unchanged). Node **`pc72`** only; run data
`/mydata/jingsong-oom/kerberos-shipped/B32/`.

## 1. Question and claim under test

Same claim as the 2 GiB arm (its §1): on a Kerberos DataNode with `dfs.data.transfer.protection=authentication` every connection to
9866 first runs the SASL handshake, whose step 1 parses `DataTransferEncryptorMessageProto` from `vintPrefixed(in)`
(`DataTransferSaslUtil.java:212`, `:287` ← `SaslDataTransferServer.doSaslHandshake :379` ← `getSaslStreams :309` ← `receive :136`)
**before** any SASL participant, DIGEST-MD5 step or block-token lookup; an unfinished `bytes payload` field is read into 4 KiB
chunks (`CodedInputStream.java:2941-2959`), so a peer with **no principal, no ticket, no block token** pins ≈ 1 heap byte per wire
byte per connection, with no read timeout before `receive` returns. **New here:** whether this still reaches the DataNode OOM at the
**shipped heap** (no `-Xmx`, no `HADOOP_HEAPSIZE*`: JVM default, ¼ of RAM), as stage 2 T-def did under `simple` auth with ≈ 185
connections of 128 MiB (≈ 25 GB of wire bytes).

## 2. Arms (only change from the 2 GiB arm: DataNode heap = JVM default; cap and phase-A time cap as stage 2 T-def)

| Arm | Runs | Configuration | Attacker | Victim probe |
|---|---|---|---|---|
| **K-SASL1** test | 3 (+3 under the MIXED rule, §5) | kit Kerberos config (2 GiB arm §3.1): Kerberos, block tokens, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false`, HTTPS only; every capacity setting shipped. **DN heap = JVM default** (no `HADOOP_HEAPSIZE_MAX`), NN 4 GiB (as stage 2 T-def and the 2 GiB arm) | `HeaderStall --mode enc` (byte-identical): per connection `DE AD BE EF` + `vintPrefixed` 2³¹ − 1 + field 2 `payload` declared 2,147,475,456 B, then X = 128 MiB of `a`; **cap 400** connections, gap 0.25 s, **trickle 0**, **phase-A time cap 1800 s** (stage 2 T-def: cap 400, 1800 s); phase A ends at the first server-side close; P 300 s (1 MiB step-1 stall every 2 s); R (close all, 60 s). `env -i PATH=/usr/bin:/bin`, classpath = the two `HeaderStall` classes only | `victim@EXAMPLE.COM` (keytab), `DnProbe` every 2 s: create, 64 KiB write, hflush, close, read, delete; 30 s timeout |
| **K-PLAIN** control | 1 | same | `HeaderStall --mode stall` (stage 2's 20-byte `READ_BLOCK` preamble, no SASL magic), X = 128 MiB, cap 32, gap 0.25 s, trickle 20 s, continue on close, hold 60 s, R; class histogram at `phaseA_end` | same |

Order: K-PLAIN first, then K-SASL1D-1..3. Fresh HDFS state per run, one KDC for the batch. **No heap dump** (`DUMP=0`, as stage 2
T-def): a ≈ 30 GB dump is not analysable by the stage-2 `jhat` procedure and would stall the DataNode for minutes at the endpoint;
the holder evidence is the class histogram at `phaseA_end` (§6 S3) plus the jstack at `phaseA_end` (scored).

**Wire volume:** ≈ 1 heap byte per wire byte → ≈ 25 GB of loopback traffic per K-SASL1 run (stage 2 T-def: 24.7–24.8 GB). Finite caps:
400 × 128 MiB = 53.7 GB and 1800 s of phase A, whichever first, plus 150 × 1 MiB in P.

Same as the 2 GiB arm: X, gap, trickle 0 in K-SASL1, P 300 s / 1 MiB every 2 s, R 60 s, 15-min no-progress abort, NN 4 GiB, DN
`ulimit -n` 16,384, DN in a transient scope with `MemorySwapMax=0` and no memory limit, GC log flags, shipped security-logger
defaults restored (`NN_OPTS=-Dhadoop.security.logger=INFO,RFAS`, `DN_OPTS=-Dhadoop.security.logger=ERROR,RFAS …`), sampler without
DataNode JMX (2 GiB arm §3.6), 30 s baseline, `jstat -gc` 1 s, endpoint definitions O1/O2, probe.

## 3. Differences from the 2 GiB arm's harness (forced by the heap or the node; none is a capacity setting)

1. **Heap unset:** `start-hdfs-shipped.sh`, a copy of the kit's `start-hdfs.sh` whose only change is that `DN_HEAP=def` (or
   `NN_HEAP=def`) leaves `HADOOP_HEAPSIZE_MAX` out of the daemon's environment, so no `-Xmx` is added (`hadoop-functions.sh:1494-1498`;
   the kit maps an empty value to `2g`). The kit is not modified. `MaxHeapSize` and the command line are recorded per run.
2. **Node `pc72`** (40 cores, 125.8 GiB, Ubuntu 22.04, kernel 5.15.0-203, OpenJDK `1.8.0_514`): JVM default `MaxHeapSize :=
   32210157568` (30.0 GiB, = stage 2 T-def), `UseParallelGC`. The pc72 Hadoop 3.4.2 build (`/mydata/jingsong-s4/hadoop-base`, 2026-11-24)
   has the case's source files byte-identical to the repo pin (sha256 of `DataTransferSaslUtil.java`, `SaslDataTransferServer.java`,
   `Server.java`). The attacker's two class files compiled on pc72 have the same sha256 as on pc26 (`13747a1f…`, `34321772…`).
   Kit state `KR=/mydata/jingsong-oom/kerberos-shipped`; kit setup check 2026-12-12 10:01–10:02 MST: `smoke.sh` a–e PASS with both
   daemons at the JVM default heap. See `../C1-shipped/DESIGN.md` §3.2.
3. **Spec values:** `HEAP=def CAP=400 TCAP=1800` and `HISTO_A=1` in K-SASL1 (the 2 GiB arm had `DUMP=1` and no histogram in K-SASL1).
4. **jstack / histogram timeout at `phaseA_end` 600 s** instead of 120 s (`run.sh`; a 30 GiB heap in full-GC thrash).
5. **Analysis:** `authcheck-shipped.py` = the 2 GiB arm's **corrected** `authcheck-v2.py` (owner call 1 of `../B32/RESULTS.md`,
   ruled 2026-12-09: an attacker OOM logged without a stack trace makes S1 **NA, not False**; S1 is read from the first attacker OOM that
   has frames) **used from the start**, plus one field (`histo_A_byte_arrays_n`, byte[] instances in the `phaseA_end` histogram).
   `verdict-shipped.py` = `verdict-v2.py` with S3 from that histogram (§6). The frozen-v1 scripts are not used: there is one rule here.
6. Paths: `run.sh`, `batch.sh`, `excerpt.sh` differ from the 2 GiB arm's only in `KR`/`BASE`, `start-hdfs-shipped.sh`, the two
   timeouts and comments. `HeaderStall.java`, `Complete.java`, `Selftest.java`, `DnProbe.java`, `summarize.py`, `stw.py`,
   `dump-analyze.sh` are byte-identical to the 2 GiB arm's.

## 4. Predictions (written before any counted run; from stage 2 T-def and the 2 GiB Kerberos arm)

**K-SASL1, each run:**
- DN `MaxHeapSize` = 32,210,157,568 B, no `-Xmx`.
- First attacker OOM (with frames) at `CodedInputStream$StreamDecoder.readRawBytesSlowPathRemainingChunks(CodedInputStream.java:2945)` ← … ←
  `DataTransferSaslUtil.readSaslMessage(:212)` ← `readSaslMessageWithHandshakeSecret(:287)` ← `SaslDataTransferServer.doSaslHandshake(:379)`
  ← `getSaslStreams(:309)` ← `receive(:136)` ← `DataXceiver.run(:236)`; no `Receiver` frame (`Java heap space` or `GC overhead limit exceeded`).
- **k ≈ 185** (stage 2 T-def 185 / 183 / 185; the 2 GiB Kerberos arm matched stage 2 exactly, 15 = 15); scored range **175–195**.
  Phase-A bytes ≈ 24.5–25.0 GB.
- First attacker OOM **300–900 s** after the attack starts (stage 2 T-def phase A 345–694 s with a 20 s trickle; trickle 0 here), well
  inside the 1800 s cap.
- **0 bytes from the DataNode on any attacker connection before the OOM**; 0 `Block token verification failed`; 0 SASL refusals on attacker
  ports before the OOM; 0 held attacker connections closed before the OOM; 0 `SocketTimeoutException` lines while connections sit untrickled.
- Endpoint **O1** expected (stage 2 T-def O1 3/3, DataNode up in full-GC thrash); O2 (other threads OOM, block pool lost, exit — the
  2 GiB Kerberos arm 6/6) possible; recorded, not ruled.
- Histogram at `phaseA_end`: `byte[]` instances ≈ (k − 1) × 32,768 ≈ 6.0 M (S3 needs ≥ 0.9 × that); jstack: ≈ k − 1 threads in
  `doSaslHandshake` in the chunk loop (scored; may time out under thrash).
- Probe: baseline ≥ 14/15 OK; `TIMEOUT`s or errors during A (stage 2 T-def: 8–19 `TIMEOUT` in A).
- No kernel/cgroup OOM kill.

**K-PLAIN:** as the 2 GiB arm: 32/32 closed by the server; 32 `Failed to read expected SASL data transfer protection handshake` lines
(`InvalidMagicNumberException`) each ≤ 1.0 s (expected < 0.1 s) after the earliest possible connect; no OOM, DN alive; histogram live `byte[]`
**< 134,217,728 B**; probe ≥ 95 % OK and ≥ 10 calls.

## 5. Stopping budget

Per run: phase A ends at the first server-side close, cap 400 or 1800 s; P 300 s; R 60 s (K-PLAIN: hold 60 s, R 60 s). INVALID runs are
rerun, at most 2 reruns per arm. A MIXED K-SASL1 gets 3 more runs (≤ 6 counted; the 2 GiB arm's frozen rule). Whole arm ≤ 10 runs and
≤ 5 h of node time. No escalation of heap, X or cap.

## 6. Pass/fail rule (applied by `verdict-shipped.py` to `authcheck-shipped.py` output; a criterion that cannot be read is NA)

**K-SASL1 run:**
- **S1 endpoint in SASL step 1** (2 GiB arm's corrected v2 rule): the DN log has an `OutOfMemoryError` for an attacker connection's port; the
  first such OOM **that has frames** contains `DataTransferSaslUtil.readSaslMessage`, `SaslDataTransferServer.doSaslHandshake`,
  `SaslDataTransferServer.getSaslStreams` and `CodedInputStream`, and no `Receiver.` frame. DN log unreadable → NA; no attacker OOM → False;
  attacker OOMs but none with frames → **NA**; frames of another path → False.
- **S2 unauthenticated** — unchanged (a. preamble `DE AD BE EF FF FF FF FF 07 12 80 C0 FF FF 07` in mode `enc`; b. attacker environ only `PATH`,
  `-cp` one directory with only `HeaderStall*.class`; c. no attacker connection received a byte before the first attacker OOM; d. no
  `Block token verification failed` and no SASL refusal on an attacker port before it; e. `getconf` kerberos / protection=authentication /
  encrypt=false / block tokens true, DN `Login successful for user dn/…@EXAMPLE.COM`, probe ≥ 1 OK before the attack).
- **S3 holder** (changed: histogram instead of dump): the class histogram at `phaseA_end` has `byte[]` instances ≥ 0.9 × (k − 1) × 32,768
  (k = connection of the first attacker OOM). No histogram → NA.
- Run result: any False → **FAIL**; else any NA → **INVALID**; else **PASS**.

**K-PLAIN run:** N1–N5 unchanged from the 2 GiB arm.

**Arms:** K-SASL1 **PASS** = ≥ 3 counted runs, no FAIL; **FAIL** = no PASS; **MIXED** otherwise. K-PLAIN PASS = its run PASS.

**Label consequence (strict):** K-PLAIN PASS and K-SASL1 PASS → **confirmed at the shipped heap** (unauthenticated SASL step-1 OOM of a Kerberos
DataNode at the JVM-default heap, as stage 2 T-def under `simple`). K-PLAIN PASS and K-SASL1 FAIL → **refuted at the shipped heap**. K-PLAIN not
PASS → **undecided**. MIXED → **not confirmed**, n/N.

Scored, not ruled: k in 175–195 (point 185), endpoint O1/O2, DN process outcome, time to OOM, phase-A bytes, held closes before the OOM,
`SocketTimeoutException` lines, jstack threads in step 1, probe numbers, NN audit principals.

## 7. Procedure and analysis

```bash
# on pc72; harness copied from the repo to /mydata/jingsong-oom/kerberos-shipped/B32/harness/ (sha256 equal, §8)
B=/mydata/jingsong-oom/kerberos-shipped/B32; H=$B/harness; export KR=/mydata/jingsong-oom/kerberos-shipped; . <kit>/kit-env.sh
javac -d $H/classes -cp "$(hadoop classpath)" $H/HeaderStall.java $H/Complete.java $H/Selftest.java $H/DnProbe.java
cp $H/classes/HeaderStall.class $H/classes/HeaderStall\$Conn.class $H/atk/
java -cp $H/classes:$(hadoop classpath) HeaderStall --mode selftest             # SELFTEST OK
nohup bash $H/batch.sh $H/spec-k.txt > /dev/null 2>&1 &
# after BATCH DONE:
cd $B/runs && python3 -I $H/summarize.py <runs> > $B/summary.jsonl && python3 -I $H/stw.py <K-SASL1 runs> > $B/stw.jsonl
python3 -I $H/authcheck-shipped.py $B/runs <runs> > $B/auth.jsonl
python3 -I $H/verdict-shipped.py $B/auth.jsonl > $B/verdict.jsonl
for r in <runs>; do $H/excerpt.sh $B/runs/$r <repo>/experiments/OOM-exp/hadoop/kerberos/B32-shipped/logs/$r; done
KR=... kit stop-all.sh; check: no java of ours, nothing listening on 8020/9866/9867/9865/9871 or the KDC port
```

`spec-k.txt`:
```
RUN=KPLAIN-D1 ARM=K-PLAIN HEAP=def MODE=stall CAP=32 X=134217728 TRICKLE=20 CONTINUE=1 POST=0 HOLD=60 HISTO_A=1
RUN=KSASL1D-1 ARM=K-SASL1 HEAP=def MODE=enc CAP=400 X=134217728 TRICKLE=0 POST=300 TCAP=1800 JSTACK_A=1 HISTO_A=1
RUN=KSASL1D-2 ARM=K-SASL1 HEAP=def MODE=enc CAP=400 X=134217728 TRICKLE=0 POST=300 TCAP=1800 JSTACK_A=1 HISTO_A=1
RUN=KSASL1D-3 ARM=K-SASL1 HEAP=def MODE=enc CAP=400 X=134217728 TRICKLE=0 POST=300 TCAP=1800 JSTACK_A=1 HISTO_A=1
```

`sha256 of §1–§7 at freeze: 76758d97aaf9c090e3fca9e876bb6fdf3c47620d813ccb418fb7b8fa8f0be65c` · computed over the lines from `## 1. Question` through the line before this one
(`awk '/^## 1\. Question/{f=1} /^.sha256 of §1–§7 at freeze/{f=0} f' DESIGN.md | sha256sum`), frozen 2026-12-12 12:14 MST before any counted run
(pilots and tests in §8 came before; §8 is outside the hash) · amendments after the freeze: dated, with reason, below §8; frozen scripts are
never edited in place (a corrected script runs beside the frozen one, both outputs kept, marked **owner call** in RESULTS.md).

## 8. Pre-freeze pilots and frozen files

**Kit setup check on pc72:** see `../C1-shipped/DESIGN.md` §8 (smoke a–e PASS at the JVM-default heap, 2026-12-12 10:02 MST).

**Pilots on pc72 (not counted; `/mydata/jingsong-oom/kerberos-shipped/B32/pilot/`, excerpts `logs/pilot/`)**, spec `harness/spec-pilot.txt`,
the same KDC as the C1-shipped pilots (pid 2105450, port 38041; kept for all counted runs of both arms):
- `PB-SASL-2G` (10:07:16–10:10:04): the K-SASL1 scripts at a **2 GiB** DN heap with the histogram/jstack at `phaseA_end` — a known answer
  (the 2 GiB arm, k = 15). Result: first attacker OOM in connection **15** with the predicted SASL step-1 stack, phase A 1,954,545,889 B,
  0 server bytes, 0 refusals, attacker environ `PATH` only; endpoint **O1** (DN up; the 2 GiB arm on pc26 had O2 6/6); histogram
  **461,078** `byte[]` (≥ 412,877 = 0.9 × 14 × 32,768); jstack 15 threads in `doSaslHandshake` chunk loop; probe 15/15 base, 15/15 after;
  `verdict-shipped.py` **PASS**.
- `PB-PLAIN-DEF` (10:10:04–10:12:40): K-PLAIN at the **JVM-default heap** (`MaxHeapSize=32210157568`), hold 10 s: 32/32 refused at once
  (≤ 0.090 s), no OOM, histogram `byte[]` 10,170,520 B; N1–N4 True, **N5 False** (only a few probe calls in 10 s — as in the 2 GiB arm's
  pilot 2; the counted arm holds 60 s).
- No script defect found. §4 was written before the pilots and is unchanged.

**Known-answer tests** (`harness/tests/run-tests.sh <harness> <pilot dir> <work dir>`, fixtures from the pilot folders): **6/6 as expected** —
`PB-SASL-2G` as is PASS; histogram removed INVALID (S3 NA); histogram `byte[]` count set to 100,000 FAIL (S3); every attacker OOM stripped of
its frames **INVALID (S1 NA, the corrected v2 rule)**; a server byte before the OOM FAIL (S2c); `PB-PLAIN-DEF` FAIL (N5 only).

**Frozen files** (repository `harness/` = node copy `/mydata/jingsong-oom/kerberos-shipped/B32/harness/`, checked equal at freeze, compiled classes excluded):

| File | sha256 |
|---|---|
| `authcheck-shipped.py` | `d283acb09c566c833248dd3930a90ef615deee0565781c39c1c38c9df90069cb` |
| `batch.sh` | `5f184f4b60f9fa868eb827abef6a51417b82f2b846eb2de3df319c1158c4fa04` |
| `Complete.java` | `9e834995bbcb16b565d4d55868e170e7b3c4e945a4e26097151eea873c9e20ff` |
| `DnProbe.java` | `7ff8c49ebef50566f54a76d6480952d36e0f9bc9390224e37a66b355f1b0507d` |
| `dump-analyze.sh` | `bf4d3078d2e35e632afda3bde68ada01cc93407dda71baaf3927497ad9b3722b` |
| `excerpt.sh` | `677e29e91ab830ffbe2c8fea1252354ec1c71a1b1cd469633ce21c5e1f2aa39b` |
| `HeaderStall.java` | `f398ca6fe6961f91c2f51f63e1311e4b29b310375d54d1afa429c595624fcf1d` |
| `run.sh` | `488d20508972e3272a1c938314578f5ae1bb790c8a2b2c6a142a218c9ebd11bb` |
| `Selftest.java` | `9e7441715fa27aff1ed8e4b03cb50594ce1fbd24946310da00eddb005d4ff2a6` |
| `spec-k.txt` | `6128a888f9bfa57176121c937c1957dd6b82ab53b2feb1f86deee5098f02f0be` |
| `spec-pilot.txt` | `a370d86dd4e743e59f89a8c74027510fd4176ff89941a15aa6172b63197af36c` |
| `start-hdfs-shipped.sh` | `b0ef62ad9e14bed5fb47b94796b9fb10043d2e3e78220bdfd89688644aeb66bf` |
| `stw.py` | `2a77646e1fb9a4720f05d573abec9db6c8f268a29a4dbb2bf973b4c3f3aca195` |
| `summarize.py` | `ac82e7f90a6ea2bda7f79c42de1c12c33f0511b1b5355a8c68573a598bce3379` |
| `tests/run-tests.sh` | `968bc900c2dd3caad39fae7dfeaab603ed52ca9c9c2f3640f59383a8809fd8ca` |
| `verdict-shipped.py` | `e836a3b5d5d1bd31ad5281f18c5af70122d7a0eca539282470fca842862d81c4` |
| `atk/HeaderStall.class` (node only) | `13747a1f09f30860b203c4ac3a990ecbc83d1b68136ecc225d9ec4014b666b26` |
| `atk/HeaderStall$Conn.class` (node only) | `3432177282042770f287307a88abd7cb6d3e8eafbc0ea95b9d5adf7a27a553e2` |

Byte-identical to the 2 GiB arm's `../B32/harness/` copies: `HeaderStall.java`, `Complete.java`, `Selftest.java`, `DnProbe.java`, `summarize.py`, `stw.py`, `dump-analyze.sh`. `authcheck-shipped.py` / `verdict-shipped.py` derive from `authcheck-v2.py` / `verdict-v2.py` (diff: §3.5).


## Amendments after the freeze

- **A1 (2026-12-12 11:27 MST) — two reruns, as pre-declared in §5.** The frozen verdict of KSASL1D-1..3 was 1 PASS / 0 FAIL / 2 INVALID
  (KSASL1D-1 and -3: S1 NA, no attacker OOM with frames), i.e. INCOMPLETE. `harness/spec-k2.txt` (sha256
  `28b6a1783eed3f98e5f777ee015a2692a57b919392888f8f9b68d2c770ea0330`) holds the K-SASL1 line of `spec-k.txt` twice with the names
  KSASL1D-4, -5 (the maximum of 2 reruns per arm); run by the frozen `batch.sh` / `run.sh`. No script changed.
- **A2 (2026-12-12 ≈ 10:57 MST) — one worker diagnostic outside the procedure, no verdict input.** In KSASL1D-1 the attacker aborted on its
  15-min no-progress watchdog (the DataNode had stopped reading), so no `phaseA_end` was logged and the run's jstack/histogram ran only after
  `run.sh`'s 20-min wait. The worker took one extra `jstack` of the DataNode by hand (10:57:31 MST, 4.3 min after the abort;
  `diag-jstack-worker.txt`) and then started `diag-watch.sh` on the node (same `jstack`, 60 s after `attacker end`, for KSASL1D-2..5).
  Read-only (`jstack` pauses the JVM at a safepoint, ≈ seconds); reported as supporting evidence only.
