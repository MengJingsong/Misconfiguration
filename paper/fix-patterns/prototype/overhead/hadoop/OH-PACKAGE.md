# A18 Hadoop overhead and false-refusal benchmark: package for the owner (DRAFT for sign-off, 2026-12-18)

Prepared by the session. **Nothing here is frozen until the owner signs** (`OH-SIGNED`, §12). No counted benchmark run
has been made. The only runs so far are 6 OFF idle warm-ups (calibration of B, §4) and 25 uncounted smokes
(§11), all on pc82. The design is DESIGN-v3 §6 (configurations, heaps, interleaved rounds, A/A, ×5 → ×10, the Hadoop
workloads, metrics, thresholds; "the default heap is the criterion for K7"), §5.6 K7, §7 (`overhead.py`) and §8. The
build is the signed F2 build (hooks v6, `a18-ledger.jar` 0584de3a…; F2-SIGNED 2026-12-17). Where DESIGN §6 is
ambiguous or could not be done as written, the choice made here is listed in §10 with a recommendation; none is
decided silently.

## 1. What is measured, in one paragraph

Three Hadoop workloads (§3) run on one node (pc82), each in a fresh single-node cluster per run, under four arms: BASE
twice (B1, B2: the stock build; their difference is the A/A noise floor), OFF (the hooked build, ledger OFF) and ON
(the hooked build, D1 with all hooks active in the NameNode and the NodeManager). Each workload runs at two heaps for
the NN and the NM: the case heap 2 GiB and the shipped default (no `-Xmx`; 30,718 MiB on pc82, measured, §2.3). A
round runs the four arms of one workload × heap back to back in a Williams order; rounds 1..5 cover all six cells in
turn; cells whose 95 % CI half-width of a throughput difference exceeds 2.5 % get rounds 6..10 (§5). `overhead.py`
reports the paired Δ (OFF, ON vs BASE) with 95 % CIs, the A/A noise floor and the detectable effect, and checks the
DESIGN thresholds (reported, not tuned): throughput loss ≤ 5 %, p99 ≤ +10 %, 0 refusals, 0 ledger `System.gc()`.
**K7 is decided at the default heap**; the 2 GiB cells are reported.

## 2. Layout, builds, arms, heaps

### 2.1 Node and cluster layout

- **Node: pc82 only** (DESIGN §6 "Hadoop (pc82)"). 40 hardware threads (2 × Xeon E5-2660 v2), 125.8 GiB RAM
  (MemTotal 131,943,312 kB), one HDD (`sda`, 838 GB, rotational) under `/mydata`, `/dev/shm` tmpfs 63 GiB, Linux
  5.15, OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`). pc91 is not used.
- **One cluster per run**, all daemons on pc82, fresh `namenode -format` every run (oh-lib.sh, adapted from the F2
  `harness/lib.sh`): NameNode, DataNode, ResourceManager, one NodeManager. The NN and the NM run at the heap under
  test (§2.3); the DN and the RM run at 1 GiB in every arm (the lib.sh layout; P3).
- **Configuration** = the shipped 3.4.2 `etc/hadoop` (identical in both builds: `diff -r -q` empty) plus the lib.sh
  skeleton (`fs.defaultFS`, `dfs.replication 1`, name/data/local/log dirs, the `mapreduce_shuffle` aux service,
  `mapreduce.framework.name yarn`, `HADOOP_MAPRED_HOME`). Declared deviations, the same in every arm:
  - `yarn.nodemanager.resource.memory-mb = 49152`, `yarn.nodemanager.resource.cpu-vcores = 40`,
    `yarn.scheduler.maximum-allocation-mb = 49152` (shipped 8192 / 8; P5);
  - `yarn.nodemanager.vmem-check-enabled = false` (P5);
  - the CapacityScheduler `maximum-am-resource-percent` stays at the shipped 0.1 (the F2 harness's 0.5 was for the
    H-B13 victim AM; one app runs at a time here);
  - the NN name/edits dir stays on the HDD under the run directory (shipped behaviour; `NN_TMPFS=0`). The harness option `NN_TMPFS=1` (name dir on `/dev/shm`) was used only for the P4 probe (§11), not in counted runs.
- **Run data**: `/mydata/jingsong-oom/a18-proto/overhead/{warmup,smoke,counted}/<run>/`; HDFS, NM local and container
  log dirs are deleted at the end of each run (lib.sh pattern), logs and metrics kept. Nothing under
  `/mydata/jingsong-oom/a18-proto/{counted,explore,f2}` is touched; the builds are only read.
- **Instruments, identical in every arm**: GC log (`-Xloggc -XX:+PrintGCDetails -XX:+PrintGCDateStamps
  -XX:+PrintGCApplicationStoppedTime`, as lib.sh) on the NN and the NM; `jstat -gc -t <pid> 1000` on the NN and the NM;
  a 1 s sampler of `/proc/<pid>/stat` (NN, NM) and `/proc/stat`; a 1 s RSS sampler; CPU snapshots at every phase
  boundary. After the measured phases only: `/jmx` dumps and `jcmd GC.class_histogram` of the NN and the NM (this
  forces a full GC, "Heap Inspection Initiated GC", so it never runs inside a measured phase).

### 2.2 Builds and arms

| Arm | Build | Ledger options |
|---|---|---|
| **B1, B2 (BASE)** | `$A18_BASE/hadoop-stock` (unpatched copy of `/mydata/jingsong-s4/hadoop-base`; no `a18-ledger.jar`, checked per run) | none in any JVM |
| **OFF** | `$A18_BASE/hadoop-a18` (signed v6 jars) | NN and NM: `-Da18.mode=OFF -Da18.xmx=<Xmx> -Da18.families=2`; every other JVM: `a18.mode` unset = OFF |
| **ON** | `$A18_BASE/hadoop-a18` | NN and NM: `-Da18.mode=D1 -Da18.xmx=<Xmx> -Da18.families=2 -Da18.out=$R/ledger-<nn|nm> -Da18.csv.ms=500 -Da18.budget=<B of that daemon and heap, §4>`; NM also `-Da18.h13.shell=197 -Da18.h13.perchar=7.9612 -Da18.reclaim.margin=1048576` (frozen F2 values); every other JVM (DN, RM, MR AM and tasks, clients): `a18.mode` unset = OFF (P2) |

`<Xmx>` is 2,147,483,648 at 2 GiB and the measured default MaxHeapSize 32,210,157,568 at the default heap (it only
matters for BREAKER, which is not run here; B is always passed explicitly, ERRATUM-F1 E-Q6).

Jar hashes on pc82 (checked 2026-12-18; `jars.txt` in every run directory):

| Jar | hadoop-stock | hadoop-a18 |
|---|---|---|
| hadoop-common-3.4.2.jar | 9a369c7f…1b00 | **2adab197…2f69** (v6) |
| hadoop-mapreduce-client-core-3.4.2.jar | 211e4ed3…1740 | **6330a207…fedd1** (v6) |
| hadoop-yarn-common-3.4.2.jar | 65b86982…e7a6 | **9ef99212…2c5c** (v5) |
| hadoop-yarn-server-nodemanager-3.4.2.jar | 682eef4c…c0b5 | **26a6ec2f…bfd2e** (v5) |
| common/lib/a18-ledger.jar | absent | **0584de3a…1592** |
| hdfs/hadoop-hdfs-3.4.2-tests.jar (NNThroughputBenchmark) | 637d61e4…3a30 | same |
| mapreduce/hadoop-mapreduce-examples-3.4.2.jar (TeraGen, TeraSort) | d0571dc5…d576 | same |
| yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar | f2bfa82d…2951 | same |

The hooked jars equal the signed v6 set (F2-SIGNED "Node jars"). The rebuilt hooked jars differ from the stock jars in
more than the hooks (they were rebuilt from source), so **OFF − BASE** is "guards compiled in + rebuild", and
**ON − OFF** isolates the ledger; both are reported.

### 2.3 Heaps (measured on pc82, 2026-12-18)

| Heap | NN and NM `-Xmx` | MaxHeapSize (VM.flags) | GC | H = "PS Old Gen" Usage.max |
|---|---|---|---|---|
| **case heap** | `HADOOP_HEAPSIZE_MAX=2g` (NN), `YARN_NODEMANAGER_HEAPSIZE=2g` (NM) | 2,147,483,648 | Parallel | **1,431,830,528** (= F2) |
| **shipped default** | none: `hadoop-env.sh` `# export HADOOP_HEAPSIZE_MAX=` and `yarn-env.sh` `#export YARN_NODEMANAGER_HEAPSIZE=` are commented out in 3.4.2, so the scripts add no `-Xmx` and the JVM ergonomic default applies | **32,210,157,568** (30,718 MiB) for both the NN and the NM | Parallel (server-class ergonomics) | **21,473,787,904** (20,479 MiB) |

