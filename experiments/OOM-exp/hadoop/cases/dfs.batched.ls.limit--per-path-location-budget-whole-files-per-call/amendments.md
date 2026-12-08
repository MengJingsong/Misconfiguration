# B30 stage-2 amendments and implementation notes

Recorded by the stage-2 session (Jingsong, fresh OOM-agent session that did not write the design), dated (node clock, MST);
the frozen §1–§2 are unchanged (hash `daba9979…` recomputed with the case file's own `awk` command on 2026-12-07 16:05 MST,
before any run: match). Node `pc89` (lock `/mydata/s4/NODE-LOCK` taken 16:07:05 MST).

## Owner answers to the design's §2.9 open points (2026-12-07, given by the parent session on the owner's standing instructions)

1. **Direction:** B30 as designed (bypass · accounting mismatch of the per-response location budget × multiplicity), not C30.
2. **Main budget:** 8 GiB as designed; 2 and 4 GiB stay ladder rungs.
3. **No optional T-16G run with a release patch:** S1's A4 holder diagnostic is still running on `pc85`; `pc85` is not used
   and stage 2 does not wait for it.
4. **Golden state:** the built data are deleted after stage 2; the golden name directory may be kept if small.
5. **Replication 1** as designed.

## Implementation notes (no change to an arm, load, budget or prediction)

**N1 (2026-12-07 16:07 MST, before G): node directories.** On `pc89` `/mydata` is `root:root 755` (only `/mydata/jingsong-s4`
existed). `/mydata/s4` (lock) and `/mydata/jingsong-oom/B30` were created with `sudo mkdir` and `chown jason92:misconfiguration`
(as S1's N1); nothing else on the node was changed. `/mydata/jingsong-s4` was only read (the distribution copied to
`/mydata/jingsong-oom/B30/dist-base`, hdfs jar sha256 `3f9b7720…` = §2.3; the source `FSNamesystem.java` `4443993a…` = the
pinned file).

**N2 (2026-12-07 16:09 MST, before G): harness as built from S1's.** Copied from S1's `harness/` into this folder's
[`harness/`](harness/); changes:
- `BatchFlood.java`: `--paths <file>` sends the file's lines (the 100 distinct `d/f00 … d/f99`) as the path list instead of
  `--path` repeated `--m` times (§2.5). Nothing else changed (wave mode, decoding, logging).
- `StockBatch.java`: a path argument `@<file>` sends the file's lines as the path list (ST-D, I1-RD).
- `BuildConcat.java`: `<name>` may be a comma-separated list of targets built one after the other in one JVM (G builds
  `f00,…,f99`, each `total` 10,000 = 1 + one concat of 9,999); per-batch logic unchanged.
- `WriteWide.java` (new): `w/wide` = `fs.create(path, true, 65536, 1, 1048576)` and 10,000 × 1 MiB written through one stream,
  then `close()`; no concat.
- `golden.sh`: B30's G (§2.5): `/user/attacker/{d,w}`, the two builders, `fsck` of `d/f00` (with `-blocks`), `d/f99`, `d/` and
  `w/wide`, `BlocksTotal`/`MissingBlocks`, "maximum number of blocks" count, `golden/paths-d.txt`; DataNode 4 GiB (§2.3).
- `run.sh`: base directory `/mydata/jingsong-oom/B30`; DataNode `HADOOP_HEAPSIZE_MAX=4g` (§2.3; S1 used 2 GiB); default target
  `/user/attacker/d/f00`, `PATHS=<file>` for TD-8G/ST-D/I1-RD; attack cap default 600 s (§2.7: 10 min; 900 s at 12/16 GiB and
  the default heap); R0 steps (a)–(d) of §2.5 with the ≈ 1 s histogram loop (e) during (b) (`r0b-scan.txt`) and B (f) from
  `histo-base`; the endpoint detector also fires on the A2 timer file `oom-first.txt` (earlier than the log grep, same
  readings); `DUMPW0=1` (T-16G, §2.8 "no dump unless it OOMs in wave 0"): `-XX:+HeapDumpOnOutOfMemoryError` is set at start
  and switched off with `jinfo -flag -HeapDumpOnOutOfMemoryError` (a manageable flag) as soon as wave 0's 10 calls are back.
  Instruments, sampler, probe, thread-dump summaries, histograms, cleanup: as S1 (S1 N3, A2, A3).
