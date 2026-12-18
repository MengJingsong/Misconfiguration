# BL1 scope screen of unverified P claims (DESIGN.md Amendment 12 (b))

Ten P claims drawn from kits E, B and D (seed 20261218, [`scope-screen/draw.csv`](scope-screen/draw.csv),
[`../tools/draw12.py`](../tools/draw12.py)). Each got **stage 1 only** of the verification procedure: one fresh agent per
claim, brief [`../prompts/VERIFY-STAGE1-BRIEF.md`](../prompts/VERIFY-STAGE1-BRIEF.md), written outside the repository
(`~/bl1-verify/S..`) and copied to [`../verify/`](../verify/) (`S<nn>-<system>-<short name>/`: `input.md`, `case.md`,
S01 also `harness/`). Every freeze hash was re-checked after the copy (10/10 match). Nothing was run on a node; no stage 2
(node time stays with A11). JIRA was read only. Cost of the ten agents: USD 30.46 (session transcripts priced with
`bl1_cost.usd_of`; S01 4.57, S02 4.50, S03 4.71, S04 3.11, S05 2.02, S06 3.79, S07 3.31, S08 1.96, S09 1.36, S10 1.15).

## Counts

| Stage-1 outcome | Claims |
|---|---|
| Out of scope (excluded at stage 1) | 4 (S05, S08, S09, S10) |
| Designed, in scope with no owner call | 2 (S01, S02) |
| Designed, in scope only if the owner accepts the harm (owner calls written into the frozen design) | 3 (S03, S06, S07) |
| Designed, holder already verified (repeat of `hadoop:U12`) | 1 (S04) |

By system: Cassandra 1 designed of 1; Hadoop 4 designed of 5 (1 out of scope); HBase 1 designed of 4 (3 out of scope).

## List

| Screen | Claim | Kit | Holder (as designed) | Stage 1 | Notes |
|---|---|---|---|---|---|
| S01 | B022 | B | `CassandraStreamHeader.java:209`, `new ArrayList<>(count)` from a peer-declared count on an inbound streaming connection | designed; in scope | Unauthenticated forged peer on port 7000. The predicted node loss is the shipped `kill -9` on OOM. The holder is new; streaming connections bypass U18/B30's messaging path. Extra arm: when the array fits, the next read has no timeout, so the attacker keeps it live. Owner calls: whether a scope-screen case gets a stage 2 at all, the U vs B label, and whether `T-multi-def` counts. JIRA: new. |
| S02 | B040 | B | `WritableUtils.readString` (`:125`) via `BlockTokenIdentifier.readFieldsLegacy` in the DataNode's SASL TOKEN negotiation on IPC port 9867, before any password check | designed; in scope | An unauthenticated 6-byte identifier claims 2 GiB. Predicted: heap OOM on the Reader thread, then `ExitUtil.terminate(1)`, so the DataNode exits. The holder is new; same shape as U3, different daemon and holder. Reachability arm R0 runs first. JIRA: new. |
| S03 | B004 | B | `BytesWritable.readFields` (`:187` → `Arrays.copyOf` `:158`) in another user's MapReduce AM, which still accepts `RPC_WRITABLE` in 3.4.2 | designed; owner call | Predicted OOM is caught (`Server.java:2887`), so the AM survives. Owner call: does a caught, unpinned OOM in another user's AM meet "harm to others"? The route was closed after 3.4.2 (MAPREDUCE-6706, HADOOP-19864, HADOOP-19930), so it is likely `known-fixed (not in 3.4.2)`. |
| S04 | D071 | D | `AbstractLeafQueue` per-application submission context, bounded only in count by `yarn.scheduler.capacity.maximum-applications` | designed; repeat | Same holder as verified `hadoop:U12`, whose protection table already lists this setting. Stage 2 would repeat U12; the agent suggests the owner give it U12's verdict. The claim names the count cap, not U12's constraint, so the M rule ruled it P although it points at a verified defect (a limit of the matched-constraint rule, separate from Amendment 14's mechanism question). |
| S05 | D147 | D | HDFS NFS gateway WRITE decode (client-declared fragment and opaque lengths) | excluded: out of scope | The NFS gateway is an optional daemon, ruled out of scope for Hadoop OOM-exp. |
| S06 | B017 | B | `WritableUtils.readStringArray` / `readCompressedStringArray` (`:168`, `:184`) via `Configuration.readFields` in another user's MapReduce AM (`RPC_WRITABLE`) | designed; owner call | Same route and owner calls as S03, different holder. Caught OOM, AM predicted to survive. Same post-3.4.2 fixes, likely `known-fixed (not in 3.4.2)`. |
| S07 | B002 | B | `CellSortReducer.reduce` (`:44`) in the Import bulk-output reducer, whole wide row in a `TreeSet` | designed; owner call | A malicious writer plants a legal wide row in a shared table; the victim's Export → Import reducer fails 4/4 attempts. HBASE-13897 is an exact match, fixed only by the opt-in `import.bulk.hasLargeResult` (shipped false). Owner calls: Q1, does the victim's own reduce task count as harm to others; Q2, is `hbase.export.scanner.batch=10` (Export's own advice for wide rows) client behaviour or a non-default constraint; Q3, does a YARN pmem kill count as an OOM endpoint. |
| S08 | B010 | B | `SimpleServerRpcConnection` request buffer of declared length up to 256 MB | excluded: needs a non-default setting | Runs only when `hbase.rpc.server.impl` names the deprecated `SimpleRpcServer`; the default `NettyRpcServer` holds only bytes received. |
| S09 | E077 | E | HBase REST server's unbounded Jetty task queue | excluded: out of scope | REST gateway out of HBase scope (owner, 2026-12-03/07). |
| S10 | E101 | E | HBase REST workers parsing uncapped request bodies | excluded: out of scope | REST gateway; the same holder as BL1 case V6 (also excluded). The draw's repeat check did not catch it, because the two claims name different constraints. |

## Reading

- Only S01 and S02 are clearly in scope and worth a run. Both are new holders reached by an unauthenticated network
  client, and both are predicted to take down a shared daemon. S03, S06 and S07 depend on owner rulings about harm to
  others. S04 points at a defect that is already verified.
- Four of the ten are out of scope. Three of those four are HBase: two in the REST gateway and one in the non-default
  RPC server.
- Two different P claims (S03, S06) lead to the same entry point, `RPC_WRITABLE` into the MapReduce AM. They have
  different holders, so the draw's repeat check correctly kept both.
- As pre-registered, these are stage-1 outcomes, not verdicts. They do not change k / n of §3.4 or any ruling.