The default MaxHeapSize is the JVM's ¼ of RAM, held at 30,718 MiB; my reading is that JDK 8 ergonomics keeps the heap
under the compressed-oops limit (`java -XX:+PrintFlagsFinal`: MaxRAMFraction 4, MaxHeapSize 32,210,157,568, NewRatio 2;
MaxNewSize 10,736,369,664 = MaxHeapSize − H). It is the same for every daemon started without `-Xmx` on this node
[A15 checked].

## 3. Workloads (DESIGN §6 Hadoop row; all closed loop)

| Cell id | Workload | Exact commands (oh-run.sh) | Hooks it reaches |
|---|---|---|---|
| **nnbench** | NNThroughputBenchmark `create`, `mkdirs`, `fileStatus`, against the NN over RPC | `hadoop org.apache.hadoop.hdfs.server.namenode.NNThroughputBenchmark -fs hdfs://<host>:8020 -op create -threads 64 -files 300000 -filesPerDir 1000 -blockSize 1048576 -close`; `-op mkdirs -threads 64 -dirs 600000 -dirsPerDir 1000`; `-op fileStatus -threads 64 -files 300000 -filesPerDir 1000 -blockSize 1048576`. The client JVM runs from **hadoop-stock in every arm** (`-Xmx8g`), so only the server side differs (P6). | `Server.java` H-C1 frame charge + release on every RPC frame (NN IPC server, CONN owner per connection) |
| **terasort** | TeraGen 10 GB + TeraSort, 200 maps / 20 reducers | `yarn jar hadoop-mapreduce-examples-3.4.2.jar teragen -Dmapreduce.job.maps=200 100000000 /oh/tera-in` (200 files of 50 MB, so TeraSort gets 200 splits); `… terasort -Dmapreduce.job.reduces=20 /oh/tera-in /oh/tera-out` (4,000 shuffled map outputs through the NM ShuffleHandler) | NM `IndexCache` (H-B8 entry/spill/queue charges, JOB owners), NM IPC frames, `ProcfsBasedProcessTree` (container monitor), NN IPC frames (HDFS metadata), `ContainerLaunch` exit path for the success case |
| **cfail** | one DistributedShell app of 100 containers, 50 % exit 1, each with 100 stderr files (the H-B13 path at a legitimate size) | `yarn jar hadoop-yarn-applications-distributedshell-3.4.2.jar …Client -shell_command "bash w3-container.sh 100" -num_containers 100 -container_memory 128 -master_memory 512`; `w3-container.sh` makes 100 empty files named as the H-B13 case (`stderr.STDERR.<j>.` padded to 255 characters) in its log dir and exits 1 if its container sequence number is even (50 containers), else 0 | NM `ContainerLaunch.handleContainerExitWithFailure`: H-B13 listing (`RawLocalFileSystem.listStatus` scope), join and joincopy charges, CONTAINER owners; `ContainerImpl`; `ProcfsBasedProcessTree`; NM IPC |