- `summarize.py`: S1's, plus the §2.6 retained-tree ledger (`n_ans` = SUCCESS attack responses before the first OOM by the A2
  timer; `L_b`, `L_p` from `histo-endpoint`; `h_c` = handlers in the translator or `setupResponse` in the endpoint thread
  dump; `R_t = max(0, L_p − h_c × 10⁶)` × 763 B and its share of the live heap; `counts_for_B30` by the pre-registered rule).
- `batch.sh`, `mkdiag.sh`, `excerpt.sh`, `mkconf.sh`, `onoom.sh`, `hprof-oome.py`, `gcstw.py` (S1 N5's fixed version), `stwpre.py`,
  `jsum.py`, `NnProbe.java`: S1's, only the base directory / PID file name changed where they name one.
- I1 (diagnostic build 1): S1's `i1/apply-i1.py` unchanged, built with `mkdiag.sh` from `pc89`'s source copy (`4443993a…`);
  the diff [`harness/i1/i1-FSNamesystem.java.diff`](harness/i1/i1-FSNamesystem.java.diff) has the same changed lines as S1's;
  I1 hdfs jar sha256 `bf9ad1e9…` (base `3f9b7720…`).

**N3 (2026-12-07 16:30 MST, after R0, before T-8G run 1): safe-mode wait.** In R0 `hdfs dfsadmin -safemode wait` returned
at once with "Connection refused" (22 s after the start: the NameNode was still loading the 449 MB name directory with 1.01M
blocks), so R0's start check was empty (R0's readings are unaffected: every call returned full locations on `pc89`'s
DataNode, and the end check read `BlocksTotal` 1,010,000 / `MissingBlocks` 0). `run.sh` now polls `-safemode get` every 3 s
until "Safe mode is OFF" (≤ 900 s) before the start check; every counted run starts after that. No change to an arm.

**N4 (2026-12-07 16:45 MST, after T-8G run 1, readings only): first-OOM time in dump arms.** With
`-XX:+HeapDumpOnOutOfMemoryError` HotSpot prints the error and "Dumping heap" to the `.out`, writes the dump and only then runs
`-XX:OnOutOfMemoryError` (S1 A2's timer): in T-8G run 1 the `.out` line was seen at +146 s (the run log's "endpoint seen",
1 s polling; the endpoint thread dump and histogram completed at +151.6 s, before the dump), the 9.49 GB dump took 91 s, and
`oom-first.txt` read +255.8 s. In dump arms the first OOM is therefore the earlier of the two (`summarize.py` takes the
minimum; it was re-run for T-8G run 1). Without a dump the A2 timer is exact (S1). No change to an arm or a reading's source.

**N5 (2026-12-07 17:25 MST, after T-12G, readings only): endpoint thread dump behind the heap dump.** In T-12G the heap dump
(14.24 GB, 103.6 s) started before the endpoint `jcmd Thread.print`, which timed out (60 s, empty `threads-endpoint.txt`), and
`histo-endpoint` completed only after the dump (+392 s; the attacker had no answered call by then). So T-12G's `h_c` reads 0
and the ledger's `R_t` (38 %) is an artifact; its attribution rests on the rule's first clause, **n_ans = 0** (no attack call
was answered during the whole run: `calls_by_outcome` empty, no "Large response size"). The 2 s thread-dump samples
(`overlap.log`) show 10 handlers building from +2 s and 10 in `convert` after the endpoint. No change to an arm.

