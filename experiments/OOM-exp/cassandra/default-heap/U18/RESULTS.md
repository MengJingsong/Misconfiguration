# U18 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | U18 (OC-86), [stage 2 case file](../../cases/ByteBufferUtil.read--forged-peer-declared-length-internode/ByteBufferUtil.read--forged-peer-declared-length-internode.md); multi-frame form of stage 2's exploratory `OMULTI_r1` |
| Node | `pc34` (`node0.jason92-331069`, 40 cores, 257,828 MiB, OpenJDK 11.0.33.1); lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 U18` (unchanged) |
| Date | 2026-12-10, 04:27–05:05 EST (series 04:38:14–05:00:25) |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct** by `cassandra-env.sh` (no `MAX_HEAP_SIZE`): `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `-Xms31744M -Xmx31744M`, G1 16 MiB regions, 40 GC threads, in every run ([`run/D-T-1/resolved.txt`](run/D-T-1/resolved.txt), same in each run folder) |
| D-T | **3/3 `Java heap space`** + shipped heap dump + `kill -9` (exit 137); OOM thrown 1.17–1.55 s after the 17 frames, node gone 40.2–41.8 s after them (the dump took 36.5–38.5 s) |
| D-C | **0/1** (alive, `none`): 17 × 768 MiB arrays allocated and released, probe 185/185 |
| Category | **yes** ([`run/category.json`](run/category.json), frozen `verdict.py`) |
| Frozen sha256 | DESIGN.md `110e3068b43012fcc68fbe144e9b98e3e775b2690bdb3a69d0cdc971c06a0e8b` ([`run/design.sha256`](run/design.sha256); read-only copy [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md)) |
| Owner calls | none |

Design: [`DESIGN.md`](DESIGN.md). Frame count by the frozen formula k = ⌊R_H / r_L⌋ + 1 = ⌊1,984 / 122⌋ + 1 = **17 frames
on 17 connections** (L = 2,040,109,465 B), control C-768 on the same 17 connections. Order: D-C-1 first, then D-T-1..3
([`run/series.log`](run/series.log)). No run was INVALID, no rerun, no extra arm.

## Per-run table

t_send = the first payload frame (all 17 sent within 1 ms, [`client.log`](run/D-T-1/client.log)). "OOM thrown" = the GC
log's `Entering safepoint region: HeapDumper` (HotSpot starts the OOM heap dump at the throw), minus t_send.

| Run | S1 / S2 | Endpoint (`verdict.py`) | OOM thrown / node gone after t_send | GC just before | Holder at failure (dump) | Probe after t_send | Files |
|---|---|---|---|---|---|---|---|
| D-C-1 (C-768 × 17, JFR) | 17/17; 51/51/0/0 | **none** (alive at +60 s, SIGTERM exit 143) | — | `Humongous regions` max **833** = 17 × 49: all 17 arrays held at once; max 10-s STW 3.6 % | JFR: **17** `byte[]` of 805,306,384 B at `ByteBufferUtil.read:449`, on **17 distinct** `Messaging-EventLoop-3-*` threads, within 281 ms; 17 ERROR `EOFException … out of 805306368`; post: recv 119, proc 102, err 17, errbytes 272; live heap 63.5 MB before, 68.2 MB after the hold (`jvm.py`) | **185/185** ok | [`run/D-C-1/`](run/D-C-1/) |
| D-T-1 (T-heap × 17) | 17/17; 51/51/0/0 | **heap_OOM** | **1.47 s** / 40.77 s | 2 young + 4 `Pause Full (G1 Humongous Allocation)` 29,344 → 29,340 M (31,744 M), `Humongous regions: 1830->1830` | OOM thread: `ByteBufferUtil.read(:449)` ← `readWithVIntLength(:388)` ← `ReadResponse$Serializer.deserialize(:327)` ← `Message$Serializer.deserialize(:761)` ← `InboundMessageHandler.processSmallMessage(:166)` ← … ← `FrameDecoder.deliver(:322)`; histogram: **15 × `byte[]` 1,945.6 MiB** (29,188 MiB of 29,351 MiB shallow); dump 30,800,267,006 B (`f26aa709…`), deleted | 0/42 (first failure +54 ms: 2-s timeout) | [`run/D-T-1/`](run/D-T-1/) |
| D-T-2 | 17/17; 51/51/0/0 | **heap_OOM** | **1.17 s** / 41.84 s | same pattern, 4 Full GCs, 1,830 humongous regions | same stack; 15 × 1,945.6 MiB (of 29,311 MiB); dump 30,758,307,299 B (`632fdce0…`), deleted | 0/44 | [`run/D-T-2/`](run/D-T-2/) |
| D-T-3 | 17/17; 51/51/0/0 | **heap_OOM** | **1.55 s** / 40.19 s | same, 1,830 regions | same stack; 15 × 1,945.6 MiB (of 29,375 MiB); dump 30,825,438,868 B (`c71595ab…`), deleted | 0/43 | [`run/D-T-3/`](run/D-T-3/) |

