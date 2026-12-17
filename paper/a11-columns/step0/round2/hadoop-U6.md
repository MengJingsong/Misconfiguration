# Hadoop U6 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CDIR` = `REPO/experiments/OOM-exp/hadoop/cases/Server.responseQueue--non-reading-client-pins-built-responses`;
`CASE` = `CDIR/Server.responseQueue--non-reading-client-pins-built-responses.md`;
`AM` = `CDIR/amendments.md`;
`3B` = `REPO/experiments/OOM-exp/hadoop/stage3b-client-trigger/U6.md`;
`IDX` = `REPO/experiments/OOM-exp/hadoop/cases/_INDEX.md`.

## Draft

- Category: **yes** (`REPO/paper/a11-columns/default-heap-draft.md:82`, source `IDX:18`).
- Check reason (`default-heap-draft.md:132`): "index clauses ambiguous or disagree (no – service loss only, yes)"; other sources: "case: no – service loss only, yes".

## Proposed

**`yes` — 2/2** (T-def-1, T-def-2; T-def-3 not run, amendment A4). NameNode `java.lang.OutOfMemoryError: GC overhead limit exceeded` at the shipped 30.0 GiB heap, k ≈ 31,323 / 31,319 queued `getListing` responses, after 5–9 min of full-GC thrash; RPC dead for the rest of the run, process up.

## Budget actually run

NameNode heap **30.0 GiB = 32,210,157,568 B**, no `HADOOP_HEAPSIZE_MAX` (JVM default ¼ RAM, pc75 125 GiB), Parallel GC, direct = heap (not involved). Heap endpoint. Also 2 GiB 3/3, 4 / 8 / 16 GiB 1/1 each; no heap boundary found.

## Deciding quotes

- `IDX:18`: "≈ 16,717 (16 GiB), ≈ 31,320 2/2 at the shipped default heap (30.0 GiB, after 5–9 min of full-GC thrash; all 1.5–4 % below the predicted ranges, row O7); the OOM then spread to every allocating thread: in every test run the NameNode's RPC service stayed dead for the rest of the run (handlers/Reader/Listener dead, heap still full after the attacker closed, other users' calls hung, ≥ 90 % STW) … no heap boundary found"
- `CASE:21-22`: "≈ 16,717 / (16 GiB), ≈ 31,320 (2/2) at the shipped 30.0 GiB default heap after 5–9 min of full-GC thrash"
- `CASE:473`: "**32,210,157,568 B (30.0 GiB)** with no `HADOOP_HEAPSIZE_MAX` (T-def)"
- `CASE:509` (T-def-1): "**OOM** first at **+554.5 s** after ≈ 9 min of back-to-back full GCs (pauses 10–35 s, `JvmPauseMonitor`); uncaught in `IPC Server handler 3`, 6, 9, Jetty, `NameNodeResourceMonitor`, idle scanner (`.out`; …); process up, RPC dead | **k ≈ 31,323** …"
- `CASE:510` (T-def-2): "**OOM** first at **+304.8 s** after full-GC thrash; uncaught in the idle connection scanner, `IPC Server handler 7` and 3, `process reaper`, `GcTimeMonitor`, `NameNodeResourceMonitor` (`.out`; …); process up, RPC dead | **k ≈ 31,319** …"
- `CASE:575`: "T-4G, T-8G and T-16G 1/1 each and T-def **2/2** at the shipped 30.0 GiB heap (T-def-3 not run, A4)."
- `CASE:583-584`: "V7: 2 GiB (ideal) up to the JVM default heap (30.0 GiB), the largest budget, which still / reaches the endpoint; no heap boundary was found."
- `AM:50-51` (A4): "at the JVM default heap (30.0 GiB) the first OOM came only after ≈ 9 min of back-to-back full GCs (T-def-1: / `GC overhead limit exceeded` at +555 s)"; `AM:53-54`: "**T-purge, then T-def-2; T-def-3 is not run**. T-def is reported as n/N of the runs made"
- Raw logs: `CDIR/logs/tdef-1/namenode-out-errors.txt:1`: "Exception in thread "IPC Server handler 3 on default port 8020" Exception in thread "qtp1371957475-111" java.lang.OutOfMemoryError: GC overhead limit exceeded"; `CDIR/logs/tdef-2/namenode-out-errors.txt:1`: "Exception in thread "IPC Server idle connection scanner for port 8020" java.lang.OutOfMemoryError: GC overhead limit exceeded"; `CDIR/logs/tdef-1/vmflags.txt:3`: "-XX:MaxHeapSize=32210157568".

## Conflicts and resolution

1. **"no – service loss only" vs "yes".** The service-loss keyword comes from the case's description of what happens around the OOM ("sustained full-GC service loss", `CASE:49`; ≥ 90 % STW before and after). The A11 category `no – service loss only` is for runs with **no** OOM error; both T-def runs logged `java.lang.OutOfMemoryError: GC overhead limit exceeded` in many threads (9 OOM lines in `.out` per run, `CDIR/logs/tdef-1/endpoint.txt`). So `yes`.
2. **OOM flavour.** The error is the Parallel GC overhead-limit flavour, not `Java heap space`; the case predicted either (`CASE:45`) and the owner ruling of 2026-12-06 counts a (caught) OOM as the endpoint (`CASE:572-573`: "a caught OOM counts and a 2 GiB result is a deployment result, owner rulings of 2026-12-06"). It is a real `OutOfMemoryError` (unlike the VM-limit flavour the owner excluded on 2026-12-10). Worth one phrase in the evidence text in case the owner wants "GC overhead" distinguished.
3. **n = 2, not 3.** T-def-3 was dropped for the 6-h budget (A4) before any further reading; the draft should say "2/2", not imply 3/3.
4. **Load scaling**: k scaled with the heap (2,068 → 31,320, linear at 0.785 MB/call), with N = 120,000 frames planned at the default (`CASE:407`), so the run was not cut short by an operation cap before the endpoint.

## Conditions

None beyond the case's: default `simple` auth, any user name, one non-reading raw-socket connection (`3B` label: "alone · any user name … any principal, no grant, under Kerberos", `IDX:18`). No pre-fill or cache condition.

## Confidence

**High** (two runs at exactly the shipped heap, both with an `OutOfMemoryError` line; only the flavour and n = 2 need stating).
