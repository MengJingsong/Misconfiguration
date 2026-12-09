# C5 Kerberos arm — results (A7, 2026-12-09)

Design: [`DESIGN.md`](DESIGN.md) (frozen 2026-12-08 23:29 MST = 2026-12-09 06:29 UTC, sha256 of §1–§7
`6b700d44c9ac2b8c422e7daac8fa2aa3d3c90b5dd6806bbf367c7be277c03648`, re-checked after the batch: equal; every frozen file in
§8's table re-checked on the node after the batch: equal). Kit: [`../README.md`](../README.md) (unchanged). Excerpts:
[`logs/`](logs/) (one folder per run, [`logs/analysis/`](logs/analysis/) = `summary.jsonl`, `auth.jsonl`, `verdict.jsonl`,
`batch.log`); full logs and the heap dumps stay on pc26 under `/mydata/jingsong-oom/kerberos/C5/runs/`.

## Verdict (strict, by the frozen §6 rule)

| Arm | Runs | Result |
|---|---|---|
| K-NOCRED (no credentials: raw writeBlock, empty token, forged token) | KNOCRED-1 | **PASS** (N1–N5 all true) |
| K-ANY (alice, an ordinary principal with no grant) | KANY-1, KANY-2, KANY-3 | **PASS 3/3** (K1, K2a–f, K3 all true in each) |

`verdict.py`: **CONFIRMED — any user name (a real principal, no grant) under Kerberos; a no-credential peer is refused before
the allocation.** Under Kerberos with SASL data-transfer protection (`authentication`) and block tokens, C5's 16 MiB packet-buffer
OOM is reached by an ordinary principal holding only its own TGT and the WRITE tokens the NameNode issues for its own files; the
OOM is unchanged (same stack, same k as stage 2 T-2G). No extra runs: no MIXED arm, no INVALID run. **No owner call:** no
defect was found in any script after the readings, so no corrected script was run.

## Environment

pc26 (`pc26.cloudlab.umass.edu`, clock MST), Hadoop 3.4.2 distribution `/mydata/jingsong-s4/hadoop-base`, JDK 1.8.0_514; one
MiniKdc (realm `EXAMPLE.COM`, `localhost:40975`) for pilots and the counted batch; one NameNode (4 GiB) + one DataNode (2 GiB,
`-XX:+HeapDumpOnOutOfMemoryError`, in a swap-0 systemd scope) per run, `FRESH=1`. `getconf` in every run:
`hadoop.security.authentication=kerberos`, `dfs.data.transfer.protection=authentication`, `dfs.encrypt.data.transfer=false`,
`dfs.block.access.token.enable=true`, `dfs.data.transfer.max.packet.size=16777216` (stage 2's L), max transfer threads 4096;
DN log `Login successful for user dn/pc26.cloudlab.umass.edu@EXAMPLE.COM`. Counted batch 23:29:11–23:57:03 MST (28 min);
pilots 23:19–23:24 (not counted, [`logs/pilot/`](logs/pilot/), disclosed in DESIGN §8). 6 runs in all (limit 10).

## K-ANY per run (attacker `KStall` as `alice@EXAMPLE.COM`, cap 192, gap 0.25 s, P 300 s, trickle 1 B / 20 s)

| Run | Attack start (MST) | k (first attacker OOM, stream) | First OOM after start | DataNode endpoint | Attacker OOMs (without frames) | OOM dump `byte[16777218]` (holder) | Auth evidence | Victim probe OK/n: base · A · P · R (p99 ms in P) |
|---|---|---|---|---|---|---|---|---|
| KANY-1 | 23:32:55 | **116** | 35.7 s | **O1**, process up, 0 other OOMs, no block-pool end | 61 (59) | 115 (`HeapByteBuffer` ← `PacketReceiver` ← `BlockReceiver`) | NN `Auth successful for alice@EXAMPLE.COM (auth:KERBEROS) from …:52408` = the attacker's only NN socket; 0 `Auth failed`; hdfs-audit 176 `create` by alice under `/user/alice/c5/`, all allowed; 0 superuser op in the window; 176/176 streams SASL handshake with alice's own `[WRITE]` token for the stream's block | 16/16 · 18/18 · 146/146 · 30/30 (3,988) |
| KANY-2 | 23:41:20 | **116** | 35.1 s | **O1**, up | 61 (59) | 115 (same chain) | same, NN port 42286; 176 creates; 176/176 | 16/16 · 18/18 · 147/147 · 30/30 (2,441) |
| KANY-3 | 23:49:46 | **116** | 35.6 s | **O1**, up | 61 (59) | 115 (same chain) | same, NN port 60554; 176 creates; 176/176 | 16/16 · 18/18 · 146/146 · 30/30 (1,976) |

Common to the three runs: the first attacker OOM with frames is stream 116's own (`DataXceiver error processing WRITE_BLOCK
operation src: /198.22.255.36:<stream 116's port>`), stack `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ←
`PacketReceiver.reallocPacketBuf(:282)` ← `doRead(:173)` ← `receiveNextPacket(:119)` ← `BlockReceiver.receivePacket(:553)` ←
`receiveBlock(:1011)` ← `DataXceiver.writeBlock(:920)` ← `Receiver.opWriteBlock` ← `processOp` ← `DataXceiver.run(:299)` —
stage 2's frames. 0 `sasl_fail`, 0 `Block token verification failed`, 0 SASL-refusal lines; `BlockVerificationFailures` 0 at the
end. Attacker JVM: environ names {`KRB5CCNAME`, `PATH`} with `KRB5CCNAME=…/ccache/alice` (TGT for alice only), no keytab or
principal on its command line, client conf = the five settings of DESIGN §3.5. A: 117 streams sent, 115 held open
(`byte[16777218]` = 115 = k − 1 in every OOM dump); P: 59 replacement streams, each closed by the DataNode (caught OOM) — 61
attacker OOMs in all, 59 printed without frames (HotSpot's preallocated OOMs, the B32 lesson; K1 reads the first with frames).
DataNode RSS peak 4,160–4,185 MiB, old gen full during P (jstat peak 1,874–2,030 MiB of 2 GiB), stop-the-world 4.1–4.5 % of P;
after the attacker closed, heap after full GC 14.8 MiB and the end-of-R live dump held no 16 MiB array. No kernel/cgroup OOM.
The kit's start-up admin steps (`nn/…` creates `/user/victim` and `/user/alice` and gives each to its user, 50–55 s before the
attacker starts) are the ordinary provisioning of a home directory; they are outside the K2d window, which has 0 `nn/…` ops.

## K-NOCRED (KNOCRED-1, attacker `NoCred` under `env -i PATH=/usr/bin:/bin`, no krb5.conf, no ticket, no keytab)

| Attempt | n | Result | DataNode side |
|---|---|---|---|
| PLAIN (raw `writeBlock` + 6-byte prefix, no SASL) | 8 | 8/8 connection reset by the DataNode, ≤ 0.234 s (first), others 1–2 ms | `Failed to read expected SASL data transfer protection handshake from client at /…:<port>` × 8 (one per port) |
| EMPTY token through the stock SASL client | 8 | 8/8 SASL failure ≤ 0.114 s, client-side `IllegalArgumentException` on the empty token | step-1 challenge sent, then `DataXceiver error processing unknown operation` (EOF in step 2) × 8 |
| FORGED token (`mallory`, WRITE, random key id and password) | 8 | 8/8 refused by the DataNode ≤ 0.027 s: `InvalidBlockTokenException: Can't re-compute password … since the required block key (keyID=…) doesn't exist` | no log line (logged at TRACE) |

0 SASL successes, 0 `writeBlock` after SASL, 0 prefixes past SASL; 0 `OutOfMemoryError`; DataNode alive; live dump at
`attempts_end` (`nocred-live.hprof`): 0 arrays ≥ 16,000,000 B (one 1 MiB buffer only); probe 15/15 before, 35/35 from attack start
to hold end. The anonymous block-pool id read (`curl -sk` of NameNodeInfo) worked; the NameNode RPC with SIMPLE auth was refused
(`SIMPLE authentication is not enabled. Available:[TOKEN, KERBEROS]`). The attacker's own view: environ `[PATH]`,
`java.security.krb5.conf` null. B32's SASL step-1 stall is a separate question (a peer that holds the DataNode in the handshake)
and was not run here; see [`../B32/`](../B32/).

## Predictions (DESIGN §4) vs readings

| Prediction | Reading |
|---|---|
| k = 116, scored range 104–122 | 116 / 116 / 116 |
| first OOM ≤ 60 s after the start | 35.1–35.7 s |
| stage 2's stack, endpoint O1, DataNode up | 3/3 |
| OOM dump ≈ k − 1 `byte[16777218]` via `PacketReceiver` ← `BlockReceiver` | 115 / 115 / 115 |
| 0 prefixed streams closed by the server before k | 0 / 0 / 0 by stream index (the first server close is stream 116 itself in all three). `auth.jsonl` `server_closes_before_oom` reads 1 for KANY-1 only because the client saw stream 116's EOF 0.56 s before the DataNode's OOM log line was written; scored field, no rule effect |
| NN audit alice only on the attacker sockets; creates under `/user/alice/c5/`, allowed | 3/3 (1 Auth line each, 176 creates each) |
| probe mostly OK in P (stage 2 P p99 ≤ 1.7 s) | 0 failures in any phase; P p99 2.0–4.0 s against a Kerberos baseline p99 of 1.4–1.5 s (p50 ≈ 450 ms throughout) |
| K-NOCRED: PLAIN reset ≤ 1.0 s with the SASL line; EMPTY client-side + DN step-2 EOF; FORGED DN `InvalidBlockTokenException`; 0 SASL successes; no OOM; 0 ≥ 16 MB arrays; NN SIMPLE refused | all as predicted |

## Victim probe effect

The probe (`DnProbe` as `victim@EXAMPLE.COM`, keytab login, every 2 s: create, write 64 KiB through the same DataNode, hflush, read, delete)
never failed in any run or phase: 210/210 (KANY-1), 211/211 (KANY-2), 210/210 (KANY-3), 50/50 (KNOCRED-1). With 115 × 16 MiB pinned
and the old generation full, the victim's p99 rose from ~1.45 s to 2.0–4.0 s; p50 stayed ≈ 450 ms. At 2 GiB this is the same
"DataNode up, heap pinned, other users still served" outcome as stage 2's T-2G; the shipped-heap slow-down is stage 2/3-b's reading,
not re-run here.

## Deviations and disclosures

- None from the frozen procedure. No amendment; no rerun; no extra run. Frozen scripts not edited; the kit not modified.
- Pilots (not counted) and the three pre-freeze changes they caused are in DESIGN §8.
- Not run (as declared in DESIGN §6): the privileged-port Kerberos variant (jsvc, root), and B32's SASL step-1 stall.

## Cleanup

Kit `stop-all.sh` on pc26 at 23:58 MST: DataNode and NameNode already stopped by `run.sh` (by PID), KDC pid 132844 stopped; "nothing
of the kit left". Then: `pgrep -u jason92 java` → none; `ss -ltnp` on 8020/9866/9867/9865/9871/40975 → none; `driver.pid` removed by
`batch.sh`; every run's `run.log` ends `leftover: 0`. `/mydata/s4/NODE-LOCK` (the coordinator's) untouched. Run data, dumps and
analysis remain under `/mydata/jingsong-oom/kerberos/C5/`.
