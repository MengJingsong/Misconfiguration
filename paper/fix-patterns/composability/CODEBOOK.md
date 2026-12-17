# A18 composability codebook (C1; frozen before labelling, 2026-12-17)

**Unit.** One true-positive case (85 cases; `cases.tsv`). Evidence comes only from the case file: the run tables, the
dump/histogram lines, the GC/heap readings, the mechanism and the summary. Every label cites file:line.

**Purpose.** For each case, decide whether its attack can serve as a component of a combined attack under
`paper/fix-patterns/prototype/AMENDMENT-A1.md` §3. A component must hold a chosen amount s ≈ 0.6 of the free heap with a
peak close to what it holds (r = peak / held < about 1.55). It must stay below the endpoint alone and add up with
another component in the same process.

## Fields

1. **`process`**: the JVM process that fails (e.g. Cassandra node; Hadoop NameNode, DataNode, ResourceManager,
   NodeManager, or "any Hadoop IPC server"; HBase RegionServer or Master). If the vulnerable code is shared by several
   processes, as with a generic RPC server, write the process tested in the case and set `shared_code` = yes.
2. **`footprint`**: how the attack's memory is held at the endpoint. Pick one:
   - **R, retained**: held after the request that created it completes, until a lifecycle event such as eviction,
     completion cleanup or restart. Examples: cache entries, per-app state, interned strings.
   - **C, per-connection / in-flight**: held while a connection, request or stream stays open. It grows with the number
     held open at once and is released when they close. Examples: stalled frames, queued responses, per-peer handlers.
   - **T, transient amplification**: the bulk exists only during one request, and the peak within that request is well
     above what is left afterwards. Examples: building a large string or listing, decompressing, materialising a
     result.
   - **X, mixed or unclear**: give the reason.
3. **`r_class`**: the ratio of peak to held, from the case's evidence. `low` means r < about 1.55, where held ≈ peak or
   the growth is gradual. `high` means r ≥ about 1.55, where large short-lived copies sit on top of what is held.
   `unclear` means the evidence does not show it.
4. **`size_control`**: can an attacker set the amount held to a chosen value s (rather than all or nothing)? For example
   a count of keys, connections, files or items, or a declared length.
   - `yes`: a near-continuous knob.
   - `coarse`: large steps, such as one 128 MiB frame or one request of fixed size.
   - `no`: all or nothing.
5. **`composable`**: derived by the rules below, not judged.
   - **yes**: footprint R or C, r_class low, size_control yes or coarse with a step ≤ about 0.1 F.
   - **single-only**: footprint T, or r_class high.
   - **unclear**: anything else.
6. **`notes`**: one or two sentences, with the evidence lines.

## Boundary rules

- **K1.** An attack that grows gradually and fails by GC overhead is R or C, judged by what holds the memory. It is not
  T.
- **K2.** If the case's stage says "transient" in its mechanism cell, start from T and move away only with dump evidence
  that the bulk is still held after the request.
- **K3.** Off-heap direct-memory failures (Netty or direct buffers) are labelled the same way, with `process` noting
  "direct".
- **K4.** Do not use intervention or fix text. It is irrelevant here.
