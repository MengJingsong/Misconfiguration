# U32 stage-2 amendments and deviations (fresh stage-2 OOM-agent session, 2026-12-07)

The frozen design (§1–§2, sha256 `73f10ff63a2b0c0054af0bcc1490e7d5423b21388e829db396c79ce3c7b60b07`, checked on
2026-12-07 21:20 MST before anything else) is unchanged. Changes after the freeze, each written before the runs it affects:

D1 (2026-12-07 21:25 MST, before R0; environment, no effect on load or readings): the detached batch driver's PID is
written to `/mydata/s4/DRIVER-U32.pid` (the coordinator's task assignment) instead of §2.5's
`/mydata/s4/DRIVER-jingsong-U32.pid`.

D2 (2026-12-07 21:28 MST, before R0; harness implementation of §2.5, not a design change):
- the attacker (`harness/HeaderStall.java`) has one more option, `--end-cmd`, a command run after P or the hold and before
  R; CA and CB use it to take a class histogram and `GC.heap_info` at the end of the 300 s hold (the "flat over the hold"
  reading of §2.8 needs a reading at both ends of the hold; one forced full GC at the end of a control's hold, after all
  its readings). `--histo-at` also runs `GC.heap_info`, and in CB (and CA-1) a live dump at n = N (CB's prediction is a
  live-dump count, §2.8).
- **CC hold:** §2.8 says "then the attacker keeps the socket open" without a duration; CC holds 300 s with no P, as CA
  and CB, so the probe is observed over the same window.
- R0 order: (a), (b) during (a), (c) read from (a)'s log at its end (hold 170 s after its fill), (d) = `GC.heap_info`
  after `GC.run` before (a) plus the live dump `r0-0`, (e), (f), (g), as listed.
- The harness self-test (`HeaderStall --mode selftest`, `harness/selftest.txt`) passed 31/31 before R0: the varint
  encoder equals the shaded `CodedOutputStream`; the stall preamble decodes to version 28, op 81, L0 = 2,147,483,647,
  tag 0x0A, L1 = 2,147,479,552, tag 0x12, S = 2,147,475,456; `OpReadBlockProto.parseFrom(vintPrefixed(…))` of the
  preamble plus 64 KiB ends in "input ended unexpectedly" (not a size or negative-length error); the UF triplets parse as
  unknown field 15; the CC (stock `Sender`) and F (hand-written lengths) encodings parse back to complete ops. Note found
  by the self-test: a UF stream cut at a triplet boundary ends as "Message missing required fields" rather than
  "truncated message" (both are `InvalidProtocolBufferException`); this only changes the wording of the phase-R log line
  predicted in §2.7 for UF connections.

A1 (2026-12-07 21:40 MST, before the I1 build; implementation of the I1 patch of §2.8): 3.4.2's `PBHelperClient` has no
`LOG` field, so the patch also adds `private static final org.slf4j.Logger LOG =
org.slf4j.LoggerFactory.getLogger(PBHelperClient.class);` for its "U32-I1 largest vintPrefixed length so far" line. The
cap logic (`size < 0 || size > 65536` → `IOException("vintPrefixed length <size> exceeds cap 65536")`) is as designed.

**k₁ fixed** (2026-12-07 21:47 MST, after T2G-1's phase A, before any control; §2.8 rule, not an amendment): the first
`OutOfMemoryError` (`Java heap space`, `CodedInputStream.java:2945`) in the DataNode log is in the xceiver of src port
42752 = attacker connection **15** in `att.jsonl` (it had received 70,254,612 B when the DataNode closed it; 14
connections × 134,217,748 B were held). So **k₁ = 15**; CA: N_A = ⌊0.7 × (15 − 1)⌋ = **9** connections (histograms at
n = 1, 3, 6, 9 in CA-1, at 9 in CA-2/3); CB: N = k₁ + 16 = **31** connections at X = 1 MiB; CC: **31** connections.

D3 (2026-12-07 21:47 MST, before the controls; instrumentation only): every 2 GiB arm (T, CA, CB, CC, I1, UF) runs with
`-XX:+HeapDumpOnOutOfMemoryError` (it acts only on an OOM, which the controls predict does not happen) and the end-of-R
live dump; §2.3 names the T 2/4 GiB arms and UF. CB takes its live dump at n = 31 (`DUMP_AT_HISTO`).

A2 (2026-12-07 22:12 MST, during CA-1, before any I1 run; load procedure of arm I1): §2.8 gives I1 the load "as T-2G
(A up to 32, P, R)" and predicts that "every attacker connection [is] closed within 1 s of its 8th byte". With T's
phase-A stop rule (§2.5: phase A ends at the first server-side close) phase A would end after connection 1, because the
cap refuses every connection. To apply the stated load, I1's phase A continues past server-side closes
(`--continue-on-close 1`, set by `run.sh` for ARM=I1) and attempts all 32 connections of 128 MiB, then P (300 s,
1 MiB connections every 2 s) and R as in T. No other change.

A3 (2026-12-08 01:20 MST, during UF-1's dump analysis, before UF-2; instrument only): UF-1's OOM dump (2,491,624,038 B)
holds ≈ 72.7 M objects (the unknown-field `LiteralByteString`s and their `byte[1]`s); JDK 8 `jhat` was still
"resolving" after 12 min with 13 GB RSS, and it blocked the sequential batch. The UF OOM dumps are therefore counted
with a streaming HPROF parser (`harness/hprof-count.py`: instances of `LiteralByteString`, `UnknownFieldSet$Field`,
`ArrayList`, `DataXceiver`; `byte[]` by length; `Object[]` of length ≥ 100,000 and whether each is a Java-frame root and
of which thread serial) instead of `jhat` (`dump-analyze.sh` switches for `runs/UF-*/java_pid*.hprof`). UF-1's dump was
moved aside before `jhat` was stopped and is counted the same way. The holder's root and thread name for UF come from
R0 (g)'s live dump (one `ArrayList` of 2,796,202 `LiteralByteString`, a Java local of the attacker's
`DataXceiver … [Waiting for operation #1]` thread). No change to load, arms or budgets.
