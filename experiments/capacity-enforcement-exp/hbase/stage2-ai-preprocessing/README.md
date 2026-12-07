# Stage 2 — HBase (lexical banding)

HBase instance of stage 2. The method, bands and rules are in
[`../../stage2-ai-preprocessing/`](../../stage2-ai-preprocessing/README.md) (README, `playbook.md`); this file records
the HBase run. **Done 2026-12-07**, `if` corpus and extension in one run.

| File | What |
|---|---|
| [`bands.csv`](bands.csv) | **Every stage-1 unit with its band** — `uid, kind, band, reason, model, date, batch`. Stage 3's queue: read A, then B, C. |
| [`anchors.md`](anchors.md) | The 18 calibration anchors, each read against the source (2026-12-07). |

## Result

Every unit has exactly one band: 10,441 = 5,187 `if` units (4,861 narrowed rows incl. the 18 anchors + 326 distinct
helpers) + 5,254 extension units, checked against `make-stage2-batches.py`'s unit lists (none missing, none extra).

| Kind | A | B | C | D | Units |
|---|---|---|---|---|---|
| `row` (incl. 18 anchors) | 49 (31 + 18) | 83 | 202 | 4,527 | 4,861 |
| `helper` | 8 | 7 | 11 | 300 | 326 |
| **`if` corpus** | **57** | **90** | **213** | **4,827** | **5,187** |
| `enforcement` | 19 | 35 | 110 | 1,965 | 2,129 |
| `verdict` | 2 | 9 | 13 | 449 | 473 |
| `capacity-set` | 52 | 73 | 213 | 2,314 | 2,652 |
| **extension** | **73** | **117** | **336** | **4,728** | **5,254** |
| **Total** | **130** | **207** | **549** | **9,555** | **10,441** |

The `if` A rate without anchors (39 of 5,169, 0.75 %) is close to Hadoop's (0.7 %). Stage 3's queue is the 886 A–C units
([`../stage3-ai-deep-read/jingsong/queue.csv`](../stage3-ai-deep-read/jingsong/queue.csv)).

## Run

| | |
|---|---|
| Input | `make-stage2-batches.py codeql-queries/results/hbase <out> --system=hbase` (26 batches of 200 units, the last 169, + 18 anchors) and the same with `--extension` (27 batches, the last 54, + 24 anchors: the 18 `if` anchors and the 6 Cassandra extension anchors as text, as for Hadoop; HBase has no verified extension-form anchor yet) |
| Model | `claude-opus-5-5`, 6 fresh agents (9, 9, 8 `if` batches; 9, 9, 9 extension batches), at most 2 at a time; one shared brief (row text only, no source, every line judged by the agent, no scripted bands or reasons) |
| Date | 2026-12-07 |
| Anchor gate | **passed on all 53 batches** (`record-stage2-bands.py`, no exemption): all 18 `if` anchors A in every batch, all 24 in every extension batch |
| Anchors in bands.csv | written once, after the batches, as band A, model `source-read`, batch `anchors` |
| Cost | ≈ 1.16 M subagent tokens for banding (6 agents, 4–6 min each) + 0.23 M for the anchor source reads |

### Notes

- **Reasons are the agents' own.** Unlike Hadoop's first run (D reasons partly templated), the brief forbade scripted
  bands or reasons; the 53 verdict files have 68–189 distinct reasons each (of 78–224 lines, anchors included). Three agents banded the anchor block (the same
  rows in every batch) once and reused those verdicts in each of their batches; every non-anchor line was judged
  individually. As for Hadoop, the anchors were recognisable, so the gate shows self-consistency, not a blind test.
- **Two alignment slips were caught and fixed by the agents before filing** (`if` batch 11: two adjacent verdicts
  swapped; extension batch 17: one line missing). All 53 files were then checked mechanically: line counts equal the
  batch's, every line `A|B|C|D <reason>`, anchors at their positions all A.
- **Where readers disagree.** The agents flagged the same soft spots: flush and writer-rollover triggers (memstore
  flush size, WAL roll size, HFile block finish) went B or C, not A; call-queue length limits went A in the extension
  run (a configured queue limit is the README's "pool or queue limit" form) but B as `if` rows; concurrency, task and
  permit caps went C; constant format limits (`MAX_ROW_LENGTH`, tag and value length limits) went C.