**Measured windows.**
- nnbench: the tool's own measured section per op ("Starting N op(s)." to "--- op inputs ---" in the client log; for
  `fileStatus` this excludes the tool's input generation, which creates the N files first). Throughput and Average
  Time are the tool's ("Ops per sec", "Average Time"); CPU, GC and allocation are taken over the same window.
- terasort, cfail: the wall clock of the job (harness `PHASE … BEGIN/END`); cfail throughput uses the RM's
  `elapsedTime` of the app.
- Each run: cluster start, 20 s settle, the phases, post-phase histograms, stop.

**Sizes.** TeraSort and cfail are fixed by DESIGN §6. DESIGN gives no NNThroughputBenchmark sizes; the proposal
(64 threads, 300,000 files, 600,000 dirs) is P7. Smoked at these sizes on pc82 (§11, 6 runs), the measured sections
last 24–38 s (create), 20–41 s (mkdirs) and 12.0–12.5 s (fileStatus; its ~25 s input generation lies outside the
window), a run 2.3–3.0 min.

## 4. Budgets B per daemon and heap (AMENDMENT-A2 rule; `oh-budget.json`)

Rule (DESIGN §2.3, R-M6, AMENDMENT-A2; as `f2/budget.py`): **B = int(0.85 × H − C_cache − L_base)**, C_cache = 0
(Hadoop), H = "PS Old Gen" `Usage.max` (all warm-ups of a heap agree), L_base = max over the OFF idle warm-ups of
(heap used after 2 × `jcmd GC.run` − ledger charges (OFF: 0)). The warm-up procedure is `harness/f2-warmup.sh` applied
to both ledger daemons in the benchmark layout (`oh-warmup.sh`: cluster up with no workload, settle 60 s, per daemon
GC.run × 2, `GC.heap_info`, histogram, `/jmx` pools), ×3 per heap: `oh-wu-2g-1..3`, `oh-wu-default-1..3` (pc82,
2026-12-18; evidence in `warmup/`).

| Daemon @ heap | H | heap used after GC.run, 3 warm-ups | L_base (max) | **B (to freeze)** | Note |
|---|---|---|---|---|---|
| NN @ 2 GiB | 1,431,830,528 | 53,358,592 / 52,909,056 / 53,490,688 | 53,490,688 | **1,163,565,260** (1,109.7 MiB) | rule |
| NM @ 2 GiB | 1,431,830,528 | 47,955,968 / 47,861,760 / 47,857,664 | 47,955,968 | **1,178,556,620** (1,124.0 MiB) | **the frozen F2 B** (F2-SIGNED; F2 L_base 38,499,328 with a held job / victim AM). The rule on these idle warm-ups gives 1,169,099,980 (−0.8 %), reported only (P13) |
| NN @ default | 21,473,787,904 | 504,731,648 / 501,436,416 / 505,037,824 | 505,037,824 | **17,747,681,894** (16,925.5 MiB) | rule. The NN's idle heap grows with Xmx (its block and inode maps are sized as a fraction of the heap; my reading) |
| NM @ default | 21,473,787,904 | 120,468,480 / 116,142,080 / 123,555,840 | 123,555,840 | **18,129,163,878** (17,289.3 MiB) | rule. About 100 MB of each value is eden refilled between `GC.run` and `GC.heap_info` (old gen after GC 20 MB; P13) |

None of these B can be reached by the legitimate workloads: the largest ledger `used` seen in the smokes is
346,418 B (§11), against B ≥ 1.16 GB. The false-refusal criterion is therefore a check that the hooks' charges
are released and nothing else is refused, not a test near the budget. That is DESIGN's intent ("0 refusals at the
default heap"); the 2 GiB cells test the same with a ~16× smaller budget.

## 5. Run order, A/A and run counts

- **Cells**: 3 workloads × 2 heaps = 6 cells, in the fixed order `nnbench:2g, nnbench:default, terasort:2g,
  terasort:default, cfail:2g, cfail:default`.
- **Round r**: for each cell in that order, its four arms in row ((r − 1) mod 4) of a 4 × 4 Williams square
  (each arm once per position and each ordered pair of arms adjacent once per 4 rounds, so first-order carry-over
  is balanced): r ≡ 1: B1 OFF B2 ON; r ≡ 2: OFF ON B1 B2; r ≡ 3: ON B2 OFF B1; r ≡ 4: B2 B1 ON OFF.
- **A/A**: B1 and B2 are both BASE runs in every round; the A/A difference B2 vs B1 sets the noise floor per metric
  (DESIGN §6 "BASE vs BASE is run to set the noise floor").
- **×5 → ×10** (DESIGN §6): rounds 1..5 for every cell. After round 5, `overhead.py report` lists the cells where the
  95 % CI half-width of any throughput difference (OFF vs BASE, ON vs BASE or A/A; every `thr.*` metric of the cell)
  is > 2.5 %; rounds 6..10 run for those cells only (P10). There is no further extension: a cell still above 2.5 %
  at 10 rounds is reported with its CI.
