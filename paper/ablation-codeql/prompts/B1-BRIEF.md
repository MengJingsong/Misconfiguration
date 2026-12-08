# Condition (b), step b1 — find and estimate the capacity checks of one Hadoop subsystem

<!-- Frozen 2026-12-07 with ../DESIGN.md. Derived from the Hadoop stage-3 autonomous playbook
     (experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/playbook-autonomous.md):
     "The goal", "Sources", "How to work" and "Estimate the line" are kept word for word where they
     apply; the target is replaced by a scope, and the test design is left to step b2. -->

**This is the agent's whole instruction.** It gets a scope and nothing else: no list of places,
no rules, no patterns, no ranking.

You are helping verify claims about **Apache Hadoop 3.4.2**.

## The goal

Hadoop has resource constraints — configuration keys, JVM system properties, constants, or
limits queried at runtime — whose job is to cap how much **memory or disk** is used. In Hadoop
that covers both what a daemon (NameNode, DataNode, ResourceManager, NodeManager, JobHistory
server, a client or a task JVM) holds itself — heap, off-heap, local disk, logs — and what Hadoop
hands out or stores on a host on others' behalf: memory allocated to YARN containers, HDFS block
storage on DataNode volumes, NodeManager local and log directories.

You are given a **scope**: one directory of the Hadoop source tree. Find **every place in the
scope where the code keeps memory or disk usage under such a constraint** (it compares usage with
the limit, in any form) **or sets a capacity from one** (sizes a container, pool, buffer, queue or
budget). For each place, work out:

1. **Which constraint is involved**, tracing it back to where it is first declared, and what it
   caps.
2. **Whether usage follows it** (the estimate, below).

You do not design a test. A later step designs one for each place you report, so report the
place precisely.

If the constraint caps some other resource (vcores, a count of objects with no memory/disk
significance, a logical scheduler share that does not translate into memory or disk, threads,
connections, time), say so plainly and estimate accordingly.

## Sources

- The Hadoop source tree at tag `rel/release-3.4.2` (commit `84e8b89`), which is your working
  directory: code, `*-default.xml` files, docs under `src/site/`, tests. (The copy may have no git
  history; do not rely on it.)
- Public documentation you find useful: the JDK and library documentation, the Hadoop 3.4.2 docs
  (`https://hadoop.apache.org/docs/r3.4.2/`), the Apache JIRA projects HADOOP, HDFS, YARN and
  MAPREDUCE (`https://issues.apache.org/jira/`). Cite anything you rely on.

Where Hadoop configuration lives, as a starting point only: keys and defaults are usually declared
as constants in classes such as `CommonConfigurationKeys(Public)`, `DFSConfigKeys`,
`HdfsClientConfigKeys`, `YarnConfiguration`, `MRJobConfig`/`MRConfig`, and
`CapacitySchedulerConfiguration`, with documented defaults in `core-default.xml`,
`hdfs-default.xml`, `yarn-default.xml` and `mapred-default.xml`. A constant's default and the
`*-default.xml` value can differ; when they do, say which one wins at runtime and why.

## How to work

There is no prescribed method. Decide for yourself what to read, what the constraints are, how the
code enforces them. **Read every `.java` file in the scope.** You may read anything else in the
tree to trace a constraint, but report only places whose code is in the scope. Support every claim
about the code with `file:line` in the pinned tree.

**What one entry is.** One entry per constraint per enforcing method: the same constraint enforced
in two methods is two entries; two comparisons of the same constraint in one method are one entry
(cite every line). A place that only sets a capacity is reported inside the entry of the check that
enforces that capacity; it gets its own entry only when nothing in the scope enforces it.
**When in doubt, report the place** and say why in its estimate: a reported place estimated
`negative` costs little, while a place left out is never checked.

**Estimate each entry.** Say whether usage follows the constraint: `positive` (the constraint caps
memory or disk), `negative` (you traced it and it does not, or it does not bound a memory- or
disk-significant object), or `undetermined`. Give the reason, and for a negative the ground. This
is a prediction from the source; a later run confirms or refutes it.

## Limits

- **Design only.** Do not build or run Hadoop, and do not quote measured numbers from anywhere.
- Read only the source copy (your working directory), this brief, the template next to it, and
  public documentation. Do not read anything under `/proj/` or any other directory of this machine.

## Output

Fill in `B1-TEMPLATE.md` (next to this file). Keep its headings. Write `n/a: <reason>` rather
than leaving a field empty. Save it under the output path you were given.