**Boundary rule applied (2026-12-07 17:22 MST, after T-12G and T-16G run 1; §2.7 "Boundary rule", pre-registered, not an
amendment).** T-12G OOMed (B30-attributed, n_ans = 0) and T-16G run 1 OOMed at +243 s in wave 1 after wave 0's 10 calls were
answered, with the §2.6 ledger at the endpoint: h_c = 10 handlers converting, L_p = 9,321,242 ≤ 10 × 10⁶, R_t = 0 → counts
for B30. 16 GiB is therefore the largest failing rung above 8 GiB: **T-16G runs 2 and 3** were appended to the batch (after
T-def, `DUMPW0=1`, 15 min cap). If T-def (30.0 GiB) also reaches a B30-attributed OOM, O10 adds two T-def runs.

## Amendments

**R0 pre-registered rules checked (2026-12-07 16:30 MST, after R0, before any T, control or intervention run).** R0 (8 GiB,
16:28:03 – 16:29:15 MST): (a) one path → 1 listing of **10,000** located blocks, 2,990,301 B; (b) `d/f00` × 100 → **100
listings × 10,000 = 1,000,000** blocks, 299,026,240 B (repeated paths accepted, each whole); (c) the 100 distinct files → the same,
300,010,956 B; (d) `w/wide` × 100 → 1,000,000 blocks of 1 MiB, 305,014,140 B. **r = 299.0 / 300.0 / 305.0 B per block** (design
294–300; `w/wide` +2.0 % over `d/f00`, prediction ≤ + 3 %). Per-block live sizes from the (e) histograms (B = 235.1 MB):
`histo-b-1` (the build complete, 1,000,100 `LocatedBlock`, 38,498 `LocatedBlockProto`) 876.4 MB → **lb ≈ 612 B**; `histo-b-2` /
`histo-b-3` (one / two whole trees + the 299 MB response `byte[]`) and `histo-b-end` (one retained tree, 756 MB) → **pb ≈ 757–764
B**; **s ≈ 1,372 B** (design 1,324–1,384) → S_call ≈ 1.37 GB. Neither O4 (no cap, no dedup) nor O5 (s and r within 25 %): §2.4
stands, `--m 100 --path d/f00` stays the T load. B (`histo-base`) 231.4 MB at 8 GiB (design ≈ 0.23 GB). Side reading: after
step (b) one whole tree of the last call stayed live until step (c)'s new connection (D7, as S1 R0). No OOM in R0 (no dump).

**A1 (2026-12-07 17:32 MST, after T-16G run 1, during CB run 1 (no reading of CB used); adds two runs, no change to an arm's load, budget or
prediction): T-12G repeats as well.** New evidence: T-16G run 1's endpoint counts for B30 by the §2.6 formula (h_c = 10, L_p =
9,321,242 ≤ 10 × 10⁶ → R_t = 0), but the formula bounds the in-flight protobuf trees by h_c × 10⁶, which is reached only when
every converting handler has finished its tree. Here all 10 handlers had been converting wave 1 for ≈ 170 s under ≥ 94 % STW
(`overlap.log`, +75 s → +243 s), the endpoint signature (13,361 MB = B + 10.0M `LocatedBlock` + 9.32M `LocatedBlockProto`) is
the one S1 read in CA-16G as ≈ 9.3 retained wave-0 trees (13,304 MB, 10.0M + 9.27M), and R0 (b) showed an answered call's tree
staying live on the same connection while the next call ran. So at 16 GiB the retained-tree holder (D7) cannot be excluded,
although the formula does not exclude the run. Change: the boundary rule's two extra runs are given to **both** candidate
rungs — T-16G runs 2–3 (by the formula, already queued) **and T-12G runs 2–3** (the largest failing rung above 8 GiB with
n_ans = 0, i.e. attributed without the formula's bound) — so that the boundary is reported with n/3 under either reading.
Runs: 25 → 27 planned (≤ 30). The 16 GiB result is reported with this caveat (§3, §4) and left to the owner.
