# Paper check: would this Cassandra case OOM at the shipped default heap? (A11 step 0)

Repository (read only): `/proj/misconfiguration-PG0/git-repos/Misconfiguration` (below: `REPO`).
Background, read first: `REPO/paper/a11-columns/HANDOFF-default-heap.md` (steps 0–1) and
`REPO/experiments/OOM-exp/cassandra/default-heap/README.md` (A17: ten Cassandra cases re-run at the shipped heap).

## The question

Cassandra 5.0.9 as shipped, on our 125 GiB, 32-CPU nodes: `cassandra-env.sh` resolves the heap to **31,744 MiB** (G1)
and the direct-memory limit to **15,872 MiB** (heap / 2). Settings derived from the heap (fractions of heap, of
direct memory, of RAM, of CPUs) take their values from these. The case you check was verified at a much smaller
budget. Before anyone spends node time, decide **on paper** whether a run at the shipped budget can end in an OOM.

- The reliable direction: if a bound that does **not** grow with the heap (thread pool sizes, connection or peer
  counts, timeouts, fixed-size buffers, per-request caps, data the attack can make the node hold) keeps the held memory
  below the shipped heap or direct limit, the verdict is "no OOM by the case's own bound". Show the arithmetic.
- The unreliable direction: "it OOMed at a small heap, so it OOMs at the default" is **not** a valid inference. A17's
  lesson: of ten cases that OOMed at small heaps, at 31,744 MiB six still OOMed, three gave only GC service loss (heap
  full, stop-the-world ≥ 90 %, no OOM error: its own class, not an OOM) and one survived. In B23 a heap-scaled
  operation count ended the attack early. If a run is needed, say how the load must scale.

## What to produce

One Markdown file per case at `~/a11-step0/paper-check/<CASE>.md` (e.g. `C1.md`), with these sections:

1. **Existing readings.** Every budget (heap / direct) the case ran at and its result, with `file:line`. Search the
   case file, its stage-3-b file (`REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/<CASE>.md`) and the
   index row (`REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`). State plainly whether any run at 31,744 MiB heap
   (or 15,872 MiB direct for a direct endpoint) exists. Quote the line.
2. **What the mechanism holds.** Held memory as a function of the load and of each limit; for each limit say whether
   its default is fixed or derived from heap / direct / RAM / CPUs, with its value at the shipped budget and a source
   citation (case-file line, or Cassandra source `file:line`).
3. **Bounds that do not grow with the heap**, each with its value and citation, and whether one of them caps the held
   memory below the shipped budget.
4. **Verdict**: one of
   - `no OOM by own bound` (arithmetic shown; then no run is needed),
   - `run` (how the load scales: factor, peers/nodes, connections, data size; whether one node suffices or more are
     needed; estimated time to OOM per run; whether GC service loss is the likelier endpoint),
   - `unclear` (what would decide it).
5. **Ranking inputs**: likelihood 1 (very unlikely) – 5 (near certain) that a frozen D-T run at the shipped budget
   ends in a heap or direct-memory OOM (not GC service loss only), and node-hours for D-T ×3 + D-C ×1 including setup.
   Two sentences of reasoning.

Keep it factual and short (at most about 120 lines per case). Every number needs a source.

## Rules

- **Do not edit, create or delete anything in the repository** (a shared checkout; several sessions commit there).
  Write only under `~/a11-step0/paper-check/`.
- Cassandra 5.0.9 source is on node `pc89` at `/mydata/s4/cassandra-base/` (also `pc34`). Read it only with
  read-only commands over ssh, e.g. `ssh pc89 "grep -n ... /mydata/s4/cassandra-base/src/java/..."` or `sed -n`.
  Do not start processes, write files or take locks on any node. `conf/cassandra.yaml` and `conf/cassandra-env.sh`
  there are the shipped ones.
- No runs. This is a reading exercise.
- Your final reply: for each case one line `CASE | verdict | likelihood | node-hours | the deciding bound or factor`.