- **Runs**: 4 arms × 6 cells × 5 rounds = **120 runs** at ×5; at most 240 if every cell goes to ×10.
- **Validity**: a run is valid if every phase completed (nnbench: rc 0 and an "Ops per sec" line per op; terasort:
  both jobs "completed successfully"; cfail: the app FINISHED with exactly 50 EXITED_WITH_FAILURE and 50
  EXITED_WITH_SUCCESS worker containers), every daemon was alive at the stop, and (ON) both ledgers wrote output. A
  round counts only if all four of its arms are valid. An invalid ON run with ledger refusals is a result (a false
  refusal), recorded and counted in §7; any other invalid run pauses the queue (DESIGN §8: a node problem pauses the
  queue and is not fixed by hand during a run); the owner restarts it, and existing runs are skipped.
- **Queue**: `queue-oh.sh` (refuses to run without `$OH/OH-SIGNED`, if the harness differs from
  `NODE-MANIFEST.sha256`, if OH-SIGNED does not quote that manifest's sha256, if the B values differ from
  `oh-budget.json`, or if `/mydata/s4/NODE-LOCK` is held; it takes the lock itself and removes it at exit).

## 6. Metrics and how each is measured

Every metric is per run; Δ is computed per round (§7). Parsers reused from the frozen `prototype/analysis/` (imported
read-only, sha256-checked, no bytecode written there): `a18common` (run.log, ledger.csv, ledger.log, log4j times),
`held.gc_time` (GC-log date stamps), `gccost.SYSGC_RE` / `gccost.pause_s` (System.gc() records and record pauses),
`probe.pct` (nearest-rank percentile).

| Metric (overhead.py name) | Workload | How |
|---|---|---|
| **Throughput** `thr.<op>.ops_per_s` | nnbench (create, mkdirs, fileStatus) | the tool's "Ops per sec" |
| **Throughput** `thr.teragen.MBps`, `thr.terasort.MBps` | terasort | 10¹⁰ B / job wall clock |
| **Throughput** `thr.cfail.containers_per_s` | cfail | 100 / the RM `elapsedTime` of the app |
| Latency `lat.<op>.avg_ms` | nnbench | the tool's "Average Time" (integer ms; the tool gives no percentiles, P8) |
| **p50 / p99** `lat.{teragen,terasort}.map_p50_ms / _p99_ms` | terasort | successful map attempts' finish − start, from the job history file (`.jhist`, binary Avro, decoded by overhead.py), n = 200 per job |
| **p50 / p99** `lat.terasort.shuffle_p50_ms / _p99_ms` | terasort | reduce attempts' shuffleFinishTime − start, n = 20 (includes waiting for maps: slowstart 0.05; P8) |
| **p50 / p99** `lat.cfail.exit_handling_p50_ms / _p99_ms` | cfail | per failed container: NM log "Exit code from container … is : 1" → "transitioned from RUNNING to EXITED_WITH_FAILURE" (the H-B13 diagnostics path), n = 50, ms resolution (smokes: 20–130 ms) |
| p50 / p99 `lat.cfail.lifetime_p50_ms / _p99_ms` | cfail | per worker container RUNNING → EXITED_*, n = 100 |
| p99.9 | all | **not reported**: no workload gives ≥ 1,000 latency samples per run (P8) |
| **CPU** `cpu.<phase>.{nn,nm,node}_cpu_s`, `cpu.<op>.nn_cpu_ms_per_kop` | all | utime + stime of the NN and NM processes (`/proc/<pid>/stat`) and node busy time (`/proc/stat`, total − idle − iowait), over the measured window (1 s sampler for nnbench, phase snapshots otherwise); NN CPU ms per 1,000 ops for nnbench |
| **GC pause fraction** `gc.<phase>.<d>_pause_frac`, `_stopped_frac` | all (d = NN for nnbench, NM otherwise) | Σ GC record pauses (GC log) in the window / window length; and Σ "Total time for which application threads were stopped" / window (safepoints) |
| **Allocation rate** `alloc.<phase>.<d>_MBps` | all | eden allocation from `jstat -gc -t` 1 s samples: ΔEU without a collection, (EC − EU)prev + EU after k ≥ 1 collections (+ (k − 1) × EC); direct old-gen allocation not included |
| **Refusals** | all | ON: ledger.log `REFUSE` lines of the NN and NM + H-B13 `GUARD_OVERBUDGET` hook events (an immediate refusal). Ledger evictions (`EVICT`, IndexCache entries evicted because the budget is full) are counted separately (P11) |
| **Ledger System.gc()** | all | `System.gc()`-cause collections in the NN and NM GC logs over the whole run (gccost.py records, count and STW ms) + the ledger's `gc_assists` counter (ledger.csv). The harness never runs `jcmd GC.run` in a benchmark run. Counted in every arm; the criterion uses ON |
| **Ledger counters** | ON | ledger.csv (500 ms): max `used`, `refusals`, `gc_requests`, `gc_assists`, `assist_stw_ms`, `reaper_released_bytes`, max `owners`, `live_charges`, `phantom_refs`; ledger.log action counts |
| **Ledger heap footprint incl. bookkeeping** | ON (and OFF/BASE for comparison) | (a) the library's estimate `ledger_footprint_bytes` (owner registry, phantom set, live Charge objects, sites), max over the run; (b) `jcmd GC.class_histogram` after the phases: instances and bytes of every class named `a18.ledger.*` or containing `A18` (the ledger's Owner/Charge/SiteState…, `A18Hooks`, the hooked `IndexCache$A18IndexInformation` entry wrapper), plus the live heap total |

