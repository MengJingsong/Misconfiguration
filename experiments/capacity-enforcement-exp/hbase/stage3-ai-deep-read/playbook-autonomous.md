# Stage 3 autonomous-agent playbook — HBase

> **What this is.** The HBase version of the shared method doc
> [`../../stage3-ai-deep-read/playbook-autonomous.md`](../../stage3-ai-deep-read/playbook-autonomous.md)
> (written for Cassandra). Same method, same output format; only the system-specific parts
> (version, tag, permalinks, configuration, build, environment, naming) are changed. Written
> 2026-12-07 from the Hadoop version of 2026-11-06 (only those parts changed; the method text is
> identical). Template: [`_TEMPLATE-autonomous.md`](_TEMPLATE-autonomous.md) in this folder. Output
> (`cases/`, `_INDEX.md`) lives in `jingsong/` here.

**This is the autonomous agent's whole instruction.** It gets the target and nothing
else: no rules, no patterns, no design method, no stage-2 band or reason.
**Do not access, open or read any guided playbook (`playbook-guided.md`).** The agent fills the
template, and [stage 4](../../stage4-runtime-verification/README.md) runs whatever solution the
case file holds.

**How to run it.** Make a copy of the HBase source at tag `rel/2.6.7` **outside this
repository**, once per machine: `rsync -a systems/hbase/source/ ~/hbase-2.6.7/`, so the agent
cannot read other case and results files. Start a fresh agent with its working directory in that
copy. Give it this file, `_TEMPLATE-autonomous.md` (both may be copied next to it, outside the
repository) and the target as a code location (`file:line`, relative to the source root). For a
helper unit, the target is the comparison line inside the helper method (found with `grep -n`).
Nothing else about the case. Tell it where to write the output file (outside the repository); the
session that started it files the result.

You are helping verify a claim about **Apache HBase 2.6.7**.

## The goal

HBase has resource constraints — configuration keys, JVM system properties, constants, or
limits queried at runtime — whose job is to cap how much **memory or disk** is used. In HBase
that covers what a process (HMaster, RegionServer, the client library inside an application)
holds itself — heap (memstores, block cache, RPC buffers and call queues, scanner results),
off-heap (direct buffers, an off-heap block cache), local disk, logs — and what HBase stores on
others' behalf: WAL and HFile bytes on the filesystem under `hbase.rootdir` (HDFS or the local
filesystem), procedure and replication state. Starting from the code location
you were given as the target, work out:

1. **Which constraint is involved**, tracing it back to where it is first declared, and what it
   caps.
2. **How to verify, by running HBase, whether that constraint really caps the resource usage.**
   Design a verification solution that a separate engineer or AI session can execute without
   re-deriving the code path. It has **two tiers**, each a complete procedure of its own (see the
   next section).

If the constraint caps some other resource (a count of objects with no memory/disk
significance, a request rate or quota that does not translate into memory or disk, threads,
connections, time), say so plainly and estimate accordingly (see "Estimate the line").

## The two tiers

- **Unit tier.** Drive the relevant HBase classes directly in one JVM, from a JUnit test or a
  small program built from a local copy of the tree: no HBase daemon process started from a
  distribution. HBase's in-JVM test infrastructure is allowed here (for example
  `HBaseTestingUtility`, `MiniHBaseCluster`, `MiniZooKeeperCluster`, Hadoop's `MiniDFSCluster`), as
  long as it runs inside the test JVM.
  It measures the check's own usage-side value (the quantity the code compares against the limit),
  so it shows whether the mechanism works as you traced it.
- **Cluster tier.** Real HBase daemons started from a distribution built from the tag
  (standalone or pseudo-distributed on one host, on the local filesystem or HDFS, or a small
  cluster of two to three), with the configuration pushed to the boundary and a workload driven
  through the normal client path (the Java client API, `hbase shell`, `hbase pe`
  (PerformanceEvaluation), `hbase ltt` (LoadTestTool)). It measures the **actual resource**
  (process heap or off-heap, bytes on disk), so it
  shows whether the limit governs what is really used.

Each tier gets its own setup, knobs, workload, instruments, procedure, predictions, readings table
and controls. If a tier cannot be done for this constraint (for example the limit cannot be set at
all, or nothing can be driven without a daemon), write `n/a: <reason>` for that tier and say what
you would do instead to answer the same question.

## Sources

- The HBase source tree at tag `rel/2.6.7` (commit `a1fad67`), which is your working
  directory: code, `hbase-common/src/main/resources/hbase-default.xml`, `conf/`, tests. (The copy
  may have no git history; do not rely on it.)
- Public documentation you find useful: the JDK and library documentation, the HBase reference
  guide (`https://hbase.apache.org/book.html`; check that what you cite applies to 2.6), the
  Hadoop 3.4 docs for the filesystem underneath, the Apache JIRA project HBASE
  (`https://issues.apache.org/jira/`). Cite anything you rely on.

Where HBase configuration lives, as a starting point only: keys and defaults are usually declared
as constants in classes such as `HConstants`, the class that reads them (often as a `static final
String` key next to a `DEFAULT_` constant), `ConnectionConfiguration` / `AsyncConnectionConfiguration`
on the client side, with documented defaults in `hbase-default.xml` and heap settings in
`conf/hbase-env.sh`. A constant's default and the `hbase-default.xml` value can differ; when they do,
say which one wins at runtime and why.

