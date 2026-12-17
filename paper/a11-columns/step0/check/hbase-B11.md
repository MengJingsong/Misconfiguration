# HBase B11 — OOM at the shipped default heap? (A11 step 0 check)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/hbase/cases/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text.md`;
`3B` = `REPO/experiments/OOM-exp/hbase/stage3b-client-trigger/B11.md`;
`IDX` = `REPO/experiments/OOM-exp/hbase/cases/_INDEX.md`.

## Draft

- Category: **mixed / conditional** (`REPO/paper/a11-columns/default-heap-draft.md:105`, source `IDX:23`).
- Check reason (`default-heap-draft.md:151`): "index clauses ambiguous or disagree (no – survives, yes)"; other sources: "case: no – survives, yes; 3-b: no – survives, yes".

## Proposed

**`yes`** — RegionServer heap OOM (`Java heap space` in the heartbeat's `TextFormat` render, then the shipped `kill -9`, RS exits) at the shipped 30.0 GiB default heap **3/3** (D-default-1/2/3: +91.4 / +88.5 / +103.7 s), **with a condition**: memstore and block cache first filled to their shipped capacities (the case's "Mixed" stack), then 4 concurrent 255 MiB zero-filled puts. The same burst without that stack: 0/1 at 30.0 GiB (B-def-1).

The draft's verdict and the handoff's note agree that the case file reads "shipped 30.0 GiB 3/3": verified (`CASE:11`, `CASE:20-21`, `CASE:571-573`, `CASE:592`). The draft's "mixed" comes from the keyword "survives" (B-def-1 without the stack) and from the case's own word **"Mixed"**, which is the case's *mechanism* label (combo-playbook: the render excess plus memstore/block cache at shipped capacity), not the A11 category `mixed / conditional`.

## Budget actually run

RS heap **30.0 GiB = 32,210,157,568 B** (no `HBASE_HEAPSIZE`, no `-Xmx`; CMS; direct limit = heap, not involved), pc89 (125 GiB). Heap endpoint.

## Deciding quotes

- `IDX:23`: "→ `Java heap space` on the RS main thread and the stock `kill -9`: 2 GiB 3/3 (+8–11 s); shipped 30.0 GiB default heap 3/3 (+89–104 s) with 4 concurrent 255 MiB zero puts after memstore and block cache are filled to their shipped capacities (Mixed); without that stack 8 GiB 3/3, 12 GiB 3/3, 16 GiB 1/3, default 0/1; controls (same bytes as 1 MiB puts) and intervention (render the class name only) 0/3 in both regimes"
- `CASE:11` (Verdict): "**true positive** — `verified-OOM · deployment` (2 GiB 3/3 RS exits after one careless 96 MiB put; shipped 30.0 GiB default heap 3/3 with the Mixed stack; plain boundary ≈ 16 GiB: 12 GiB 3/3, 16 GiB 1/3, default 0/1)"
- `CASE:456-457`: "**32,210,157,568 B = 30.0 GiB** with no `HBASE_HEAPSIZE` (D-, C-, I-1-default, B-def; no `-Xmx` on the command line; MaxNewSize 2,006,515,712; CMS old gen capacity 29,495,744 K = 30.2 GB)"
- `CASE:497`: "| D-default-1 | test (Mixed) | **30.0 GiB** | stack, then 4 threads × 255 MiB zero puts, 600 s budget | **heap exit +91.4 s** | … last Full GC (allocation failure) 28.47 → 28.47 GB live of 30.2 GB old, then `Java heap space` → `kill -9` …"
- `CASE:498`: "| D-default-2 | test (Mixed) | 30.0 GiB | same | **heap exit +88.5 s** | …"
- `CASE:499`: "| D-default-3 | test (Mixed) | 30.0 GiB | same | **heap exit +103.7 s** | …"
- `CASE:503-505`: C-default-1/2/3 (matched control, same stack, 1 MiB puts): "none (RS up at 600 s + hold)"; `CASE:500-502`: I-1-default-1/2/3 (intervention): "none".
- `CASE:515`: "| B-def-1 | B-search (plain) | 30.0 GiB | same | none | 40 puts (10.70 GB) accepted, 1 put failed in the client after its retries …"
- `CASE:571-574`: "and at the **shipped 30.0 GiB default heap 3/3** with four concurrent 255 MiB zero puts once memstore and block cache hold their shipped capacities (Mixed). Without that stack the same burst's boundary is ≈ 16 GiB (8 GiB 3/3, 12 GiB 3/3, 16 GiB 1/3 exits; the default heap 0/1)."
- `CASE:579-580`: "At the default heap the case is **Mixed**: both the render excess and the memstore and block cache at their shipped capacities are needed (B-def-1 survives without the stack; I-1-default and C-default survive with it)."
- `3B:96-97`: "Reach **alone** at the open default (every step, the default-heap stack included, is the attacker's own stock-client calls; admin RPCs are unchecked) and for a table creator."

## Conflicts and resolution

1. **"no – survives" vs "yes".** Both are true for different arms at 30.0 GiB: plain burst 0/1 (B-def-1), stacked burst 3/3 (D-default). The stack is memstore ≈ 11.6 GB and block cache ≈ 12.2 GB, i.e. both at (just below) their shipped capacities — the normal steady state of a loaded RegionServer, and at the open default the attacker builds it with its own stock calls (`3B:96-97`). A run at the shipped heap ended in a heap OOM 3/3 with matched control and intervention 0/3, so by the A11 rule this is `yes`. If the owner wants the condition visible in the category, `mixed / conditional` is defensible, but then every `yes` that needed a pre-filled cache would need the same treatment; I recommend `yes (3/3, memstore + block cache at shipped capacity)` with the condition in the evidence text.
2. **Client type at the default heap is malicious** (4 concurrent 255 MiB zero-filled puts timed against a filled RS, `CASE:12`); the careless one-96 MiB-put form works only at ≤ 2 GiB (`IDX:23` 3-b column: "careless form one stock 96 MiB wide-row Put at ≤ 2 GiB"). Worth stating wherever the paper cites B11 at the default heap.

## Premise / condition flag (as asked)

- The **"any authenticated principal, no grant"** level holds only at small RS heaps or with blocked memstore updates: `3B:27` "any authenticated principal, no grant, given RS heap ≲ 5 GiB or updates blocked on the global memstore (code)"; `3B:100` "no grant: RS heap ≲ 5 GiB (rare in production; the shipped default is 30 GiB on these nodes)". Confirmed only at 2 GiB (`3B:273`, 3/3). It does **not** carry to the shipped 30 GiB heap.
- At the shipped heap under Kerberos + AccessController the lowest confirmed-by-design level is **table creator** (`3B:62`: "**table creator: triggers alone at the shipped 30 GiB heap.** Its own pre-split table supplies all of D-default's stack"), or a table writer given a many-region writable layout (`3B:98`). Note `3B:288-289`: "the table creator's default-heap stack under AccessController (stage 2 built it at the open default)" was not itself run.
- The `yes` at the default heap therefore rests on the **open default** (no auth; stage 2 ran there, ruling 11): there, no credential is needed, which is why B11 sits in the no-credential 19. Under a secured deployment, a "no grant" claim at the shipped heap would be unsupported; only "table creator" applies.
- The `yes` also depends on the Mixed stack (above); without it the boundary is ≈ 16 GiB.

## Confidence

**High** that the case file reads 30.0 GiB 3/3 and that the draft's "mixed" is a keyword artefact; **medium-high** on `yes` vs `mixed / conditional` (labelling of the Mixed-stack condition).
