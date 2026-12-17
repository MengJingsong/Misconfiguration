# Hadoop C5 — OOM at the shipped default heap? (A11 step 0 check)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/hadoop/cases/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver.md`;
`3B` = `REPO/experiments/OOM-exp/hadoop/stage3b-client-trigger/C5.md`;
`IDX` = `REPO/experiments/OOM-exp/hadoop/cases/_INDEX.md`.

## Draft

- Category: **yes** (`REPO/paper/a11-columns/default-heap-draft.md:81`, source `IDX:17`).
- Check reason (`default-heap-draft.md:144`): "index clauses ambiguous or disagree (no – service loss only, yes)"; other sources: "case: no – service loss only, yes; 3-b: no – service loss only, yes".

## Proposed

**`yes`** — DataNode heap OOM (`OutOfMemoryError: Java heap space` at `PacketReceiver.java:282`, thrown in the k-th write xceiver and caught by `DataXceiver.run`) at the shipped 30.0 GiB default heap **3/3** (T-def: k = 1,277 / 1,297 / 1,278), plus the diagnostic run Ddef-1 (k = 1,292) also OOM.

## Budget actually run

DataNode heap **30.0 GiB = 32,210,157,568 B** (JVM default ¼ RAM, no `HADOOP_HEAPSIZE_MAX`, no `-Xmx`), pc82 (125 GiB). Heap endpoint (no direct-memory role).

## Deciding quotes

- `IDX:17`: "→ xceiver `OutOfMemoryError: Java heap space` at `PacketReceiver.java:282`, caught by `DataXceiver.run`, at k = 116/116/116 (2 GiB), 227 (4 GiB), 415 (8 GiB), 738 (16 GiB), 1,277/1,297/1,278 at the shipped default 30.0 GiB (predicted 1,626–1,860; the arrays fill only the old generation, row O7); the DataNode stays up … at the default heap full-GC thrash (≥ 90 % stopped in the worst 60 s) made probe writes take up to 17 s or time out; no exit"
- `CASE:18-22`: "The k-th stream's xceiver throws a caught `OutOfMemoryError: Java heap space` at `PacketReceiver.java:282`: k = 116 (3/3) at 2 GiB, 227 at 4 GiB, 415 at 8 GiB, 738 at 16 GiB, and 1,277–1,297 (3/3) at the shipped 30.0 GiB default heap. The DataNode stays up with k − 1 buffers pinned, and every later large-packet pipeline fails. Other users' 64 KiB writes kept working at 2–16 GiB. At the default heap they slowed to 10–17 s or timed out under full-GC thrash."
- `CASE:453`: "was 2,147,483,648 / 4 / 8 / 16 GiB per arm, and **32,210,157,568 B (30.0 GiB)** at the JVM default."
- `CASE:483`: "| Tdef-1 | **T-def** shipped heap | 30.0 GiB | 1,278 + 52 | OOM, same stack, caught; DN up | **k = 1,277**; … after the endpoint the DataNode was in full-GC thrash: STW 0.59 over P, ≥ 90 % in the worst 60 s window (the protocol's service-loss criterion) …"
- `CASE:484`: "| Tdef-2 | T-def | 30.0 GiB | 1,298 + 59 | OOM, same stack, caught; DN up | **k = 1,297** …"
- `CASE:485`: "| Tdef-3 | T-def | 30.0 GiB | 1,278 + 14 | OOM, same stack, caught; DN up | **k = 1,278** …"
- `CASE:538`: "**Verdict:** **true positive** (…; a caught OOM counts, owner ruling of 2026-12-06)."
- `CASE:540-541`: "V1: T-2G 3/3 (k = 116, 116, 116) and T-def 3/3 at the shipped heap (k = 1,277, 1,297, 1,278)"
- `3B:5`: "shipped default heap 30.0 GiB 3/3 k = 1,277–1,297; caught xceiver OOM, DataNode stays up"

## Conflicts and resolution

The "service loss only" keyword comes from the clause about full-GC thrash **after** the endpoint ("at the default heap full-GC thrash (≥ 90 % stopped in the worst 60 s)…"). That thrash follows a real `OutOfMemoryError: Java heap space` in each T-def run; it is not a no-OOM GC service loss. The owner's `no – service loss only` category means "heap full, long STW, **no OOM error**", which does not apply. Resolved as `yes` 3/3.

Note for the owner (not a category change): the OOM is caught per xceiver and the DataNode never exits; the severity at the default heap is "every new large-packet pipeline fails + other users' writes 10–17 s or time out", not a process death. This is already accepted as an OOM by the owner ruling of 2026-12-06 (`CASE:538`). The k values are below the predicted range (row O7, arithmetic corrected, holder confirmed by the Ddef histogram, `CASE:488`).

## Confidence

**High.**
