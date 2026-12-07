# B9 stage-2 amendments and implementation notes

Recorded by the stage-2 session (Jingsong, fresh OOM-agent session), dated (node clock, MST); the frozen §1–§2 are unchanged
(hash `e64bfd7c…` checked 2026-12-06 23:55 MST before any run). Node `pc99` (lock taken 23:56:47 MST).

## Implementation notes (no change to an arm, load, budget or prediction)

**N1 (2026-12-07 00:03 MST, during step G, before R0): builder retries.** The first builder run reached 150,001 blocks in
≈ 60 s (≈ 2,500–2,900 one-byte files/s with P = 128) and then stopped: the 10,000-file bursts exhaust the client's ephemeral
ports (each file is one DataNode pipeline connection that ends in TIME_WAIT; `ip_local_port_range` 32768–60999),
`DataStreamer` gets `BindException: Cannot assign requested address`, excludes the only DataNode, and `addBlock` answers
"could only be written to 0 of the 1 minReplication nodes … 1 node(s) are excluded"; one source file failed its 6 tries and the
main thread died. Change: a file is retried up to 60 times with a 0.5–3 s backoff, and the pool threads are daemons. The builder
was restarted with the daemons left up (`golden.sh` with `RESUME=1`); it deletes the unconcatenated sources of the interrupted
batch and continues from the file's length (150,001), so its batch numbers restart at 0. The NameNode rejected nothing:
every concat up to 150,001 blocks returned SUCCESS (no "File has reached the limit on maximum number of blocks"; O4 not observed).

**N2 (2026-12-07 00:05 MST, before R0): the legal file is exactly 10,000 blocks.** §2.3 says "one file of exactly 10,000
one-byte blocks … ten concats of 1,000"; the target starts with its own 1-byte block, so the builder concats 9 × 1,000 + 999
sources (it always stops at the requested total). Same for `big`: 1 + 104 × 10,000 + 8,575 = 1,048,576 (as §2.5).

**N3 (2026-12-07 00:10 MST, before R0): R0 order and readings.** R0 runs (a), then (c), then (b): (b) leaves one built
response on a closed connection, which U6 (amendment A1) showed stays reachable from the Listener's accept key until the next
connection is accepted, so (b) goes last. (b) takes `histo-b1` with the response held (60 s), `histo-b2` 10 s after the close
(the design's "back to B ± 20 MiB" reading) and `histo-b3` after one new client connection (extra, after the design's
readings). (d) B is the full-GC histogram taken 30 s after safe mode OFF (`histo-base`, which every run takes before its
attacker). The `BlocksMap`/`INodeMap` capacities are read from the NameNode log ("Computing capacity for map").

**N4 (2026-12-07 00:10 MST, before any ramp): ramp steps.** The 2 GiB ramp uses §2.4's steps 10k, 20k, 40k, 80k, 160k, 320k
and continues geometrically with 640k and N (60 s each) in case no OOM occurs by 320k; the 8 GiB ramp uses 160k, 320k, 640k,
N. The attacker is stopped at the first OOM (`STOPATOOM=1`); n₁ is the step current when the NameNode logs its first
`OutOfMemoryError`. Each run's endpoint check reads the NameNode `.log` and `.out` once per second.

**N5 (2026-12-07 00:10 MST): instruments as built.** `harness/run.sh` per run: fresh distribution copy, the golden name
directory copied in, NameNode in a transient systemd scope with `MemorySwapMax=0` (as C1/U2/U6), DataNode 4 GiB on
`golden/data`, `ulimit -n 65536` in the daemon shell; 1 s sampler (RSS, `SentBytes`, `RpcProcessingTimeNumOps`,
`CallQueueLength`, `NumOpenConnections`, `GetBlockLocations`, `GetListingOps`), `jstat -gc` 1 s, GC log, probe; a full-GC class
histogram 30 s after safe mode OFF (`histo-base`), a thread dump at the endpoint (`threads-endpoint`, to count handlers inside
`createLocatedBlocks` / `PBHelperClient` / `setupResponseForProtobuf`) and at attack end; heap dumps in the 2 and 4 GiB arms,
analysed with jhat OQL (`harness/dump-analyze.sh`) for T-2G and T-4G, then deleted (size and sha256 prefix kept). The attacker
`LocFlood` uses a 6 GiB client heap (it decodes the first whole response once).

