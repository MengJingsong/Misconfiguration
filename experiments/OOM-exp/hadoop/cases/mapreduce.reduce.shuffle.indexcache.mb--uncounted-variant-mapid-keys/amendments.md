# B8 stage-2 amendments and implementation notes (stage 2, 2026-12-06)

Stage 2 by a fresh OOM-agent session working as Jingsong on `pc91` (node lock `jingsong-B8-oom-stage2`, taken
2026-12-06 20:14 MST). Freeze hash checked before any run: `d5ef0b43672461b621b35ed267de50555cf75867027b6ae97a8245cbfed3a0b8`
(matches §2's last line).

## Design amendments after the freeze

**None.** Every arm, repetition, budget, control and intervention of §2.8 ran as frozen (20 runs on `pc91`,
2026-12-06 20:21 – 2026-12-07 02:13 MST, 5.9 h). The boundary fell between 3 and 3.5 GiB (0.5 GiB apart), so §2.8's bisect
was not needed.

## Implementation notes (not design changes), each written before the readings it affects

- **N1 (20:10, before R0).** Harness: `harness/IxFlood.java` (job + fetch loop, §2.5), `harness/run.sh` (one run),
  `harness/dump-analyze.sh` (JDK 8 `jhat` OQL; Eclipse MAT is not installed on `pc91`). The victim NodeManager runs in the
  foreground under a wrapper that records its exit status (`nm.exit`); NN, DN, RM via `--daemon` at 1 GiB each.
  "Heap after full GC" is read as the `Total` line of `jcmd GC.class_histogram` (it runs a full GC first; never during an
  attack). In plateau and OOM arms the attacker tries keys i = 0 … KEYS−1 once each; k = keys answered HTTP 200.
- **N2 (20:20, before R0).** I1 and I2 diagnostic builds: `copy-source.sh` copy at `/mydata/jingsong-oom/B8/src`, patches
  as §2.8 (`harness/i1-i2.diff`), `mvn -B package -DskipTests` per module (online Maven, per `environment.md`, instead of
  the design's `mvn -o`; BUILD SUCCESS, 10.5 s / 4.9 s). The rebuilt jars replace
  `share/hadoop/mapreduce/hadoop-mapreduce-client-{core,shuffle}-3.4.2.jar` in two separate distribution copies
  (`hadoop-i1`, `hadoop-i2`); they differ from the shipped jars only by the patched class and two missing
  `META-INF/{LICENSE,NOTICE}.txt` files (977/977 and 20/20 classes). I2 adds a static log line
  `ShuffleChannelHandler (B8-I2) loaded` (logged on the first connection), I1 `IndexCache (B8-I1) created`.
- **N3 (20:26, after R0, before the T arms).** R0 gate passed at L = 4,000 (§3), so every arm uses L = 4,000; the vmem rule
  is not applied (the attacker job and two victim jobs ran without a vmem kill). Heap growth per key after full GC was
  8,709 B against e = 8,289 ± 1 %; the class breakdown puts ≈ 8,288 B per key in the D1 entry's own objects and the rest
  (≈ 8 MB over 20,000 keys) in bounded holders (the D2 path cache's strings/URIs, ≈ 2,405 entries; netty queues). B (heap
  after full GC, attacker application running, empty cache) = 24.4 MB, below the design's 40–100 MiB. **The bands of
  §2.4 are not changed**; readings are compared with them as frozen (row O7 covers a k outside the band).
- **N4 (20:31, after T-2G run 1, before any control).** k₁ = 250,946 (the accepted keys before the NodeManager stopped
  answering); CC's k_C = ⌊0.7 × (k₁ − 1)⌋ = **175,661**, fixed now as §2.8 requires. Spec lines for CC, I1 (×3), I2,
  I3 appended to `harness/spec.txt` in §2.8 order (I1/I2 point at the `hadoop-i1`/`hadoop-i2` copies; I3 sets the knob
  to 1 in the NodeManager's `yarn-site.xml` only).
- **N5 (20:35, after T-2G run 1).** `dump-analyze.sh`: jhat's `heap.livepaths` worked on R0's 228 MB dump but threw
  `InvocationTargetException` on T-2G run 1's 2.17 GB dump; from run 2 on the script lists the referrers of key_0 and their
  referrers instead (the holder chain is also shown by the counts of `IndexInformation`/`char[4000]` and by the
  `IndexCache` field values). Installed between runs by an atomic `mv`.
- **N6 (20:43, after T-2G run 2, before run 3's dump analysis).** The referrers query of N5 failed the same way: an OOM dump
  holds `String`s whose `value` is still null, and the filter dereferenced it. Guard `s.value != null` added; installed
  by atomic `mv`. T-2G runs 1–2 therefore have no holder-chain line; their dumps give the entry counts and the
  `IndexCache` field values only (dumps already deleted per §2.7).
  T-2G run 3's chain line printed only the first referrer class (`ConcurrentHashMap$Node`): the script's HTML-tag
  stripper removed the text after a `<-` separator. The separator is `FROM` from T-1G on (20:49).
- **N7 (2026-12-07 02:15, after the batch; reading method only).** T-3.5G's attacker was ended by the arm's 45-min fetch budget
  (`timeout 2700`) before it printed its TOTAL line; its k is read from its last per-second line (k = 705,202 accepted keys).
  The session paused for the usage limit from 00:24 to 02:11; the detached batch driver kept running and lost no run.