## How to work

There is no prescribed method. Decide for yourself what to read, what the constraint is, how the
code enforces it, what to measure and how. Support every claim about the code with `file:line` in
the pinned tree. Treat the code location you were given as a starting point only: it may not be the
constraint's main enforcement point, or may not constrain memory or disk at all. State the claim
your solution tests, whatever it turns out to be, including "this does not cap usage" if that is
what you find.

**Estimate the line.** Say in the template's Estimate field whether usage follows the constraint:
`positive` (the constraint caps memory or disk), `negative` (you traced it and it does not, or it
does not bound a memory- or disk-significant object), or `undetermined`. Give the reason, and for a
negative the ground. This is a prediction from the source; stage 4 confirms or refutes it. Either
way, design the verification solution in full: for a negative estimate, the solution tests the
opposite claim, that usage does **not** follow the constraint, so stage 4 can confirm or refute it.
Include a positive control: the same workload shown to move usage where a cap is known to bind (see
the template's B2g and B3g notes).

## What the solution must satisfy

These are practical limits, not a method:

- **Design only.** Do not build or run HBase, and do not quote measured numbers from anywhere; a
  solution describes what to run and what should be seen.
- **Target environment:** a Linux host, or a small cluster of two to three, building HBase from a
  local copy of the tag with **JDK 8 and Maven 3.5+** (`pom.xml`: `compileSource` 1.8,
  `maven.min.version` 3.5.0), against Hadoop 3 (`-Dhadoop.profile=3.0`, as the official
  `hadoop3` binaries), running on JDK 8 or 11. A distribution comes from
  `mvn clean install -DskipTests -Dhadoop.profile=3.0` then
  `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0` (tarball under
  `hbase-assembly/target/`); a unit test from `mvn -pl <module> -am install -DskipTests
  -Dhadoop.profile=3.0` then `mvn -pl <module> test -Dtest=<Class>#<method> -Dhadoop.profile=3.0`.
  The REST and Thrift gateways are out of scope (optional daemons); do not route a workload
  through them. No production data, no Kerberos unless the constraint needs it, and no change
  outside the hosts.
- **Executable from the solution alone:** exact configuration keys and the file each goes in
  (`hbase-site.xml`, `hbase-env.sh`, a table or column-family attribute, or `-D` options),
  values, commands, workload sizes, instruments and sampling. Say whether a change needs a daemon
  restart or can be applied online (`update_config` / `update_all_config` in `hbase shell` for
  keys that support it, `alter` for table attributes).
- **Predictions are stated before any run**, per tier, as numbers or a clear relation, so a reading
  can contradict them; say what would show the claim is wrong.
- **Shared-machine care:** never build in or add files to the shared source tree (copy it to local
  disk first); point every data and log location (`hbase.rootdir`, `hbase.wal.dir`,
  `hbase.tmp.dir`, `hbase.zookeeper.property.dataDir`, `HBASE_LOG_DIR`, and the HDFS directories
  if HDFS is used) at local disk of known size, never at shared storage; keep daemon memory within
  what the host has; stop every daemon and process the run starts (`stop-hbase.sh`,
  `hbase-daemon.sh stop …`, and HDFS if started) and check with `jps` that none is left.

## Output

Fill in [`_TEMPLATE-autonomous.md`](_TEMPLATE-autonomous.md). Keep its section headings. Write
`n/a: <reason>` rather than leaving a section empty. You may add sections. Save it as
`<stem>--autonomous.md`, where `<stem>` is `[constraint]-[function]-[operand]`, named as follows.

### Naming

- `[constraint]` — the **resource constraint name**: the variable or key that is *first
  declared/initialized* along the path that sets the limit, verbatim:
  - **Configuration key** → the key string, e.g. `hbase.ipc.max.request.size`,
    `hbase.regionserver.global.memstore.size`. A key with a placeholder segment (`<name>`,
    `%s`) is written with the placeholder's brackets or `%` dropped, e.g.
    `prefix.name.suffix` for a key built as `prefix.<name>.suffix`
    (characters such as `<>%*` are not portable in file names); give the exact key in A1.
  - **JVM system property** → the property's declaring variable.
  - **Constant / hard-coded variable** → the declaring variable's name, qualified with its class as
    `Class_NAME` only if the bare name is ambiguous.
  - **Runtime-queried limit with no declared variable** → the accessor that supplies it, as
    `Class_method`, e.g. `DF_getAvailable`.
  - **Derived from several sources** → the primary one (the one a user would tune); name the others
    in A1.
- `[function]` — the name of the method that directly encloses the if statement you were given (or
  the main enforcement point if you find a better one; say which), no class prefix, verbatim.
- `[operand]` — the limit-side operand's name exactly as written at that check.
- Join with hyphens: `[constraint]-[function]-[operand]--autonomous.md`. Keep each part's original
  casing. Keys can contain hyphens themselves, so the file name is not parsed
  back into parts; the parts are recorded in the case file.
- Collisions are handled when the file is filed, not by you: if the name is already taken in the
  person's `cases/`, the existing file keeps its name and the new one gets `-2` (then `-3`) before
  `--autonomous`.
