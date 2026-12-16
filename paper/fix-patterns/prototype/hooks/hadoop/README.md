# A18 Hadoop NodeManager hooks: exact commands

Step 1 of the Hadoop schedule (DESIGN.md §4.1). **v2 (2026-12-16, after the owner rulings; IMPL-NOTES §8).** Everything here lives outside the repository. Details,
row-to-code mapping, doubts and hashes are in [IMPL-NOTES.md](IMPL-NOTES.md).

```
~/a18/prototype/hooks/hadoop/
  *.diff                 one diff per file (2 new classes, 5 hooked sources, 4 poms), paths in build/files.txt
  build/build-a18.sh     build (source copy + git apply + offline 4-module Maven build + assemble) / assemble
  build/files.txt        diff -> source path
  harness/               lib.sh, run-b8.sh, run-b13.sh, run-combined.sh, smoke.sh, IxFloodOL.java (open-loop
                         H-B8 attacker), b13-container.sh + mkfiles.py (H-B13 attacker container),
                         b13-victim.sh + victim-monitor.sh (H-B13 victim probe), probe-nm.sh,
                         h13-measure.sh + h13-fit.py (F2: H-B13 shell / per-char from a STOCK heap dump)
  v1-diffs/              the first version's diffs (superseded)
  test/                  H13Probe.java + its h13-fit output (script check only)
  smoke/                 run.log / endpoint.txt (+ ledger.log for v2) per smoke run, node manifests
```

Node layout (pc91 built, pc82 assembled from the same jars): `/mydata/jingsong-oom/a18-proto/`
= `hooks/` (diffs, files.txt, build-a18.sh), `a18-ledger.jar`, `harness/`, `hadoop-a18/` (the distribution),
`jars/` (the 4 patched jars), `build-manifest.txt`, `runs/<RUN>/`.

## 0. Lock the node (each time)

```
ssh pc91 'test -e /mydata/s4/NODE-LOCK && cat /mydata/s4/NODE-LOCK || echo "jingsong A18 hadoop hooks $(date +%F)" > /mydata/s4/NODE-LOCK'
```
Do not use the node if a lock by someone else is printed. Remove the lock (`rm /mydata/s4/NODE-LOCK`) when done.

## 1. Build (pc91, ~1 min after the source copy)

```
P=/mydata/jingsong-oom/a18-proto; H=~/a18/prototype/hooks/hadoop
ssh pc91 "mkdir -p $P/hooks $P/harness $P/jars"
scp $H/*.diff $H/build/files.txt $H/build/build-a18.sh pc91:$P/hooks/
scp $H/harness/* pc91:$P/harness/
scp /proj/misconfiguration-PG0/git-repos/Misconfiguration/paper/fix-patterns/prototype/ledger/a18-ledger.jar pc91:$P/
ssh pc91 "cd $P && bash hooks/build-a18.sh build > build.out 2>&1; tail -40 build.out"
```
`build` = `copy-source.sh` into `$P/src-build`, `git apply` of every diff, then
`mvn -o -B -pl <hadoop-common,hadoop-yarn-common,hadoop-mapreduce-client-core,hadoop-yarn-server-nodemanager> package -DskipTests -Dmaven.javadoc.skip=true -Drat.skip=true -Da18.ledger.jar=$P/a18-ledger.jar`
(no `-rf`, no `install`), then copies `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` to
`$P/hadoop-a18`, replaces the 4 jars, adds `a18-ledger.jar` to `share/hadoop/common/lib`, compiles
`harness/ixflood-ol.jar`, and writes `$P/build-manifest.txt`. The base distribution is only read.

## 2. Second node (identical jars)

```
ssh pc91 "cd $P && tar cf - jars" | ssh pc82 "mkdir -p $P && cd $P && tar xf -"
scp $H/*.diff $H/build/files.txt $H/build/build-a18.sh pc82:$P/hooks/; scp $H/harness/* pc82:$P/harness/
scp .../a18-ledger.jar pc82:$P/
ssh pc82 "cd $P && bash hooks/build-a18.sh assemble $P/jars > assemble.out 2>&1; tail -25 assemble.out"
```

## 3. Runs (one NodeManager, 2 GiB heap; on the node, as the run user)

