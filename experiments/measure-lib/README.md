# measure-lib — shared JVM measurement helpers (stage 4 and phase 2, all systems)

Added 2026-12-08 (pipeline review 2026-12-08, item 7 / remediation 14: "shared measurement library"). One small library
for Cassandra, Hadoop and HBase instead of one per system: all three are JVMs, and what differs between them (ports, daemon
classes, readiness, where Netty's direct memory shows) is data in [`systems.json`](systems.json).

**Why.** Most stage-4 cases that ended *undetermined* or *weak* failed on an instrument, not on the system: 7 of HBase's 41
orders, and every lesson in the HBase worker prompt from order 3 to order 41 is a measurement trap (TLAB/eden in
`MemoryMXBean`, objects pending finalization, a cut histogram, stale JMX gauges, Netty memory invisible to the
BufferPool MBean, a pid file removed before the JVM exits, leftover `tail -f` processes). The library encodes those once and
is tested on known answers, so a worker writes a workload, not an instrument.

**Status:** validated on known answers with JDK 8 (pc85) and JDK 11 (pc82), 12/12 live checks and 10/10 parser checks each
(`tests/results/`), against a real Hadoop 3.4.2 NameNode on pc85 and a real HBase 2.6.7 RegionServer on pc91 (below).
**Wired into the HBase stage-4 worker prompt on 2026-12-08** (owner-approved; orders started after that use it). Not yet
run against a Cassandra daemon.

## Functions (CLI `python3 jvm.py <cmd>`; or `import jvm`)

| Function / command | What it reads | Lesson it encodes |
|---|---|---|
| `live_heap(pid, classes, top)` / `live-heap` | `jcmd GC.class_histogram` **Total** after `GC.run` + `GC.run_finalization`: live, reachable bytes after a full GC; optional per-class instance counts | TLAB/eden in `MemoryMXBean` after `System.gc()` (HBase o16, o26: +13 MiB); finalization backlog (o3: +7.2 MB); never cut a histogram (o5: refuses one without its `Total` line); class counts make sharper bands than bytes (o37) |
| `direct(pid)` / `direct` | BufferPool `direct`/`mapped` MBeans (exact for `ByteBuffer.allocateDirect`) **and** NMT `Internal` (JDK 8) / `Other` (JDK 11) | shaded Netty no-cleaner buffers use `Unsafe` and are invisible to the BufferPool MBean (o2, o41); VmRSS is not a direct-memory reading (o35) |
| `nmt(pid)` | NMT summary by category | `None` if the JVM runs without `-XX:NativeMemoryTracking=summary` (say so in the design) |
| `proc(pid)` | `/proc/<pid>/status` RssAnon, VmRSS, VmHWM, VmSwap; cgroup v2 `memory.current/peak/max/events` | read RssAnon, not VmRSS (Cassandra lessons); cgroup includes `file_mapped` (R10) |
| `snapshot(pid)` | heap + direct + proc in one timestamped object | one call per reading point |
| `jmx(pid, obj, attrs)` / `poll(pid, ms, s, specs)` | MBeans by **attach** (no JMX port; runs the helper with the target's own JDK, as the JVM's owner) | metrics2 gauges cached ~10 s and histograms reset per snapshot: poll at 1 s and take the max (o10–o12, o40, o41) |
| `http_jmx(url, qry)` | Hadoop/HBase `/jmx` servlet | same 10 s caveat |
| `wait_port`, `wait_http`, `wait_log`, `ready(system, role)` | readiness | `ready` uses `systems.json` (shipped default ports) |
| `wait_exit(pid)` | waits for the JVM process itself (a zombie counts as gone) | `stop-hbase.sh` removes the pid file before the JVM exits (o5/o6) |
| `pids(regex, cwd)` | java pids by command line | never `pgrep -f` inside `ssh '...'` (matches its own shell) |
| `leftovers(ports)` / `leftovers` | this user's processes (java, shells, `tail -f`, loops) and listening ports; exit 1 if any. **Do not pipe it** (`… leftovers \| tr`): pipeline siblings are reported too; redirect to a file | detached drivers and monitors outlive a stopped agent (2026-11-24; o34) |
| `version()` / `version` | sha256 of `jvm.py`, `JmxAttach.java`, `systems.json` | record it in the results file with the frozen design (analysis-script freeze, review item 3) |

`jcmd` and the attach helper are always taken from the **target JVM's own JDK** (the `jcmd` on PATH is JDK 11 and cannot
attach to a JDK 8 JVM; HBase o1). A JRE without `jcmd` (pc85, pc89's JDK 11) gets a clear error; on a JRE the attach helper is
compiled with JDK 8 (`JmxAttach.class` is cached per JDK under `~/.cache/measure-lib/`).

## Perturbation (put it in the design)

- `live_heap` forces up to three full GCs (≈ 0.5–0.9 s each at 100 MB live in the tests; longer on a large heap). Do
  not call it inside a timing window.
- The first `jmx`/`poll`/`direct` call starts the target's **local management agent** (a few threads, ~1–2 MB). Make that
  first call during warm-up, before any baseline (the known-answer test does this).
- `nmt` needs `-XX:NativeMemoryTracking=summary` at JVM start (≈ 5–10 % native overhead).

## Validation (known answers)

`tests/test_parsers.py` (offline, 10 checks: JDK 8 and 11 histogram and NMT formats, a cut histogram refused, NMT off).
`tests/known_answer.sh NODE [JAVA_HOME…]` (under the node lock; leaves nothing) runs `KnownAnswer.java`, which holds exactly
K = 1,000 × `byte[100,000]`, D = 64 MiB direct `ByteBuffer`, U = 96 MiB `Unsafe` memory, with a garbage-churn thread:

| Check | JDK 8 (pc85) | JDK 11 (pc82) |
|---|---|---|
| live heap delta vs. 100,036,040 B expected (±512 KiB) | 100,110,256 ✓ | 100,101,320 ✓ |
| marker instances exactly 1,000 | ✓ | ✓ |
| BufferPool direct delta exactly 67,108,864 B, count +1 | ✓ | ✓ |
| NMT native delta vs. D + U = 167,772,160 B | Internal 167,788,544 ✓ | Other 167,772,160 ✓ |
| RssAnon delta ≥ D + U | ✓ | ✓ |
| `wait_port` waits out a 2 s listen delay | 2.51 s ✓ | 2.51 s ✓ |
| `poll` 500 ms × 3 s ≥ 5 samples; `leftovers` sees JVM + port, then clean; `wait_exit` | ✓ | ✓ |
| *TLAB demo (not a check):* `MemoryMXBean` used right after `System.gc()` minus histogram | **+5.3 MB** | **+8.3 MB** |

The last row is the instrument error that broke frozen bands in HBase orders 16 and 26: it is the reason `live_heap` reads
the histogram.

**Real daemon, Hadoop 3.4.2 NameNode** (`tests/daemon_check_hadoop.sh pc85`, 2026-12-08; JDK 8, 1 GiB heap, NMT on):
`ready hadoop namenode` passed; `pids` matched the pid file; after `mkdir /t` + 100 empty files the known answer held —
`INodeFile` live instances **100**, `FilesTotal` **102** by `jmx` (attach) and by `http-jmx`. The 1 s `poll` showed the
metrics2 cache: `FilesTotal` still read **1 for ≈ 4 s** after the client had finished, then 102 — the stale-gauge trap of
HBase orders 10–12, reproduced. `wait-exit` and `leftovers` (ports 8020, 9870) clean after `--daemon stop`. Output:
`tests/results/pc85-2026-12-08/daemon-hadoop-namenode.txt`.

**Real daemon, HBase 2.6.7 RegionServer** (`tests/daemon_check_hbase.sh`, pseudo-distributed, JDK 8, 2 GiB RS heap, NMT
on). First run on pc89 (2026-12-08) failed three ways, all fixed: `ready` waited on `localhost`, but HBase binds its RPC
ports to the host address (now tries the FQDN and localhost, and reports which answered); `jmx get` raised
`InstanceNotFoundException` because metrics2 unregisters and re-registers the `sub=Server` bean when a new table's region
metrics appear (now retries up to 30 s); `poll` died on the same exception (now writes `NA` for that sample, never the
previous value). Re-run on pc91 (2026-12-08): `ready` passed via `pc91.cloudlab.umass.edu`; after `create 't'` the known
answer held — live `HRegion` **3** (meta, namespace, t), `regionCount` **3** by `jmx` and by `http-jmx`. The 1 s `poll`
read 1 → 2 → 3 with ≈ 10 s steps (metrics2 cache) and one `NA` at the re-registration, then 3 for the remaining 43 s.
`wait-exit` and `leftovers` clean. Output: `tests/results/pc91-2026-12-08/daemon-hbase-regionserver.txt` (pc89's failing
run kept beside it).

## Using it in a harness

```bash
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
python3 $LIB/jvm.py version > harness/measure-lib.version          # before the freeze
RS=$(python3 -c "import sys;sys.path.insert(0,'$LIB');import jvm;print(jvm.pids('HRegionServer', cwd='$RUN')[0])")
python3 $LIB/jvm.py direct $RS > /dev/null                         # warm-up: starts the local JMX agent
python3 $LIB/jvm.py snapshot $RS --classes 'org.apache.hadoop.hbase.io.hfile.ExclusiveMemHFileBlock' > base.json
# ... workload ...
python3 $LIB/jvm.py snapshot $RS --classes 'org.apache.hadoop.hbase.io.hfile.ExclusiveMemHFileBlock' > held.json
python3 $LIB/jvm.py leftovers --ports 16000,16010,16020,16030,2181 || echo "NOT CLEAN"
```

## Next steps

1. Run once against a Cassandra node (pc82); the Hadoop NameNode and HBase RegionServer checks are done.
2. Add the same paragraph to the phase-2 stage-2 prompt and the Hadoop stage-4 prompt when those run again (the HBase
   stage-4 worker prompt has it since 2026-12-08).
