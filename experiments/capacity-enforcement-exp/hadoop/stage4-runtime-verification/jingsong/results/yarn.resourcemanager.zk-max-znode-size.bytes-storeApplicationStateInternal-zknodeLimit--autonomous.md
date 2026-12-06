# yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous — stage-4 results  <!-- file: results/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous.md -->

> **Case:** [`yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous.md) (Jingsong's queue, order 65; `ZKRMStateStore.java:853`, `if (appStateData.length <= zknodeLimit)` in `ZKRMStateStore.storeApplicationStateInternal`)
>
> **Status:** verdict filed (2026-12-06): run 1 done at both tiers (cluster tier restarted once after runbook defect 1), self-checked; no run 2. Unit **Confirmed — caps only on some paths (bypass)** (row U3); cluster **Not confirmed** (row C4: frozen disk/heap bands missed)
>
> **Outcome class:** **weak true positive** — stage-3 estimate `positive` against the unit-tier effect `caps only on some paths (bypass)` (counted as `caps`); the cluster tier did not settle the effect under its frozen bands ([definition](../../../../stage4-runtime-verification/README.md#outcome-class)). Owner call in §8: read with the source's three writes per app, the cluster tier is C5 and the class **true positive**.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4 and A6–A8 (A9 changes the cluster instrument only); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-06). Paths below are relative to
`~/writeup-hadoop/out/o65/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous.md` carries the dated
amendments A1–A9 and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md`
the version frozen before run 1, `run1/case.FROZEN-A9.md` the version after the runbook-defect fix A9).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-06 outside the repository (not yet committed; repository HEAD at the run `04454d742`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `1ce0e9840ed192ef7dacaffe30fff315c54e9b4ea38c0f864911a46d1ec524ad` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-05 22:57:41 MST = 2026-12-06 00:57:41 EST, before any reading): sha256 `a9d417c7d06d072e5c4bc45f5d98689dadf9f424dad88af9124b95a83c9a0c8a`** (`run1/case.FROZEN.md`, `run1/freeze.txt`). After the runbook-defect fix A9 (written about 23:04 MST, before the cluster restart at 23:07:26 MST; §3): sha256 `ab779a6e96d58a0c791dba52ade8df2a30d41c1d01dcec874dc42decc1b66044` (`run1/case.FROZEN-A9.md`). Section D was added after the run, so the case file now differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `48819eee69a9dda5cddde9fbbde1e7b51e64e3a353c5e2b2a7a7c39e51b752c5`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `243dca8ecc17450fe41aa5c4a717b12f37ede12c8548efbd64affb478e86699f`, identical before and after A9 (A9 sits above B3f). |
| **Harness** | `harness/` (not committed; copied to the run folder): `ZnodeLimitMethods.java.txt` (B2 + A2, inserted into the copy's `TestZKRMStateStore.java`; md5 `ae2ff077`), `unit-run.sh` (`71b2f93c`), `cluster-run.sh` (B3 + A5/A6 + A9, `9bc0a711`; first attempt `852f93f1`), `TxnSizes.java` (A9, `2cd3d825`), `driver.sh` (`4a6e318b`), `amend.py` (wrote A1–A8, `cb8461f3`), `eval.py` (applies the frozen A3/A4 and A7/A8 criteria to the raw CSVs, `e2deb219`). Instrument checks before run 1: `unit-run.sh --compile-only` BUILD SUCCESS (22:53 MST); a throw-away ZooKeeper on port 2191 (22:55 MST): `ruok`/`mntr`/`srvr` over a socket, a 1000-byte znode read back by `ZooKeeperMain stat` (dataLength 1000, dataVersion 0) and `zk_approximate_data_size` +1002 (= 1000 + path length 2), `jmap -histo:live` readable; all shell scripts `bash -n` clean. A9's `TxnSizes` was checked on the first attempt's log before the restart: K1's create = 1777 B, the same as its dataVersion-0 stat; no transaction for the refused K3. |
| **Tiers and values** | Unit: `ZKRMStateStore` on Curator's in-JVM `TestingServer` (ZooKeeper 3.8.4), L = 65536 / 262144 / 1048576 (default); S = L−1, L, L+1, L+50 000 (+ S0, the 115 536-byte cross arm and the update arm), S found to the byte. Cluster: standalone ZooKeeper 3.8.4 + HDFS + YARN on `pc82`, L = 131072 / 524288 / 1048576 (default), MapReduce pi with the AM environment padded by P = 0 … 768 000 B, plus a calibrated pair at S = L and S = L + 1. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-06) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: bytes of one app znode in ZooKeeper (heap data tree, transaction log); the operand is the serialized `ApplicationStateData` length. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 65536/262144/1048576; B3b 131072/524288/1048576. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A5–A7) | B2d/B3d read dataLength and `zk_approximate_data_size`; added Δ`zk_approximate_data_size`/Δznodes at the unit tier, and at the cluster tier the transaction-log bytes (`preAllocSize=1` KiB) and the ZooKeeper JVM's live `[B` bytes. Unit-tier ZooKeeper heap is not separable (named gap). |
| A. Core question | usage driven to the limit and past it | Partly → Met (A2, A6) | Unit S = L−1/L/L+1 to the byte; cluster arms were tens of KB from L, so a calibrated S = L / L + 1 pair (K4–K6) was added. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction in numbers or a clear relation | Partly → Met (A3, A7) | Unit made exact (ΔapproxDataSize = S + 79); cluster `≈` replaced by bands. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid, other-limit, not-at-boundary, counter-vs-resource and catch-all rows, an order and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | `StoreLimitException` / app FAILED with the key's message, RM DEBUG size line, no znode, and S = L stored vs S = L + 1 refused at two L. |
| B. Logic | alternative explanations and their controls | Met | L well below `jute.maxbuffer` rules out ZooKeeper refusing; same S at two L; P = 0 baselines; `testZKNodeLimit` control. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` into the shared `~/.m2`, `start-dfs.sh`/`start-yarn.sh` (no SSH to localhost), `mvn package -Pdist` replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | Retry settings for the default-L arm, executor timeouts, arm order, waits, output formats; the calibration arithmetic. |
| D. Runnable | prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 657 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 22:49:29 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | ≤ 1.05 MB per state in a 2 GB test JVM; AM environment ≤ 768 KB in 64 000-byte variables (below the 128 KiB per-string exec limit and the 2 MiB total). |
| D. Runnable | load-bearing citations spot-checked | Met | `ZKRMStateStore.java:223, 324-325, 845-865, 867-908`; `RMStateStore.java:236-256`; `RMAppImpl.java:238-242, 1465-1473`; `YarnConfiguration.java:870-872`; `yarn-default.xml:737-742`; `ZKCuratorManager.java:410-420, 457-490`; `hadoop-project/pom.xml:106-107` (ZooKeeper 3.8.4, Curator 5.2.0); ZooKeeper 3.8.4 by `javap`: `NIOServerCnxn.readLength` refuses a packet longer than `BinaryInputArchive.maxBuffer` (`jute.maxbuffer`, default 1 048 575), `DataTree.approximateDataSize` = Σ (path length + data length), `ZKDatabase.addCommittedProposal` keeps proposals with their `Request`. All as cited. **Missed by the audit:** the launch-time rewrite of the full state (`RMAppImpl.java:1055-1068`) and the pruning of the final update (`RMStateStore.java:281-282, 304-335`); see §3, §4.2 and §8. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property checked from inside | A1 (2026-12-06) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | One JVM per method, fixed times, the N search, arm order with the default L−1 last, reduced ZooKeeper retries, executor timeouts, Δ`zk_approximate_data_size` | A2 | The store methods are `synchronized`; with 1000 × 1 s retries a ZooKeeper-side refusal would stall the method for 17 min. |
| 3 | Exact unit predictions from the source count | A3 | `≈` and "may" are not decidable. |
| 4 | Complete B2g with order, verdict and Effect; the default L−1 arm as a side row | A4 | Every outcome needs a row; B2b keeps only this key's check under test. |
| 5 | Cluster on the node: distribution copy, `--daemon`, explicit waits, RM DEBUG size line, ZooKeeper 4lw and `preAllocSize=1` | A5 | No SSH to localhost; S of a refused app becomes observed instead of inferred. |
| 6 | Calibrated arms at S = L and S = L + 1, the same P at two L, per-arm readings | A6 | The as-filed arms stayed tens of KB from L. |
| 7 | Bands and a complete B3g | A7, A8 | `≈` is not decidable; every outcome needs a row. |
| 8 | B1's "ZK data size unchanged" for refused apps is decided by `zk_approximate_data_size`, not zxid | A6 (in the runbook) | Every `ZooKeeperMain` stat opens a session, which moves zxid. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05/06 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, module tests online from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| ZooKeeper | 3.8.4 (`zookeeper-3.8.4.jar` of the distribution; Curator 5.2.0 `TestingServer` at the unit tier); `jute.maxbuffer` unset (1 048 575) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `04454d742` → `$R/src` (`run1/copy-source.log`) |
| Case-file version / harness | as filed `1ce0e984…` + A1–A8 (frozen `a9d417c7…`) + A9 (`ab779a6e…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc82:/mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1/logs/` (gzipped; bulk data deleted) |

## 3. Runbook defects

1. **Cluster tier, creation size (A9).** First attempt (22:59:19–23:06:58 MST, `run1/cluster-attempt1/`): K2's first `stat`, 6 s after
   submission, read 66 017 B at **dataVersion 1** (`run1/cluster-attempt1/arms.csv`). The RM rewrites the app znode with the full state
   when the AM launches (`RMAppImpl.java:1055-1068`), 0.26–1.76 s after the create (0.82 s for K2), so the creation size cannot be caught by polling
   `stat`; K4–K6 could not be calibrated ("K2 gave no S", `cluster-run.log`), and row C0 (an accepted arm without a dataVersion-0 stat)
   made the attempt Invalid. Fix (A9, before the restart; claim, bands and rows unchanged, B3f–B3h hash unchanged): S of an accepted app
   is the data length of the create sub-operation for its znode in ZooKeeper's transaction log (`harness/TxnSizes.java`), and every
   `setData` on the znode is listed too. Known-answer check on the first attempt's log: K1 create 1777 B = its dataVersion-0 stat.
   The cluster tier restarted from its beginning with fresh ZooKeeper, HDFS and YARN data (23:07:26–23:17:16 MST). The first attempt's
   readings are not used; its sizes agree with the restart's (K1 1777, K3 257 835 refused, K9 create 449 877, K10 769 949 refused;
   `run1/cluster-attempt1/txn-sizes-attempt1.csv`).

No defect at the unit tier: every step ran as written in the amended file.

## 4. Run 1

**Scope:** both tiers, all arms (K12 informational included). Detached driver `harness/driver.sh` (PID 3153023 in
`/mydata/s4/DRIVER-jingsong-h65.pid`; unit tier 22:57:45–22:59:18 MST, cluster attempt 1 22:59:19–23:06:58 MST) and the cluster restart
(PID 3169747 in the same file, 23:07:26–23:17:16 MST); both exited, the PID file removed.
**Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`; evaluations `run1/unit-eval.txt`,
`run1/cluster-eval.txt` (`harness/eval.py`, the frozen criteria).

### 4.1 Readings

**Unit tier** — each method's surefire report `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/*.txt`). Both arm JVMs:
`maxMemory=2024275968`, `4lw=*`, `mntr` working, ZooKeeper `3.8.4` (`ZNL-JVM` lines). Values from `run1/unit/znl-lines.txt`
(`ZNL` lines of the surefire outputs; excerpts `run1/unit/test*-output.excerpt.txt`). Path length 79 in every arm.

| L | Arm | S | Thrown | dataLength | ΔapproxDataSize | Δznodes |
|---|---|---|---|---|---|---|
| 65536 | S0 | 41 | — | 41 | 120 | +1 |
| 65536 | L−1 | 65 535 | — | 65 535 | 65 614 | +1 |
| 65536 | L | 65 536 | — | 65 536 | 65 615 | +1 |
| 65536 | L+1 | 65 537 | `StoreLimitException` | null | 0 | 0 |
| 65536 | L+50 000 | 115 536 | `StoreLimitException` | null | 0 | 0 |
| 65536 | update L−1 → 115 536 | 115 536 | — | **115 536** | 50 001 | 0 |
| 262144 | S0 | 42 | — | 42 | 121 | +1 |
| 262144 | L−1 | 262 143 | — | 262 143 | 262 222 | +1 |
| 262144 | L | 262 144 | — | 262 144 | 262 223 | +1 |
| 262144 | L+1 | 262 145 | `StoreLimitException` | null | 0 | 0 |
| 262144 | L+50 000 | 312 144 | `StoreLimitException` | null | 0 | 0 |
| 262144 | cross (65536's L+50 000) | 115 536 | — | 115 536 | 115 615 | +1 |
| 262144 | update L−1 → 312 144 | 312 144 | — | **312 144** | 50 001 | 0 |
| 1048576 | S0 | 42 | — | 42 | 121 | +1 |
| 1048576 | L−16 384 | 1 032 192 | — | 1 032 192 | 1 032 271 | +1 |
| 1048576 | L+1 | 1 048 577 | `StoreLimitException` | null | 0 | 0 |
| 1048576 | L−1 (side row) | 1 048 575 | `KeeperException$ConnectionLossException` after 6.0 s | null | 0 | 0 |

The default L−1 arm logged 4 `Len error … advertised length of 1048898 … greater than jute.maxbuffer=1048575` lines (the request
packet is S + 323 B). Control `testZKNodeLimit`: 1 test, 0 failures.

**Cluster tier** — ZooKeeper `-Xmx512m -XX:+UseSerialGC` up in 1 s; every RM start logged a new `Transitioned to active state`, one
RUNNING node, and `/conf` serving the arm's L (`cluster-run.log`). Values from `run1/cluster/arms.csv`, `readings.csv`,
`*.txn-app.csv` (the app znode's transactions), `txn-sizes.csv` (whole log), `*.status.txt`, `client-excerpts.txt`,
`rm-limit-lines.txt`. Writes = data lengths of the create / launch-time `setData` / final `setData` on the app znode (transaction log);
Δ = R1 − R0 around the arm (`readings.csv`).

| Arm | L | P (PAD bytes) | Outcome | S (create) | launch write | final S_f | ΔapproxDataSize | Δznodes | Δlog (B) | Δ`[B` (B) |
|---|---|---|---|---|---|---|---|---|---|---|
| K1 | 131072 | 0 | SUCCEEDED | 1 777 | 2 001 | 231 | 931 | 2 | 7 168 | −202 192 |
| K2 | 131072 | 64 000 | SUCCEEDED | 65 793 | 66 017 | 231 | 931 | 2 | 134 128 | 404 776 |
| K3 | 131072 | 256 000 | **FAILED** (key's message) | 257 835 (DEBUG) | — | — | 0 | 0 | 0 | 288 |
| K4 | 131072 | 127 217 (64 000 + 63 217) | SUCCEEDED | 129 024 | 129 248 | 231 | 931 | 2 | 262 144 | 784 264 |
| K5 | 131072 | 129 265 (64 000 + 65 265) | SUCCEEDED | **131 072 = L** | **131 296 > L** | 231 | 931 | 2 | 263 168 | 796 448 |
| K6 | 131072 | 129 266 (64 000 + 65 266) | **FAILED** (key's message) | **131 073 = L + 1** (DEBUG) | — | — | 0 | 0 | 0 | 312 |
| K7 | 524288 | 0 | SUCCEEDED | 1 777 | 2 001 | 231 | 941 | 2 | 7 168 | 11 992 |
| K8 | 524288 | 256 000 | SUCCEEDED | 257 835 | 258 059 | 231 | 941 | 2 | 517 120 | 1 557 096 |
| K9 | 524288 | 448 000 | SUCCEEDED | 449 877 | 450 101 | 231 | 941 | 2 | 902 144 | 2 709 344 |
| K10 | 524288 | 768 000 | **FAILED** (key's message) | 769 949 (DEBUG) | — | — | 0 | 0 | 0 | 288 |
| K11 | 1048576 | 768 000 | SUCCEEDED | 769 949 | 770 173 | 231 | 941 | 2 | 1 541 120 | 4 629 888 |

Refused arms: client `Failed to submit application_… to YARN : Application application_… exceeds the maximum allowed size for application
data. See yarn.resourcemanager.zk-max-znode-size.bytes.`, State FAILED with the same Diagnostics, no transaction on the app path, no
znode at either stat; RM: 3 `Error storing app` lines, all `StoreLimitException`, with the DEBUG sizes 257 835 / 131 073 / 769 949. No
ZooKeeper `Len error`; the RM's 4 `Transitioned to standby` lines are each followed by `SHUTDOWN_MSG` (the scripted stops). Workload
check (reported only): S − S0 − P = 16 / 58 / 58 / 100 / 172 for K2 / K3 / K8 / K9 / K10, inside [0, 32k + 64]. Every accepted app's
launch-time write is S + 224 B, 0.26–1.76 s after the create; the final write is 231 B (the pruned state). Δlog − (create + launch +
final) = 3 159 / 2 087 / 3 641 / 569 / 3 159 / 995 / 1 935 / 767 B (K1, K2, K4, K5, K7, K8, K9, K11: the attempt znode and the stat
sessions). Δ`[B` / S = 6.15 / 6.08 / 6.08 / 6.04 / 6.02 / 6.01 for K2 / K4 / K5 / K8 / K9 / K11. K12: after a final RM restart the RM
lists the 8 accepted apps (FINISHED, SUCCEEDED) and none of the 3 refused ones (`K12-apps-after-restart.txt`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Three JVMs with the argLine applied (2 GB, 4lw whitelist), `mntr` working; every target S hit to the byte; S0 stored at every L; control passed [observed: `run1/unit/*.txt`, `znl-lines.txt`].
2. **Readings** — nothing unusual.
3. **Matched row** — **U3**: at L = 65536 and 262144, S = L−1 and S = L stored with dataLength = S and ΔapproxDataSize = S + 79; S = L+1 and L+50 000 threw `StoreLimitException` with no znode and ΔapproxDataSize = Δznodes = 0; S = 115 536 refused at 65536 and stored at 262144; at the default L+1 refused and L−16 384 stored; the update arm wrote 115 536 > 65 536 and 312 144 > 262 144 with no exception [observed: `znl-lines.txt`, `run1/unit-eval.txt`].
4. **Excluded rows** — U0: valid as above. **U1 (Refuted)**: no S > L stored, no S ≤ L threw `StoreLimitException`. U2: every refused arm left ZooKeeper's data size and znode count unchanged; every stored create moved it by exactly S + 79. U4: the update arm stored more than L.
5. **Observed vs. inferred** — all observed: S, the exception, the znode's dataLength and ZooKeeper's own data-size accounting. Not observed: ZooKeeper heap (in-JVM; named gap).
6. **Deviations and gaps** — none.
7. **Core question** — the check caps the bytes the RM puts into ZooKeeper at an app's first write exactly at L (L stored, L + 1 refused, nothing written on refusal), and the boundary follows L. The update path writes past L with no check. At the default L the key is not the binding limit: S = L − 1 = 1 048 575 passes the key and is refused by ZooKeeper (`Len error`, connection loss).

**Conclusion (unit):** U3 — **Confirmed — caps only on some paths (bypass)**.

**Cluster tier**

1. **Validity** — valid (after A9). Daemons up, RM `/conf` = L in each phase, K1/K7 SUCCEEDED, every accepted arm's create transaction found, every refused arm's DEBUG size present, every reading present [observed: `cluster-run.log`, `arms.csv`, `readings.csv`].
2. **Readings** — two departures from the frozen source count: the final update writes 231 B (the pruned state), not S_f ≥ S; and an unchecked launch-time rewrite of S + 224 B follows every create. K1's Δ`[B` (−202 KB) is the first window of a fresh ZooKeeper JVM (the same arm at K7: +12 KB).
3. **Matched row** — **C4 — Not confirmed.** Outcomes and sizes meet the boundary rows exactly (K5 S = L stored, K6 S = L + 1 refused; K3 and K8, same S = 257 835, refused at 131072 and stored at 524288), and every refused arm left ZooKeeper untouched (ΔapproxDataSize 0, Δznodes 0, Δlog 0, Δ`[B` ≤ 312 B). But accepted arms miss A7 bands that C4 names: Δlog exceeds S + S_f + 65 536 in K2, K4, K5, K8, K9, K11 (by one launch-time write each), and K1's Δ`[B` is below 0.9 × S_f; and A7's `S_f ≥ S` fails in all 8 accepted arms (S_f = 231) [observed: `run1/cluster-eval.txt`, `*.txn-app.csv`, `readings.csv`].
4. **Excluded rows** — C0: valid as above. **C1 (Refuted)**: no S > L stored, no S ≤ L refused. C2: every refusal carries the key's message; no store failure other than `StoreLimitException`; no ZooKeeper `Len error`; the standby lines are the scripted RM stops. C3: K5/K6 at exactly L / L + 1; the same P (S) refused at 131072 and stored at 524288. C5/C6: need every A7 band.
5. **Observed vs. inferred** — all observed: the sizes of every write (ZooKeeper's transaction log), the RM's DEBUG size for refused apps, ZooKeeper's data size, log bytes and live heap. Inferred: that the ≈ 6 × S of ZooKeeper heap per accepted app are the create and launch-time proposals held in ZooKeeper's committed-proposal log (about three copies each); the ratio is observed, the attribution is from `ZKDatabase.addCommittedProposal`, not traced object by object.
6. **Deviations and gaps** — A9 restart (§3). A6's first `stat` was kept and is informational (it read dataVersion 0 in K1, K7, K11 only).
7. **Core question** — the check caps the first write at L at a real RM (S = 131 072 stored, 131 073 refused with the key's message, nothing written to ZooKeeper's memory or disk on refusal; same S refused or stored by L alone). It does not bound what ZooKeeper holds for an app: the RM rewrites the full state at AM launch without the check (131 296 B > L for K5), and ZooKeeper's heap grows by about 6 × S per accepted app while those proposals stay in its last-500 log.

**Conclusion (cluster):** C4 — **Not confirmed** (the check's outcome holds exactly; the frozen disk/heap bands did not, because they counted two writes per app where the source makes three, and the first heap window was noisy).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the three surefire summaries and both `ZNL-JVM` lines (2,024,275,968 B, `4lw=*`); cluster: the three `RM /conf zk-max-znode-size.bytes =` lines (131072, 524288, 1048576 ×2) and `jps-start.txt` (ZooKeeperServerMain, NameNode, DataNode, ResourceManager, NodeManager). |
| 2. Readings | yes | Re-read `znl-lines.txt` line by line against the §4.1 unit table; `K5.txn-app.csv` (create 131072 at 0x48, `setData` 131296 at 0x4a, 231 at 0x4e), `K11.txn-app.csv` (769949 / 770173 / 231), `K10.txn-app.csv` (empty), `K6.status.txt` and `K10.status.txt` (FAILED, Diagnostics with the key), `rm-limit-lines.txt` (3 DEBUG sizes), `K1.R0/R1.histo-top.txt` (`[B` 751,440 → 549,248). As in §4.1. |
| 3. Matched row | yes | Unit U3 re-applied by `eval.py` and by hand. Cluster: C0–C3 checked one by one (§4.2 item 4); the first row that applies is C4 (Δlog band missed in 6 arms, Δ`[B` lower bound in K1). |
| 4. Excluded rows | yes | The refuting rows need a znode for S > L or a refusal for S ≤ L; none occurs at either tier. |
| 5. Observed vs. inferred | yes | The verdict rests on observed quantities; the only inferred statement (the ≈ 6 copies in ZooKeeper heap) is not used by any row. |
| 6. Deviations and gaps | yes | A9 changed the instrument only, before the restart; the B3f–B3h hash is unchanged; the first attempt's readings are not used. |
| 7. Core question | yes | Both tiers: first write capped exactly at L, refusal leaves no bytes in ZooKeeper; the update path writes past L. The cluster's Not confirmed is a band failure, not a contrary reading of the check. |

### 5.2 Run 2?

**No** (2026-12-06). The check's outcome matched to the byte at both tiers, the cluster tier's departures are from source facts that a
second run would reproduce (the same writes, sizes and order), and the result neither refutes the case nor confirms a bypass the case
did not predict (the update-path bypass is B1's side claim; only its trigger differs). The open question is a ruling on the frozen
bands (§8), which a run 2 cannot settle.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** — unit effect `caps only on some paths (bypass)` (counted as
`caps`) against the estimate `positive`; the cluster tier is Not confirmed (frozen bands), so the class is taken from the unit tier
alone (rule of 2026-10-29). The cluster tier does not contradict the unit effect.

**Claim tested (B1):** with `yarn.resourcemanager.zk-max-znode-size.bytes = L`, an application whose serialized `ApplicationStateData`
has size S is written to ZooKeeper as a znode of exactly S bytes when S ≤ L, and is rejected (app FAILED, no znode, ZooKeeper data size
unchanged) when S > L; the boundary moves with L. Side claim: the update path may write more than L. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U3) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-06 |
| Cluster | **Not confirmed** (C4) | undetermined | run 1 (after A9 restart) + self-check | 2026-12-06 |

**Outcome-class reason:** estimate `positive`; the unit tier caps the first write exactly at L at three L values with the update-path
bypass shown; the cluster tier shows the same boundary to the byte but misses its frozen disk/heap bands → weak true positive.

**Owner call (Jingsong):** the cluster tier's misses all come from things A7's source count left out, not from the check:
(1) the RM rewrites the full state when the AM launches (`RMAppImpl.java:1055-1068`, `updateApplicationState` → `updateApplicationStateInternal`
with no size check), S + 224 B 0.26–1.76 s after the create; (2) the final update is pruned to 231 B (`RMStateStore.java:281-282,
304-335`), so `S_f ≥ S` cannot hold; (3) K1's heap reading is the first window of a fresh ZooKeeper JVM. Counted with three writes,
Δlog = create + launch + final + 0.6–3.6 KB in every accepted arm, and K5's launch-time write of 131 296 B > L = 131 072 shows the
update-path bypass at a real RM. If that reading is accepted, the cluster tier is **C5 — Confirmed — caps only on some paths
(bypass)** and the class **true positive**. These source facts are independent of the readings, but they were found through the K1/K2
readings, so the frozen bands were not changed (README: predictions are not tuned to data).

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- **The default cannot do its job:** at the default 1 048 576 an app with S in roughly (1 048 250, 1 048 576] passes the key's check but its
  create request (S + 323 B here) exceeds ZooKeeper's default `jute.maxbuffer` (1 048 575); ZooKeeper closes the connection and the store
  sees a connection loss instead of `StoreLimitException` (unit: `Len error … 1048898`). That takes the generic store-failure path
  (`RMStateStore.java:253`), which is what the key was added to avoid (YARN-5006). The `yarn-default.xml` text ("same or less than
  jute.maxbuffer") is contradicted by its own default; a safe default needs headroom for the request overhead.
- **Unchecked full-size rewrite at AM launch:** every app is written twice at full size (create, then the launch-time update with
  S + 224 B, `RMAppImpl.java:1055-1068`), and the second write has no size check. An app stored within 224 B of L is rewritten above L;
  with L near `jute.maxbuffer` that rewrite can be refused by ZooKeeper after the app was accepted.
- **ZooKeeper heap per app:** a standalone ZooKeeper held about 6 × S of extra live `byte[]` per accepted app (4.6 MB for a 770 KB state)
  while the app's znode ended at 231 B, because the committed-proposal log keeps the last 500 transactions with their request data
  (inferred attribution, §4.2). The key bounds a single znode, not what ZooKeeper retains.
- The final state stored for a finished app is pruned to 231 B (submission context reduced), so completed apps cost little in the data
  tree; B1's expectation that the final update grows the znode does not hold in 3.4.2.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-06)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 22:49:29 MST, released 23:18:14 MST. Both driver PIDs (3153023, 3169747) had exited;
`/mydata/s4/DRIVER-jingsong-h65.pid` removed. Daemons and ZooKeeper stopped by `cluster-run.sh` in both attempts (`leftover-after-stop.txt`
empty; the NodeManager needed the daemon script's `kill -9` after 5 s). Checked afterwards: no Java/Hadoop/ZooKeeper/driver process of
`jason92` and no Java process of any user on `pc82`; none of ports 2181/9000/9870/9864/9866/9867/9868/8030–8033/8088/8040/8042/13562
listening; no surefire JVM. Deleted on the node: distribution copy, source copy, ZooKeeper/NameNode/DataNode data, NM local and log dirs,
tmp, PIDs, pad files, compiled classes (kept: `logs/` gzipped incl. `cluster-attempt1/`, `harness/`, `conf/`; 1.5 MB). The throw-away
instrument-check ZooKeeper (port 2191) was stopped and its folder deleted before run 1. Earlier run folders on `pc82` were not touched.
Nothing was started on the session machine besides `ssh`/`scp` and bounded polling loops, all finished.