Common env: `RUN` (run directory name under `runs/`), `MODE` (one of STOCK, OFF, BREAKER, SIMPLE, SIMPLE_PLUS,
THROWER, PERSITE, PARTITION, D1, D1_NOGC, D14; passed as `-Da18.mode`; STOCK runs `$A18_BASE/hadoop-stock`, the
unpatched base distribution copy, with no a18 options), `BUDGET` (`-Da18.budget`, e.g. `1546m`; **required** for every charging
mode except BREAKER; still a placeholder until F2/P_ref), `HEAP=2g`, `FAMILIES=2`, `DUMP=1` (heap dump on OOM).
NM options added by lib.sh: `-Da18.mode=$MODE -Da18.xmx=<HEAP bytes> -Da18.families=2 -Da18.out=$R/ledger
-Da18.csv.ms=${A18_CSV_MS:-500} [-Da18.budget=$BUDGET] [-Da18.diag.hprof=... if DIAG_HPROF=1]`, plus
`-Da18.h13.shell=$H13_SHELL -Da18.h13.perchar=$H13_PERCHAR` (D1 listing size per entry; unset = 2,094 / 0, the
values to freeze come from F2's `h13.json`) and `-Da18.reclaim.margin=$RECLAIM_MARGIN` (unset = 1 MiB) when set;
`A18_XMX` overrides `-Da18.xmx` (BREAKER trip test only).

**Declared environment deviation:** `yarn.scheduler.capacity.maximum-am-resource-percent = 0.5` in every mode,
STOCK and OFF included (`AMPCT`, default 0.5; the case ships 0.1), so the H-B13 victim AM runs next to the
attacker's AM.

```
cd /mydata/jingsong-oom/a18-proto
RUN=b8-d1-1   MODE=D1 BUDGET=1546m bash harness/run-b8.sh        # KEYS=400000 RATE=8000 HOLD=600 POSTHOLD=300
RUN=b13-d1-1  MODE=D1 BUDGET=1546m bash harness/run-b13.sh       # N=800000 VICTIM=1 (AMPCT=0.5)
RUN=comb-d1-1 MODE=D1 BUDGET=1546m S_BYTES=<s from F2> bash harness/run-combined.sh   # K8=s/8289 N13=s/2100
RUN=smoke-d1-1 MODE=D1 BUDGET=128m bash harness/smoke.sh         # smoke only (N1=20000 N2=80000 K8=30000 RATE=2000)
```
Run these with `nohup ... < /dev/null &`; each script stops every process it started (`cluster_stop`) and writes
`runs/$RUN/endpoint.txt` (ledger START, actions, refusals by site/owner, last ledger.csv row, first OOM,
markers) and `run.log`. Combined: `COMPONENT=both|b8|b13`, `HOLD1` (s between the two attacks), `VICTIMJOBS`.

Attackers are open-loop: `IxFloodOL` issues at `RATE` keys/s from a schedule, independent of responses, and
logs per-second offered/issued/admitted/refusedA18/late; TOTAL line has `fullyIssued`. The H-B13 attacker is
one failing container (`b13-container.sh`, N files via `mkfiles.py`). The H-B13 victim probe is a second
DistributedShell AM (`b13-victim.sh`, relaunch-on-failure every 30 s) logged to `victim-launches.log`, with
`victim-monitor.sh` writing NM liveness + a ledger row every 30 s.

Ledger helpers (source lib.sh): `ledger_row` (last ledger.csv row), `recount` (touches
`ledger/recount.request`; the IndexCache recount thread writes `ledger/ledger-recount.log`).

Revised smokes (v2) and the BREAKER trip test:
```
RUN=smoke2-off-1    MODE=OFF bash harness/smoke.sh
RUN=smoke2-simple-1 MODE=SIMPLE BUDGET=128m bash harness/smoke.sh                       # H-B13 must stay uncharged
RUN=smoke2-d1-vfiles-1 MODE=D1 BUDGET=128m VHOLD=75 VFILES=2000 bash harness/smoke.sh   # victim listing > margin: reclaim then admit
RUN=smoke2-breaker-trip-1 MODE=BREAKER A18_XMX=1g bash harness/smoke.sh                 # limit 0.95 x 1 GiB with -Xmx2g: trips
```

F2 (not run yet): H-B13 per-entry size from a STOCK NM heap dump, then pass the values to every run:
```
RUN=h13-measure-1 bash harness/h13-measure.sh      # N=800000 LENS=60,120,180,255; OOM dump -> runs/h13-measure-1/h13.json
python3 -I harness/h13-fit.py <dump.hprof> --out h13.json   # the fit alone (shell, perchar; names.with_names too)
H13_SHELL=<shell> H13_PERCHAR=<perchar> RUN=... MODE=D1 BUDGET=... bash harness/run-b13.sh
```

## 4. Cleanup

```
ssh pc91 'jps | grep -v Jps; pgrep -u $USER -f "a18-proto" ; rm -f /mydata/s4/NODE-LOCK'
```
