# Composability labels: summary (85 true-positive OOM cases)

Codebook: `../CODEBOOK.md` (sha256 checked OK before labelling). Labels: `labels.jsonl` (one object per case, in `cases.tsv` order). `composable` is computed from footprint, r_class and size_control by the codebook rule, not judged. Evidence is from the case files only (run tables, dumps/histograms, heap readings, mechanism, conclusion); intervention and fix rows are not used or cited (K4). Labelled 2026-12-17.

## 1. System x footprint

| System | R | C | T | X | Total |
|---|---|---|---|---|---|
| cassandra | 11 | 22 | 16 | 6 | 55 |
| hadoop | 8 | 8 | 2 | 1 | 19 |
| hbase | 1 | 5 | 4 | 1 | 11 |
| **all** | 20 | 35 | 22 | 8 | 85 |

r_class: cassandra low 35 / high 18 / unclear 2, hadoop low 11 / high 7 / unclear 1, hbase low 4 / high 6 / unclear 1. size_control: coarse 13, yes 72. shared_code = yes: H-C1/C1, H-U3/U3, H-U31/U31, H-U6/U6, HB-B11/B11, HB-B3/B3, HB-B4/B4, HB-U12/U12, HB-U5/U5 (all Cassandra cases are no).

## 2. Process x composable

`process` in `labels.jsonl` names the component (thread/holder); here it is grouped by the daemon tested.

| Process (daemon) | yes | single-only | unclear | Total |
|---|---|---|---|---|
| Cassandra node | 29 | 18 | 8 | 55 |
| HDFS NameNode | 5 | 5 | 0 | 10 |
| HDFS DataNode | 2 | 0 | 0 | 2 |
| YARN ResourceManager | 3 | 1 | 0 | 4 |
| YARN NodeManager | 1 | 1 | 1 | 3 |
| HBase RegionServer | 4 | 5 | 1 | 10 |
| HBase HMaster | 0 | 1 | 0 | 1 |
| **all** | 44 | 31 | 10 | 85 |

## 3. Composable cases per process

- **Cassandra node** (29): C-B10/B10 (C); C-B12/B12 (R); C-B13/B13 (C, direct); C-B23/B23 (C); C-B25/B25 (R); C-B26/B26 (R); C-B27/B27 (C); C-B28/B28 (C); C-B6/B6 (C); C-C2/C2 (C, direct); C-C4/C4 (R, native); C-C5/C5 (R, direct); C-C6/C6 (R); C-C7/C7 (C, direct); C-C9/C9 (C, direct); C-R1-V/R1-V (R, direct, native); C-R13/R13 (C); C-R20/R20 (C); C-R22/R22 (C); C-R24/R24 (C); C-S2/S2 (C); C-U14/U14 (R); C-U15/U15 (C); C-U17/U17 (C); C-U2/U2 (C, direct); C-U3/U3 (C); C-U7/U7 (C); C-U8/U8 (C); C-internode-forged-peer/B31 (R)
- **HDFS NameNode** (5): H-C1/C1 (C); H-C7/C7 (R); H-U31/U31 (R); H-U4/U4 (R); H-U6/U6 (C)
- **HDFS DataNode** (2): H-B32/B32 (C); H-C5/C5 (C)
- **YARN ResourceManager** (3): H-RM-launch-context/B33 (R); H-RM-launch-context/U12 (R); H-U11/U11 (R)
- **YARN NodeManager** (1): H-B8/B8 (R)
- **HBase RegionServer** (4): HB-B4/B4 (C); HB-B6/B6 (C); HB-S8/S8 (R); HB-U5/U5 (C)
- **HBase HMaster**: none

Not composable, for reference: single-only = C-B16/B16, C-B20/B20, C-B21/B21, C-B29/B29, C-C10/C10, C-R12/R12, C-R14/R14, C-R18/R18, C-R7/R7, C-S1/S1, C-U12/U12, C-U13/U13, C-U9/U9, C-internode-forged-peer/B30, C-internode-forged-peer/U18, C-unpaged-read-holder/B17, C-unpaged-read-holder/U10, C-unpaged-read-holder/U4, H-B13/B13, H-U2/U2, H-U3/U3, H-U34/U34, H-batched-listing/B30, H-batched-listing/S1, H-concat-blocks/B9, HB-B1/B1, HB-B11/B11, HB-B2/B2, HB-B3/B3, HB-B9/B9, HB-C7/C7; unclear = C-B15/B15, C-B19/B19, C-B8/B8, C-B9/B9, C-C1/C1, C-C8/C8, C-R21/R21, C-R23/R23, H-B10/B10, HB-U12/U12.

## 4. Hard cases and why