## 7. Analysis (`overhead.py`) and criteria

- Per complete round r and metric: base_r = (B1_r + B2_r)/2; ON and OFF: d_r = X_r / base_r − 1 (GC fractions:
  X_r − base_r, in points); A/A: d_r = B2_r / B1_r − 1. Δ = mean(d_r), **95 % CI** = Δ ± t(0.975, n − 1) · s/√n.
- **Noise floor** (per metric) = the largest |bound| of the A/A 95 % CI. **Detectable effect** (MDE, 80 % power,
  two-sided 5 %) = (t(0.975, n − 1) + t(0.80, n − 1)) · s/√n of the comparison. An effect is "resolved" if its CI
  excludes 0 and |Δ| exceeds the noise floor.
- **Thresholds, ON vs BASE, reported not tuned** (DESIGN §6): throughput loss −Δ ≤ 5 % for every `thr.*` metric of
  the cell; p99 Δ ≤ +10 % for every `lat.*_p99_ms` metric; 0 refusals over all ON runs of the cell; 0 ledger
  System.gc() (GC-log System.gc() collections and ledger GC assists) over all ON runs. "Met" uses the point estimate;
  the CI upper bound of the loss / increase is printed beside it (P9).
- **False-refusal criterion: 0 refusals at the default heap** (every ON run of the three default-heap cells).
- **K7 (DESIGN §5.6) = met** iff all three default-heap cells have ≥ 5 complete rounds and meet every threshold;
  **not met** if a cell with ≥ 5 complete rounds fails a threshold or any ON run has a refusal or a ledger System.gc(); otherwise
  **not determined** (a default cell missing or with < 5 complete rounds). The
  2 GiB cells are reported with the same checks and do not decide K7 ("the default heap is the criterion for K7").
- Outputs: `overhead.json`, `overhead.md` (per cell: per-metric BASE mean, OFF Δ, ON Δ, A/A, noise floor, ON MDE;
  refusals, evictions, System.gc() by arm, ledger footprint, thresholds, ×10 flag, invalid runs).
- Usage: `python3 -I overhead.py run RUN_DIR --out metrics.json`; `python3 -I overhead.py report
  counted/oh-*/metrics.json --out-json overhead.json --out-md overhead.md [--extend-list extend.txt]`;
  `python3 -I overhead.py budget warmup/oh-wu-* --f2-budget ../../hooks/hadoop/f2/budget.json --out oh-budget.json`.
- Tests: `python3 -I tests/run_tests.py` — **45 tests, all pass** (synthetic inputs, `tests/synth.py`).

## 8. Node-hours (pc82; from the smokes)

Per-run wall clock (cluster format/start, settle, phases, post-phase histograms, stop; from the smoke `run.log`s):
nnbench at the counted sizes 138–178 s (6 runs), TeraSort 10 GB ≈ 5.9 min without TeraValidate (the two 10 GB smokes
took 394 / 397 s including a 41 s TeraValidate, which counted runs do not run), cfail 120–123 s (4 runs).
`overhead.py run` and the queue's checks add a few seconds per run.

| | runs | node-hours (pc82) |
|---|---|---|
| one round (6 cells × 4 arms) | 24 | 4 × (2.7 + 5.9 + 2.0) min × 2 heaps ≈ **1.43 h** |
| rounds 1..5 (×5) | 120 | **≈ 7.2 h** |
| expected extension: both nnbench cells ×10 (P7) | +40 | +1.8 h → **≈ 9 h** |
| worst case: every cell ×10 | 240 | **≈ 14.3 h** |

The queue holds `/mydata/s4/NODE-LOCK` for the whole time (P17). DESIGN §8 budgets "about 25 h" for overhead over
three systems (P14).

## 9. What goes in the paper

- One table per heap (default first): per workload, the primary throughput (nnbench create/mkdirs/fileStatus,
  TeraSort MB/s, cfail containers/s) and p99 rows: ON Δ and OFF Δ vs BASE with 95 % CIs, the A/A noise floor and the
  MDE; the number of rounds. Refusals, ledger System.gc() and ledger GC STW per cell (expected 0). The ledger
  footprint (estimate and histogram) per daemon. CPU and GC pause fraction and allocation rate in the appendix.
- The K7 sentence: "At the shipped default heap, D1 costs ≤ X % throughput and ≤ Y % p99 with 0 false refusals and 0
  ledger-induced GCs", or the cell where it does not hold.
- Disclosures: single node; the declared configuration deviations (§2.1); D1 active in the NN and the NM only, the
  other JVMs carry the hooked jars in OFF; B per daemon and heap from idle warm-ups (§4, NM 2 GiB = F2 B); the
  nnbench client from the stock build; the NNThroughputBenchmark gives no percentiles; p99 from n = 20–200 samples is
  close to the maximum; no p99.9; OFF − BASE includes the rebuild of the hooked jars; the A/A floor.

## 10. Open points for the owner (each with a recommendation; nothing here was decided silently)

