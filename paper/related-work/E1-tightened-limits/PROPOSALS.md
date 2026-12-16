# E1 — tightened limits: desk check and proposals (for the owner)

*Written 2026-12-16 by the AI after the owner said "好的" (go) to step 1 of E1 (desk check only, no node time). Not
paper text. Nothing has been run. The five desk reports, each by a fresh read-only agent with file:line citations into
the shipped sources and the case files, are in [`desk/`](desk/); the AI spot-checked the key defaults (Cassandra
`Config.java:526-532`, Hadoop `core-default.xml:3848`, HBase `NettyRpcFrameDecoder.java:78`).*

## Why E1 (from the related-work threat review, 2026-12-14)

SmartConf (ASPLOS '18) frames a count limit that does not prevent OOM as a tuning problem. Our §8 answers it with two
sentences that are argued, not yet run:

- §8 ¶1: "Retuning one limit does not help when it charges a quantity other than the memory held (bypass), or when
  limits that each hold are never summed (convergence)."
- §8 ¶4: "… memory accumulates at holders none of them [the existing byte limits] sees."

E1 re-runs confirmed cases at the **shipped default heap** with the relevant limits **tightened** and tests whether the
OOM persists. Selection rule (A11, owner 2026-12-12): a run is chosen by the paper sentence that lacks evidence.

## Result of the desk check

Tightening rule used: max(1/10 of the default, the documented minimum); a byte limit whose default is "off" is tested
at 64 MiB.

| Case | Mechanism | Limits tightened (default → E1) | Prediction at the shipped heap | Verdict | Node, time |
|---|---|---|---|---|---|
| **HBase B3** — zlib cell block charged at its compressed size | bypass | `hbase.ipc.max.request.size` 256 MB → 25.6 MiB; `hbase.ipc.server.max.callqueue.size` 1 GiB → 102.4 MiB | **OOM 3/3, trigger unchanged**: the 2,088,311 B frame passes both checks; both are checked on wire bytes before `decompress`. Only a cap < 2.09 MB stops this frame, and that also rejects a normal 2 MiB client write buffer | keep, strong | pc82, ≈ 40 min |
| **Cassandra B13** — v5 stalled client, response frames off the pool | bypass | `networking_cache_size` 128 → 12 MiB; native in-flight 3,174 → 317 MiB, per IP 794 → 79 MiB; receive queue 1 MiB → 102 KiB; max frame 16 → 1 MiB | **Direct-memory OOM 3/3 at ≈ 285 s, trigger unchanged**: no setting charges held response frames (request permits are released at framing). Lowering `MaxDirectMemorySize` only brings the OOM sooner (already measured: 38/74/143 s) | keep, strong | pc91, ≈ 40 min |
| **Hadoop C1** — `ipc.maximum.data.length` × stalled connections (Fig. 1a) | convergence | `ipc.maximum.data.length` 128 MiB → 12.8 MiB | **OOM 3/3 at ≈ 2,050–2,100 connections** (confirmed run: ≈ 210): the trigger cost rises ≈ 10×, the defect stays open; `ipc.server.max.connections` is 0 (unlimited); the idle scanner starts only above 4,000 connections. The 1/10 value would reject block reports of DataNodes with ≈ 1 M blocks (why the default is 128 MB, HADOOP-16452) | keep, strong | pc99, ≈ 1 h |
| **Hadoop B10** — SpillRecord loaded before the index-cache check | bypass | `mapreduce.reduce.shuffle.indexcache.mb` 10 → 1 MiB; second arm also shuffle threads 80 → 8 and connections ∞ → 8 | **Cap alone: no change** (burst ≈ 60/80 caught OOMs; retention arm pins ≈ 21.5 GB ≈ 20,000 × the cap; the `int` wrap is independent of any cap ≥ 1 MiB). **With threads/connections at 8 the burst arm is probably stopped** (≤ 8.6 GB in flight); the retention arm is not | keep, strong for the cap; mixed overall | pc75, 1.5–2 h |
| **Cassandra B16** — `tombstone_failure_threshold` counts markers, not bound bytes | bypass | threshold 100,000 → 10,000; `local_read_size_fail_threshold` off → 64 MiB; `row_index_read_size_fail_threshold` off → 64 MiB | **Threshold: trigger cost raised ≈ 2–5×** (65,535 B bounds; OOM at c ≈ 12–32 vs 6). **`local_read_size`: no effect** (charges ≈ 0.5–4.9 MB of a read that holds ≥ 1 GiB; existing E-RT runs already OOM 3/3 with it on). **`row_index_read_size` (off by default) probably closes it** at 31,744 MiB | keep; strong for the byte limit a reviewer would enable, weak for the count | ms0611, 1.5–2 h |

Total ≈ 5–6 h of node time on five different nodes; the cases can run in parallel. Node availability (pc82, pc91, pc99,
pc75, ms0611) and the case data directories on them are **not checked yet**; that is step 3's pre-check.

## What this changes in the paper's claim

The desk check says the honest sentence is narrower than §8 ¶1 now reads:

- **Holds:** tightening the limit that a case bypasses never closes it (all five cases), and tightening one
  per-connection limit in a convergence case only raises the trigger cost (C1).
- **Does not hold as "nothing helps":** two cases can be closed by a *different* setting: B10's burst arm by shuffle
  concurrency limits, B16 by an off-by-default index-size check. Both cost normal operation or are off by default; the
  paper should say so rather than claim every variant survives tightening.
- Side findings worth a phrase: HBase B3 can be stopped at the shipped heap by `hbase.netty.worker.count ≤ 4`, an
  undocumented thread count, not a capacity limit, useless at heaps ≤ 5 GiB; in C1, sizing `ipc.server.max.connections`
  so that connections × frame limit fits the heap is summing two limits against the heap (our convergence point), and
  it turns the OOM into connection exhaustion.
- B10's default-heap endpoint is a caught OOM with memory pinned past the application's end; the NodeManager exited
  only at 4 and 8 GiB heaps. Its row in the paper must not say "kills the NodeManager at the shipped heap".

## Draft wording, fixed before the runs (owner to finalize)

**If the predictions hold** (§8 ¶1, replacing the "Retuning one limit …" sentence; ≈ +25 words):

> Retuning does not close these defects. With the limit a defect bypasses tightened tenfold, all five cases we re-ran
> still exhausted memory at the shipped heap; in the convergence case, a tenfold tighter frame limit only raised the
> connections needed about tenfold. Two cases could be closed by other settings, a cap on shuffle concurrency and an
> index-size check that is off by default, at a cost to ordinary requests (§X).

**If a prediction fails** (per case): the case is reported as "closed by tightening <limit>" in the E1 table, removed
from the sentence's count ("N of five"), and if a bypassed limit itself closes a case, §8 ¶1 drops "does not close"
for bypass and says "closed k of five" instead. No run is repeated to change an outcome.

## Proposed plan (steps 2–4, after the owner's go)

1. **Design and freeze**, per case, in `experiments/OOM-exp/tightened-limit/<case>/` (as A17: `DESIGN.md` →
   `DESIGN.FROZEN.md` with hash). Arms: **T** (tightened config, the confirmed trigger, ≥ 3 runs), **T+** only where
   the prediction needs a larger trigger (C1 connections, B16 bounds and concurrency), **C** (tightened config, normal
   workload, no OOM expected; it also shows whether tightening refuses ordinary requests). Harness changes listed in
   each desk report (property hooks; C1 `summarize.py` array size; B10 `Fetch.java` cap parameter and 429 retry; B16
   new load tables).
2. **Runs**, one fresh agent per case; run data on the node's `/mydata/`, nothing left running; agents never edit the
   repository.
3. **Results**: `RESULTS.md` per case, one E1 table, §8 wording as fixed above, TODO and `experiments/FLOWCHART.md` in
   the same commit. Deadline 2026-12-31 (A11's cut-off).

## Owner decisions needed

1. Run all five, or only the three clean ones (B3, B13, C1, ≈ 2.5 h)? The AI recommends all five: B10 and B16 make the
   claim honest ("closed by other settings, at a cost") and pre-empt a reviewer who finds those settings.
2. Tightening rule: max(1/10 default, documented minimum), 64 MiB for off-by-default byte limits — confirm.
3. Where E1 lives in the task list: a sub-item of A11's default-heap runs, or its own item.
4. The draft wording above.