Banners in each D-T `stdout.log` (lines 340–346, [`run/D-T-1/stdout-oom.txt`](run/D-T-1/stdout-oom.txt)):
`java.lang.OutOfMemoryError: Java heap space` → `Dumping heap to …` → `Heap dump file created [… in 36.5–38.5 secs]` →
`# java.lang.OutOfMemoryError: Java heap space` → `# Executing /bin/sh -c "kill -9 <pid>"`; `exit.txt` 137. No
`Requested array size exceeds VM limit` in any run (`vm_limit_seen: false`, [`run/series.log`](run/series.log)). GC
windows: [`run/D-T-1/gc-oom-window.txt`](run/D-T-1/gc-oom-window.txt), [`gcsum.txt`](run/D-T-1/gcsum.txt). OOM thread and
histogram: [`oome-thread.txt`](run/D-T-1/oome-thread.txt), [`hprofhist.txt`](run/D-T-1/hprofhist.txt) (each run folder).

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition | **yes, 3/3** from clean starts | D-T-1..3 `heap_OOM` ([`run/series.log`](run/series.log)) |
| V2 matched control (single run, as A17 prescribes) | **yes, 0/1** | D-C-1: same 17 connections and path, 768 MiB declared; alive, every array released, probe 100 % |
| V3 measurement | **yes** | U from the dump (15 live arrays of 2,040,109,465 B + 1 refused) and the GC log (1,830 humongous regions), and in D-C from JFR (17 × 805,306,384 B); K = 17 × 16-byte messages (`ReceivedBytes` 1,428 for the 51 pre-W, `ErrorBytes` 272 for 17 C-768 messages in D-C) |
| V5 initiating failure | **yes** | banner + dump + `kill -9` + exit 137 (3/3); OOM thread stack through `ByteBufferUtil.java:449` ← `ReadResponse.java:327` on the internode frame path (3/3 dumps); 4 `Pause Full (G1 Humongous Allocation)` without progress before it |
| V6 default constraints | **yes** | yaml diff = 2 bring-up keys ([`run/node-setup.txt`](run/node-setup.txt)); every other `conf/` file md5-identical to the base; heap-dump flag left shipped |
| V7 acceptable budget | **yes** | the shipped G1 default heap on this node, resolved by `cassandra-env.sh`, read from the JVM |

V4 (intervention) was not part of A17; stage 2's I-heap/I-VM arms stand at 2,048 MiB.

## What differs from stage 2's reading

- Stage 2's single run (`OMULTI_r1`, `MAX_HEAP_SIZE=31744M`, dumps off) had **16** arrays live (1,952 regions) when an
  allocation failed and died 5.4 s after t_send. Here **15** arrays were live (1,830 regions, 29,340 MiB) at the failure in
  all three runs: the failing request found ≈ 150 free regions (1,984 − 1,830 − ≈ 4 for other live data) but not 122 contiguous ones after the compacting Full GCs. The
  frozen k = 17 kept one spare frame above the 16 that could fit by count, which covers this.
- The node died ≈ 40 s after t_send instead of 5.4 s, because the shipped `-XX:+HeapDumpOnOutOfMemoryError` writes a
  ≈ 30.8 GB dump before `kill -9` (DESIGN §3 item 2); the OOM itself was thrown at +1.2–1.6 s. The probe failed from the
  first sample after t_send (its query stalled through the Full GCs and the dump safepoint).
- The budget is numerically the same as stage 2's hand-set 31,744 MiB; what changed is that `cassandra-env.sh` resolved it,
  on a node with twice the RAM (pc34 257,828 MiB vs pc82 ≈ 128,850 MiB; min(½ RAM, 31,744) is 31,744 on both).
- Against the single-frame readings: one 1.9 GiB frame survives at ≥ 2,048 MiB (stage 2), and the single-frame VM-limit
  kill no longer counts (owner 2026-12-10). At the shipped heap the `Java heap space` endpoint needs about
  ⌊R_H / 122⌋ + 1 concurrent frames: 17 × 26 bytes on 17 connections from one unauthenticated forged peer.

## Deviations and limits

- Freeze time: the DESIGN text says 04:50 EST; the hash was taken and the series started at 04:38:14 EST (clock read
  after writing). No reading existed before the freeze.
- Fix before the freeze: `post.sh`'s `eof-threads.txt` regex (DESIGN §8). After the freeze: none.
- One forged `from` address and all clients on the victim host (as stage 2); one node, x86_64.
- The 15-array count was not predicted exactly (DESIGN §5 said 1,830–1,952 regions, ≈ 16 arrays); it changes no verdict.

## Lessons

1. Trace the "reading so far" to its arm first: here it was stage 2's optional exploratory `O-multi`, and that form (not
   the counted single-frame VM-limit arm) is what had to be brought to 3/3.
2. Leaving the shipped `HeapDumpOnOutOfMemoryError` on gives V5 (OOM thread + holder histogram) for free at a 31 GiB heap
   (≈ 37 s, 31 GB, analysed and deleted per run); extend the death poll while the dump is written.
3. Write the multi-frame count in G1 regions with one spare frame: the count of arrays that fit by region number (16) was
   one more than fitted after compaction (15).
4. With Linger off, hold an `ssh` session for `systemd-run --user` scopes, and stop the remote `sleep` by PID afterwards
   (stopping the local `ssh` left it orphaned on the node).

## Node state

Nothing running on `pc34` (no Cassandra JVM, peer, probe or driver; ports 7000/7199/9042 free; `jvm.py leftovers` clean,
[`run/leftovers-final.txt`](run/leftovers-final.txt)). All three dumps deleted after analysis; distribution copy deleted;
GC logs gzipped. Run folder `pc34:/mydata/jingsong-oom/a17-U18/` = **4.0 MB** (harness, `runs/<run>/` logs and readings,
`yaml.diff`, `conf-md5*.txt`, `env.txt`). Lock left as found.