**Unclear (10).** No fixed hold could be shown, or the step is too coarse:
- **C-B15, C-B8, C-R23** (X): the holder exists only during commit-log replay at start-up, after a crash or restore plus a stall. It is not a load that can be held on a running node.
- **C-B19** (X, r unclear): two conditions with different shapes. The verified T2 is a one-shot allocation from a declared length; condition T is in-flight per connection.
- **C-B9** (C, direct, r unclear): the endpoint is a 2.3 s burst, so no steady hold was measured.
- **C-C1** (C, direct, coarse): one peer step is ~0.29 F at the 512 MiB direct budget, well above 0.1 F.
- **C-C8** (X): a sawtooth background index build (released at each segment flush) that needs the memtable and key cache with it.
- **C-R21** (R, coarse): the pinned size is set by scheduling (D x M x f), not by a direct knob. Steps are large.
- **H-B10** (X, coarse): two holders. The T arms allocate a 1-2 GiB array per fetch that becomes garbage. The W arms wrap the int counter, so ~2 GiB entries stay cached past the application. The entry size is pinned near 2 GiB by the wrap.
- **HB-U12** (X, r unclear): a heap copy of one complete ~2 GiB SASL frame (transient), against many stalled partial frames in direct memory (per connection). A growing frame needs ~2x during the 4 MiB-step regrowth.

**C/T boundary (K1 against per-request materialisation).** These were the hardest calls. My rule: T when the failure is a growth spike in one request or task (expandToFit or ArrayList doubling, one declared allocation). C (K1) when the bulk grows over seconds while in flight and ends in GC thrash.
- C by K1: C-R13, R20, R24, U17, U3, U7 (one IN-product UPDATE builds all rows), U8; H-B13; H-batched-listing B30 and S1; H-concat-blocks B9; HB-B4; HB-B9.
- Kept T: C-B20, B21, C10, B29, U9 (compaction index buffer), B17, U10, U4 (replica DataOutputBuffer page/partition serialization); HB-B1 (k merged copies in one Append).
- Several C/U3/U7/U8-style cases hold the bulk only while a single request runs. They come out composable because the hold is gradual and near peak, not because they persist.
- HB-B1 is the closest call. It grows over ~6 s within one Append, but nothing is kept, and the WAL copy roughly doubles it (807 MB after GC against a 1.66 GB peak).

**R or C, but r high (single-only despite holding).**
- **H-U2**: the per-handler audit builder is retained for the thread's life. But the third fat handler OOMs while growing, though three held builders would fill only ~1.2 of 2 GiB. Capacity moves in x2 steps on at most 10 handlers.
- **H-B13**: under K1 the listing is in flight (C), but the name join and the diagnostics copies (~2D) push the peak well above the listing. This agrees with AMENDMENT-A1 (r > 1.6). The retained-capacity T7S condition is a candidate only and was not used.
- **H-B30, H-S1, H-B9**: LocatedBlock lists are converted to protobuf trees while still referenced, so a call peaks at ~2.2x its built list.
- **HB-C7**: the row's HFile blocks are held, and the full cell block is built at the end while they are still referenced, so a Get peaks at ~2x its row.
- **HB-B9**: refusal pairs, plus the serialized response built while the pairs are live.
- **C-R12**: retained, but the drain render amplifies it.

**Other judgement calls.**
- **C-R18**: condition A is mixed (parked summaries R plus a merge T). Labelled T after the condition-B merge, which kills alone.
- **C-S1** (X, high): stacked combo of four holders.
- **H-B30/H-S1**: same holder. S1 adds the concat bypass.
- **HB-B6**: heap r taken as low. The full-size Netty write copy is direct, a separate domain.
- **HB-B11**: the render is transient (T). At the default heap it needed the Mixed stack.
- **shared_code**: yes only where the vulnerable code is a generic RPC/IPC server path used by several daemons: H-C1, U31, U6 (hadoop-common ipc.Server); HB-B3, B4, U5, U12, B11 (HBase RPC server and monitor); H-U3 (hadoop-common Credentials/Token.readFields, reached through the RM AMLauncher). H-B10 and H-B8 (ShuffleHandler IndexCache) are marked no: shuffle-only.
- **Composable only under operator or environment events**: C-B25, C-B26 (profileload); C-C4 (import); C-C7 (repair); C-C5 (hints_compression plus down nodes); C-B23, C-B6 (down or slow replicas); C-R22, C-U15 (stall sources). The derived label is still yes.

**Consistency check against AMENDMENT-A1 §3.** H-B8 (R, r low) and H-C1 (C, r low) come out composable. H-B13 comes out r high. All three match its notes.

## 5. Files

- `labels.jsonl`: the 85 labels.
- `tools/extract.py`: read-only case-file excerpt script.
- `tools/draft.jsonl`: working draft with the index and step_ok flags for the coarse cases. No coarse case had a step ≤ 0.1 F that also met R/C + low, so step_ok never changed a result.
- `tools/assemble.py`: applies the derivation rule.
