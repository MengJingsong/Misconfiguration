# U34 — amendments after the freeze (stage 2)

Case file: [`FSImageFormatProtobuf.loadSecretManagerSection--uploaded-image-declared-count-fails-every-start.md`](FSImageFormatProtobuf.loadSecretManagerSection--uploaded-image-declared-count-fails-every-start.md).

**Freeze hash checked before any run** (2026-12-07 23:17 MST = 2026-12-08 06:17 UTC), with the rule on the case file's
freeze line (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`):
`dd21363c41b15eed845c41e003d9c846e7062b72f74bd73ee87f5a915c77d70e` = the recorded value. Harness files as frozen:
`mkimage.py` sha256 `c5971d10…` and `ImgCheck.java` sha256 `02593215…` (both = §2.5).

Stage 2 runs as a fresh OOM-agent session working as Jingsong (it did not write the design). Node `pc85` only; lock
`mkdir /mydata/s4/NODE-LOCK` taken 2026-12-07 23:18:19 MST (owner line `jingsong-U34-oom-stage2`, cap ≤ 4 h node time,
≤ 35 runs). Run data `/mydata/jingsong-oom/U34/`. pc85 at the start: no Java process, no lock, `/mydata` 707 GB free,
base hdfs jar sha256 `87f1a7ae…` (= §2.3).

## A1 (2026-12-08, before any run): coordinator's answers to §2.11

Given by the coordinator on the owner's standing rules of 2026-12-06/07; the owner may revise them at filing.

1. **F1 / I1:** proceed as designed. The verdict rests on the T arms (the OOM is the endpoint at every start of the
   unmodified build; a refused single allocation counts, owner 2026-12-06). I1's "no OOM but still an outage" is recorded
   as a result and flagged in §4 as an owner note; it does not change the verdict rule.
2. **3 runs × 3 starts per budget (9/9)** is accepted as the reading of "every restart fails, 3/3" (it satisfies both
   readings).
3. **Golden with the format-time `fsimage_0` removed by hand:** accepted (equivalent to a NameNode whose retention already
   dropped it; it makes "one upload purges nothing" exact). Recorded.
4. **Side findings** (namespace replacement in CS/CW, the two-upload purge, the blocked-checkpoint note): recorded in §4 as
   owner notes, not tested beyond the controls, not filed as candidates.
5. **Budgets:** 2 GiB + JVM default; optional arms (A-CM, A-HS-2G, A-HS-8G) only if time allows, in the §2.8 order.
6. **Attacker** on pc85 against the FQDN; a second host is left to stage 3-b.

## A2 (2026-12-07 23:30 MST, before R0 and every counted run): harness as built; details that are not design changes

- **Harness** ([`harness/`](harness/), copied to `/mydata/jingsong-oom/U34/harness/` on pc85): `lib.sh` (NameNode start/stop
  exactly as §2.3: foreground `hdfs namenode` in `sudo -n systemd-run --scope -p MemorySwapMax=0`, `HDFS_NAMENODE_OPTS` = the §2.3
  instrument flags, `/usr/bin/prlimit --nofile=65536:65536` **inside** the scope, `sh -c` writes the JVM's pid and
  `/proc/<pid>/limits` before `exec`; `exit` = status + epoch ms; stop = `kill -TERM`, ≤ 60 s; DataNode 1 GiB by the same scope
  method; probe; listings; dump analysis), `golden.sh` (step G), `run.sh` (one run, §2.6 steps 1–8), `batch.sh` (detached
  spec runner; PID in `/mydata/s4/DRIVER-jingsong-U34.pid`), `mkdiag.sh` + `i1/apply-i1.py` + `i2/apply-i2.py` (diagnostic
  builds; diffs `i1/i1-FSImageFormatProtobuf.java.diff`, `i2/i2-ImageServlet.java.diff`, logs `i*/build-i*.log`),
  `hprof-arrays.py` (new: live bytes and the largest arrays of a dump), and U31's `mkconf.sh` and `hprof-oome.py`
  unchanged. `mkimage.py` and `ImgCheck.java` as frozen (sha256 checked); `ImgCheck` compiled with JDK 8 against dist-base.
- **Builds:** `dist-base` = `cp -a` of the read-only distribution, hdfs jar `87f1a7ae…` (= §2.3). `dist-i1`: 6 + 4 inner
  `FSImageFormatProtobuf*.class` replaced, jar `9838609e…`. `dist-i2`: 6 `ImageServlet*.class` replaced, jar `c93e172d…`. Source
  sha256 checked (`c29449f3…`, `45bd9fd2…`). I2's check message is "Uploaded image fsimage.ckpt_<T> rejected: SECRET_MANAGER
  declares <n> entries in <len> bytes"; a compressed image (codec set; not at defaults) skips the count check.
- **Upload headers:** every attacker PUT (P1, P2, P3) sends `Content-Type: application/octet-stream` and
  `Content-Transfer-Encoding: binary`, the two headers Hadoop's own uploader sets (`TransferFsImage.java:335-336`). Reason:
  curl's `--data-binary` otherwise sends `application/x-www-form-urlencoded`, and Jetty 9.4 treats a form-encoded PUT body as
  form parameters, which would consume the image body before the servlet reads it. Still no Hadoop client and no user name.
- **Golden** (built 23:24:51–23:25:41 MST): format `CID-u34` → `fsimage_0`; NN 4 GiB + DN; `/user/victim` (owner victim),
  `keep.bin` 1 MiB random as victim, sha256 `f98b038a…`; safemode enter / `saveNamespace` / leave → **G = 11**; fsck HEALTHY,
  1 block. The NN stopped by SIGTERM (exit 143) leaves its segment open: the golden name dir is `edits_1-11` (finalized),
  `edits_inprogress_12`, `fsimage_11` (650 B) + `.md5`, `seen_txid` 12, `VERSION`; `fsimage_0` + `.md5` removed by hand (A1
  item 3). A run's baseline start recovers `edits_inprogress_12` and opens its own segment, so L1 is expected to hold one
  image and one in-progress segment (the abort rule of §2.6 step 3 is applied to L1 as written). Check start of a copy: ready,
  "Loaded image for txid 11", `keep.bin` matches.
- **Starts and readiness:** a start's outcome is whichever comes first of `exit` and readiness (JMX `State` = active and
  `hdfs dfs -ls /` exit 0), deadline 300 s (180 s for baseline and recovery). For a ready start in CR/CW/I1-CW/I2/I2-CW the
  harness waits until the victim's `keep.bin` reads back (≤ 120 s, the DN re-registers), then runs `hdfs fsck /`, then stops
  the NN; in CS it records `hdfs dfs -ls /`. The probe is restarted per run and runs from the baseline to the end of the run.
- **Data trimming:** at the end of each run the run's `name/`, `data/`, `tmp/` copies, the downloaded `real.img` and the
  P-CW payload are deleted (sizes and sha256 stay in `attack.log`); dumps are deleted after the analysis of start 1 (size
  and sha256 prefix in `deleted-dumps.txt`).

## A3 (2026-12-07 23:31 MST, after t2g-1, before t2g-2): log line only

`run.sh`'s per-start summary line grepped "OutOfMemoryError" and so printed the JVM's `-XX:+HeapDumpOnOutOfMemoryError` flag
line as the "first error" in r0/t2g-1's `run.log` (cosmetic; `nn.out` is the record). From t2g-2 on it greps for a line that
starts with a Java exception class name and adds the "Exiting with status" text. No other change; the remaining arms run from
[`harness/spec-main.txt`](harness/spec-main.txt) in the §2.8 order (detached `batch.sh`, PID 2495698, started 23:31:38 MST).

## Run state (updated as the runs go)

- 2026-12-07 23:33 MST: golden built (G = 11). R0 done (all R0 rules pass). t2g-1 done (3/3 starts OOM at `:536`, exit 1;
  recovery OK). Detached batch `harness/spec-main.txt` running on pc85 (driver PID 2495698, recorded in
  `/mydata/s4/DRIVER-jingsong-U34.pid`; it removes the PID file when done), 26 runs: t2g-2 … ahs8g-1. Run data
  `/mydata/jingsong-oom/U34/runs/<run>/`; batch log `/mydata/jingsong-oom/U34/logs/batch.log`. Lock held.
- 2026-12-08 00:59:45 MST: batch finished, 26/26 runs rc 0, no Hadoop JVM left after any run; no abort (L1 rule), no O6,
  no O7. Total 28 runs (r0, t2g-1 foreground; 26 batched). Small records copied to [`logs/`](logs/) (`summary.tsv` = every
  start). Dumps analysed (start 1 of each OOM run) and all 24 deleted (`logs/deleted-dumps.txt`).
- 2026-12-08 01:00:46 MST: **stage 2 complete.** pc85: `dist-base`, `dist-i1`, `dist-i2` and every run's `name/`, `data/`,
  `tmp/` copy deleted; `/mydata/jingsong-oom/U34/` = `golden/` (2.5 MB), `runs/` (logs and listings, 21 MB), `harness/`,
  `logs/` (24 MB in all); no NameNode/DataNode JVM, no probe, no driver (`/mydata/s4/DRIVER-jingsong-U34.pid` removed by the
  driver); lock `/mydata/s4/NODE-LOCK` removed. `S1`, `S1-holder`, `U31` untouched. §3–§4 of the case file filled.