| # | Point | Why it is open | Recommendation |
|---|---|---|---|
| **P1** | **The shipped default heap** = no `-Xmx` (JVM ergonomic, 32,210,157,568 B on pc82) for the NN and the NM | DESIGN §6 says "Hadoop shipped default" [A15]. Hadoop 3.4.2 ships no heap value (both env lines commented out), so the default is the JVM's | **Accept** as measured (§2.3). H = 21,473,787,904, the same for both daemons |
| **P2** | **Which JVMs run D1 in ON** | DESIGN: "ON (D1 with all of the system's hooks active)". The hooks are in hadoop-common (every IPC server: NN, DN, RM, NM), mr-core (`IndexCache`, used in the NM), yarn-common and the NM. The counted F2 runs ledger the NM only | **D1 in the NN and the NM** (the daemons the workloads load and whose heaps are under test; every hook site is active there). DN, RM, AM/task JVMs and clients carry the hooked jars with `a18.mode` unset (= OFF). Alternative: D1 in all four daemons (needs B for the DN and RM: 6 more warm-ups; `LEDGER_DAEMONS` is a harness parameter, but `oh-lib.sh` only passes B for nn and nm today) |
| **P3** | **DN and RM heap** | DESIGN names two heaps but not which daemons change | DN and RM at **1 GiB in every arm** (lib.sh layout); only the NN and NM heaps vary |
| **P4** | **NN metadata on the HDD or on tmpfs** | Every create/mkdirs is journaled to the edit log on the one rotational HDD; a tmpfs name dir could remove disk noise from the A/A floor. Probe (§11; BASE, 2 GiB, 100,000 ops, 3 HDD + 3 tmpfs runs interleaved): CV HDD create 11.2 %, mkdirs 14.3 %, fileStatus 4.3 %; tmpfs 24.3 %, 29.2 %, 3.1 %. tmpfs did not reduce the noise | **Keep the NN name dir on the HDD** (as shipped, no deviation; `NN_TMPFS=0`). `NN_TMPFS=1` stays a harness option, unused in counted runs |
| **P5** | **NM resources and vmem check** | Shipped `memory-mb 8192 / vcores 8` runs about 6 containers at a time on a 40-thread node, so TeraSort's 200 maps take ~35 waves; the vmem check (ratio 2.1) is commonly disabled for JDK 8 containers on many-core hosts | **48 GiB / 40 vcores and vmem check off** in every arm, declared. Not tested: TeraSort at the shipped 8 GiB, or with the vmem check on |
| **P6** | **nnbench client build** | The client JVM runs the IPC client, which the hooks do not change; running it from each arm's build would add client-side jar differences | **Client from hadoop-stock in every arm**, so only the NN differs |
| **P7** | **NNThroughputBenchmark sizes** (not in DESIGN) | Measured sections must be long enough for 1 s CPU samples and several GCs, but the cell repeats ≥ 20 times | **64 threads; 300,000 files (create, fileStatus), 600,000 dirs (mkdirs), 1,000 per dir**, `-blockSize 1048576` (the NN's default min block size, so no NN config change is needed for remote mode). At 100,000 ops (first smokes) the sections were 4–19 s and the A/A create spread was CV 11 % (3 BASE runs); at 300,000 / 600,000 (4 BASE runs, 2 GiB) CV create 5.7 %, mkdirs 16.9 %, fileStatus 1.9 %. Expected 95 % CI half-width of the A/A delta at 10 rounds ≈ the CV: ~6 % create, ~17 % mkdirs, ~2 % fileStatus, so **both nnbench cells will go to ×10 and mkdirs will not resolve a 5 % effect** (reported with its CI). Larger sizes were not tried (each +1 min per run × up to 80 nnbench runs). Alternative: 500,000 / 1,000,000 |
| **P8** | **Latency percentiles** | NNThroughputBenchmark reports only an integer-ms average; TeraSort and cfail give n = 200 / 20 / 50 / 100 samples per run, so p99 is close to the maximum and p99.9 does not exist; the reducer "shuffle" phase includes waiting for maps | Report nnbench `Average Time` (no p99 check for nnbench); p50/p99 for TeraSort map attempts and reduce shuffle phases and for cfail exit handling and container lifetime, with the p99 threshold applied to each; **no p99.9**. Alternative for nnbench: NN RPC quantile metrics (`rpc.metrics.quantile.enable`, microsecond unit) in every arm — a config change and server-side only; not recommended |
| **P9** | **How a threshold is "met"** | DESIGN gives the limits, not whether the point estimate or the CI decides | **Point estimate decides, CI bound printed beside it**; K7 needs ≥ 5 complete rounds in each default-heap cell, else "not determined" (unless a refusal or ledger System.gc() already fails it) |
| **P10** | **Reading of the ×10 rule** | "the 95 % CI half-width of the throughput difference": which difference, which metric. With the A/A included, the nnbench cells extend on the A/A noise alone (P7) | **Any `thr.*` metric of the cell, for OFF, ON or A/A**; rounds 6..10 for those cells only; no further extension. Narrower alternative: ON vs BASE only |
| **P11** | **What counts as a refusal** | The ledger can also evict IndexCache entries when the budget is full (EVICT, review M2); the H-B13 guard refuses without a REFUSE line | **Refusals = REFUSE lines + GUARD_OVERBUDGET events** (NN + NM); **evictions reported separately**, expected 0 at both heaps (B ≫ the cache's own 10 MB cap); if any occurs, the owner rules before it is reported |
| **P12** | **BASE reference** | DESIGN does not say how BASE enters Δ | **Paired per round; BASE = mean of B1 and B2** for OFF and ON; A/A = B2 vs B1 (its variance is larger than that of ON vs the mean of two BASE runs, so the floor is conservative). Alternative: compare everything against B1 only |
| **P13** | **L_base measurement details** | (a) NM at 2 GiB: the owner set the frozen F2 B, while the rule on these idle warm-ups gives 1,169,099,980 (−0.8 %); (b) at the default heap, "heap used after GC.run" includes eden refilled within ~1 s (NM: ~100 MB of 120 MB; old gen 20 MB); (c) the NN's idle heap is 505 MB at the default heap | **Keep the F2 procedure verbatim and the F2 B for the NM at 2 GiB** (as instructed). The differences are < 1 % of B and the benchmark's charges are < 0.02 % of B |
| **P14** | **Node-hours** | DESIGN §8 budgets "about 25 h" for overhead across all three systems | Estimate from the smoke run times (§8): ×5 = 120 runs ≈ 7.2 h; expected ≈ 9 h (both nnbench cells extend, P7; cfail and TeraSort are near the 2.5 % line and may extend too); worst case all six cells ×10 = 240 runs ≈ 14.3 h, on pc82 only, unattended. **Accept the DESIGN rule as written.** Alternative to stay near a third of the 25 h (~8 h): ×10 only for the three default-heap cells (the K7 cells), at most ≈ 10.7 h |
| **P15** | **TeraSort speculative execution** | The shipped `mapreduce.map.speculative=true` launched one extra map attempt in one smoke (201 launched); this adds noise | **Keep the shipped setting**; failed/killed attempts are excluded from the task percentiles |
| **P16** | **hdfs tests jar location** | DESIGN §6 says "hdfs tests jar on pc91" | Not needed: `hadoop-hdfs-3.4.2-tests.jar` is in both distributions on pc82 (same sha256); nothing was copied or downloaded |
| **P17** | **Overlap with other pc82 work** | pc82 also runs F2 counted targets (b13, ca1, llr, comp-c1, fp) | The queue takes `/mydata/s4/NODE-LOCK` itself and refuses to start if it is held; start it only when the pc82 counted targets are finished |

## 11. Smokes (uncounted, pc82, 2026-12-18; `smoke/`)

25 smoke runs and 6 warm-ups, all on pc82 with the node lock held, all **uncounted** (`SMOKE=1`; `overhead.py report` excludes them unless `--include-smoke`). Smokes ran TeraValidate after TeraSort; counted runs do not. **No threshold, size or parameter was tuned from a smoke delta**: the smoke ON−BASE differences (e.g. nnbench create +69 % at the default heap, −26 % at 2 GiB) are single unpaired runs inside the A/A spread. The smokes set only P4 (HDD), P7 (sizes) and the run times (§8). Every run: 0 refusals, 0 ledger evictions, 0 System.gc() collections and 0 GC assists in every daemon, all four daemons alive at the stop, no process left. Scripts: `smoke/scripts/chain{2,3,4}.sh` (the first six smokes were started by hand with the same `oh-run.sh` command line); per-run metrics `smoke/metrics/*.json`; `smoke/smoke-report.md` is `overhead.py report --include-smoke` over them (parses end to end; no complete round, so no Δ and K7 "not determined"). Filed copies leave out the NN, DN and RM daemon logs, `conf/` and `pids/` (on pc82 in full).

| Runs | What | Result |
|---|---|---|
| sm-cfail-2g-B1, -ON; sm-cfail-default-B1, -ON | cfail, 2g + default, BASE (B1) and ON | ran, all 4 valid (FINISHED, 50 EXITED_WITH_FAILURE + 50 EXITED_WITH_SUCCESS); app 57.9 / 58.7 / 59.3 / 59.9 s = 1.73 / 1.70 / 1.69 / 1.67 containers/s; exit handling p50 34 / 34 / 34 / 32 ms, p99 104 / 130 / 100 / 121 ms (p99 of n = 50 = the max); lifetime p99 204–235 ms; 12 metrics each. ON: NM ledger max used 342,199 / 346,418 B (H-B13 listing; 100 NM `A18 charge` log lines each), NN ledger 0 B |
| sm-nnbench-2g-B1, -ON; sm-nnbench-default-B1, -ON | nnbench at 100,000 ops (first size), BASE and ON | ran, all valid; create 9,433 / 6,954 / 5,223 / 8,822 ops/s, mkdirs 20,721 / 19,231 / 12,977 / 17,870, fileStatus 24,600 / 25,227 / 24,284 / 24,266; 27 metrics each except sm-nnbench-default-B1 (15: it ran before the 1 s CPU sampler was added, so no per-op CPU / GC / allocation windows). ON: NN ledger max used 224 B (RPC frame charges released) |
| sm-nnbench-2g-B1-full, -2g-ON-full, -default-ON-full | nnbench at the counted sizes (300,000 / 600,000) | ran, all valid; create 10,894 / 12,304 / 7,994 ops/s, mkdirs 18,850 / 29,295 / 15,146, fileStatus 24,008 / 24,038 / 24,913; NN CPU 366–472 ms per 1,000 creates; NN GC pause fraction 0–2.6 % per op window; 27 metrics each; ON: NN ledger max used 224 B |
| sm-terasort-default-B1-full, sm-terasort-default-ON-full | TeraSort 10 GB (counted size), default heap, BASE and ON | ran, both valid, TeraValidate OK; TeraGen 112 / 112 s (89.3 / 89.6 MB/s), TeraSort 175 / 178 s (57.3 / 56.3 MB/s), 201 maps launched (one speculative), 4,000 shuffled maps; map p99 23.8 / 23.5 s, shuffle p99 92.2 / 91.4 s; 22 metrics each. ON: NM ledger max used 175,680 B, 660 live charges (IndexCache entries, H-B8), 0 evictions |
| sm-terasort-2g-B1, -2g-ON, -default-ON | TeraSort at 2 GB (TS_ROWS 2·10⁷, shorter), BASE and ON | ran, all valid, TeraValidate OK; 22 metrics each; ON: NM ledger 175,680 B / 660 live charges as at 10 GB |
| sm-aa-hdd-1..3, sm-aa-tmpfs-1..3 | P4 probe: BASE nnbench 100,000 ops, NN dir on HDD vs tmpfs, 2g | ran, all valid; CV create 11.2 % vs 24.3 %, mkdirs 14.3 % vs 29.2 %, fileStatus 4.3 % vs 3.1 % → tmpfs does not help (P4) |
| sm-aa-full-2..4 (+ sm-nnbench-2g-B1-full) | A/A probe at the counted sizes: 4 BASE nnbench runs, 2g | ran, all valid; create 10,894 / 11,943 / 10,490 / 11,472 (CV 5.7 %), mkdirs 18,850 / 14,531 / 21,597 / 21,056 (CV 16.9 %), fileStatus 24,008 / 24,785 / 25,082 / 24,863 (CV 1.9 %) (P7) |

Ledger heap footprint in the ON smokes: library estimate ≤ 1,504 B (cfail), ≤ 928 B (nnbench), 43,680 B (TeraSort NM, 660 charges); histogram of `a18.ledger.*` / `*A18*` classes after the phases: NN 1,584–1,632 B, NM 1,728–1,920 B, TeraSort NM 42,496 B (`IndexCache$A18IndexInformation` wrappers included).

## 12. Files, hashes and sign-off

All in `/users/jason92/a18/prototype/overhead/hadoop/` (outside the git repository; nothing in the repository and
nothing under `prototype/analysis/` was changed).

| File | Role |
|---|---|
| `OH-PACKAGE.md` | this plan (not in the manifest; its sha256 is quoted in the sign-off) |
| `MANIFEST.sha256` | sha256 of every other file below (`sha256sum -c MANIFEST.sha256`) |
| `harness/oh-lib.sh` | shared run functions (cluster setup/start/stop, instruments, ledger and GC options), adapted from the F2 `harness/lib.sh` (copied, the frozen file untouched) |
| `harness/oh-run.sh` | one run: `RUN WL ARM HEAP [ROUND B_NN B_NM sizes]` |
| `harness/oh-warmup.sh` | one OFF idle warm-up (L_base, §4) |
| `harness/w3-container.sh` | the cfail container command |
| `harness/deploy.sh` | copies the run files to pc82 `$OH/harness/` flat and writes / checks `NODE-MANIFEST.sha256` there |
| `queue-oh.sh` | the counted queue (gated, §5) |
| `overhead.py` | analysis: `budget`, `run`, `report` (stdlib only; imports the frozen `prototype/analysis/` parsers read-only, sha256-checked) |
| `oh-budget.json` | the B values to freeze (`overhead.py budget warmup/oh-wu-*`; reproduced byte-for-byte from `warmup/`) |
| `tests/run_tests.py`, `tests/test_report.py`, `tests/test_perrun.py`, `tests/synth.py` | 45 tests on synthetic inputs |
| `warmup/oh-wu-{2g,default}-{1,2,3}/` | the six OFF idle warm-ups (evidence for §4) |
| `smoke/` | the 25 uncounted smokes (§11), `smoke/metrics/`, `smoke/scripts/`, `smoke/smoke-report.{md,json}` |

On pc82, `harness/deploy.sh` puts in `/mydata/jingsong-oom/a18-proto/overhead/harness/`: `oh-lib.sh`, `oh-run.sh`,
`oh-warmup.sh`, `w3-container.sh`, `queue-oh.sh`, `overhead.py`, `oh-budget.json`, `analysis-copy/{a18common,held,
gccost,probe}.py` (the frozen modules, same sha256 as `prototype/analysis/`) and `NODE-MANIFEST.sha256` over them.
Deployed and checked 2026-12-18 (§11 smokes ran with the same `oh-lib.sh`, `oh-run.sh`, `oh-warmup.sh`,
`w3-container.sh` bytes).

**Hashes (2026-12-18)**

- `MANIFEST.sha256`: `5eea62b9a46f5e43fc3f8ae92c1302dc7e58b8a893187d71265e4fa405667aa5`
- `NODE-MANIFEST.sha256` on pc82: `f95df8e2dbedaaad48c01c11bc7a6025a7995b071d5421eff34bd1009fc5bd95`
- `OH-PACKAGE.md`: quoted by the session in its report (a file cannot contain its own hash)

**Pre-sign fix (2026-12-18, session).** `queue-oh.sh` checked the node with `hostname -s`, which is `node1` on pc82 (CloudLab), so the counted queue would have refused to start; it now uses `hostname -f | cut -d. -f1` (as `f2/queue-counted.sh`). No other change; `MANIFEST.sha256` and `NODE-MANIFEST.sha256` above are after the fix (before: `acbe219e…`, `35442afc…`), redeployed and checked on pc82.

**Sign-off.** The owner rules on P1–P17 (§10). If every recommendation is accepted, the owner writes `OH-SIGNED` next
to this file, quoting the sha256 of `OH-PACKAGE.md`, of `MANIFEST.sha256` and of `NODE-MANIFEST.sha256`, with the date
and "P1–P17 as recommended" (or the rulings), and copies it to pc82 `/mydata/jingsong-oom/a18-proto/overhead/OH-SIGNED`.
A ruling that changes any file means a revised package with new hashes before signing. Start, once the pc82 F2
counted targets are finished and `/mydata/s4/NODE-LOCK` is free (P17):
`ssh pc82 'setsid nohup bash /mydata/jingsong-oom/a18-proto/overhead/harness/queue-oh.sh < /dev/null > /dev/null 2>&1 &'`.
Progress: `counted/queue-oh.log`; results: `counted/report-r05.md`, `counted/report-final.md`. Checked 2026-12-18
on pc82: without `OH-SIGNED` the queue prints "OH not signed … refusing to run counted rounds", exits 2 and does not
take the lock.