**N6 (2026-12-07 00:22 MST, during R0, before R0 (c) and any T arm): attacker parse fix.** `LocFlood` parsed the RPC response
header from its 1 MiB read buffer *after* it had reused that buffer for the rest of the body, so every response after the
first (which is decoded whole) was misread and the connection was reopened; R0 (a) therefore has one valid call (the decoded
one) and ≈ 120 further server-side builds whose replies the client discarded as unparsable. Fixed (header parsed from the
first chunk before the rest is read) and recompiled before R0 (c); the R0 (a) attacker was stopped by hand after 540 s.
No other run used the faulty program. R0 (c) (4 whole-file calls, read mode) supplies the repeated per-call readings.

## Amendments

**A1 (2026-12-07 02:12 MST, after the 2 and 8 GiB ramps, before the refine ramp and any T, control or intervention run):
refine-ramp steps, dump analysis scope, run order.** The session paused for the usage limit at 00:30 MST with batch 1
(R0, ramp 2 GiB, ramp 8 GiB) left running; it ended normally at 00:43 MST (no failed run, no daemon left). The ramps put
n₁(2 GiB) in (80k, 160k] and n₁(8 GiB) in (640k, 1,048,576]. Changes:
1. **Refine ramp at 2 GiB:** §2.5 asks for one further ramp "between the last surviving and the failing step (halving,
   2 steps)". A ramp cannot branch, so it runs 100k, 120k, 140k, 160k (60 s each, stop at the first OOM): the same interval
   at 20k resolution. **n₁(2 GiB)** = the step current at the first OOM; **CA2 n = ⌊0.7 n₁⌋**, fixed in a dated line below
   before any CA2 run.
2. **Dump analysis:** heap dumps are taken in every 2 and 4 GiB run (§2.3), but jhat analysis runs only on T-2G-1 and T-4G
   (≈ 2–4 GB dumps; the 6–7 h budget). T-2G-2/-3 rely on their endpoint thread dumps and first-error stacks; their dumps are
   deleted unanalysed (size and sha256 prefix kept).
3. **Run order:** refine ramp, T-2G × 3, T-4G, T-8G, T-16G, T-def, CA × 3; then CA2 × 3, L, ST, I1 × 3, I1-RD; then I2.
   T-2G-1 also runs the unpatched `hadoop fs -cat` of `big` after its recovery window (the "supporting unpatched attempt" of
   §2.8 I1-RD). I1-RD runs a 30 s single-connection 10,000-block load and then the same `hadoop fs -cat` on build 1.
4. **I2 (supporting):** `harness/i2.sh`: fresh format on build 2 (separate name and data directories), NameNode at 8 GiB,
   the builder as G with batches of 10,000 (so the first concat, to 10,001 blocks, is the one past the limit); then the
   NameNode restarted at 2 GiB and `--op loc --c 10 --n <file length>` for 300 s with the probe.
No change to loads, budgets or predictions.

**n₁ and CA2 fixed (2026-12-07 02:21 MST, after the refine ramp, before any CA2 run):** the refine ramp's first
`OutOfMemoryError` came 36 s into its first step (n = 100,000); the first ramp's 80,000 step survived 60 s (417 calls).
**n₁(2 GiB) = 100,000** blocks per call (in (80k, 100k]). **CA2 n = ⌊0.7 × 100,000⌋ = 70,000.** n₁(8 GiB) stays the ramp's
bracket (640k, 1,048,576] (no refine run at 8 GiB in §2.5).

**A2 (2026-12-07 02:39 MST, during T-2G-1's dump analysis, before any T-2G-2 or later reading): endpoint histogram instead
of jhat.** jhat needed > 10 min only to resolve the 2.38 GB T-2G-1 dump (39.1 M objects) and had not started its queries;
at that rate the dump analyses of A1.2 would take ≥ 1 h of the remaining budget. Changes: (1) jhat is stopped and skipped
(`SKIP-JHAT` file); every dump is deleted after recording its size and sha256 prefix; (2) from T-2G-2 on, every
non-ramp run takes a full-GC class histogram right after the endpoint thread dump (`histo-endpoint`, after the first
`OutOfMemoryError`, so it reads what is live at the failure without altering the path to it); (3) T-2G-1's holder evidence
is its endpoint thread dump, first-error stacks and end histogram (`histo-end`). V5's "histogram … at or near failure
showing the claimed holder" is met by `histo-endpoint`. No change to loads, budgets or predictions; the §2.6 "dump shows
D1 ≥ 80 % of used heap" reading is judged on the endpoint histogram's D1 classes instead (the share of the live heap they
take).
