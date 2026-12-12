# C-U3: review of the frozen tool's output (2026-12-12)

- **Raw output:** `derive/run-F1/points/C-U3.raw.yaml`, sha256 `7c2bfc5a…`, recorded before this review.
- **Final rows:** `final/C-U3.final.yaml`.
- **Scoring against the reference rows:** 0 of 2 reference rows recalled.

## What the tool proposed (4 rows)

| Rank | Site | Decision | Why |
|---|---|---|---|
| 1 | `ByteBufferUtil.java:449` `new byte[length]` | dropped from D1; it is the THROWER row | This is exactly the THROWER site frozen in `DESIGN.md` §3.2 ("`ByteBufferUtil.read` ← `CollectionPathSerializer.deserialize`"). It charges only each path's `byte[]`, about ⅓ of the ≈ 150 B held per item [A7]. |
| 2 | `ArrayCell.java:35` | dropped | A static `EMPTY_SIZE` measurement made once, not a per-read allocation |
| 3 | `UnfilteredSerializer.java:587` | dropped | A small per-row input wrapper, not what the dump holds |
| 4 | `CollectionType.java:370` | dropped | Subsumed by the added `readComplexColumn` row, which charges the whole cell |

## Rows added in review (the §3.2 D1 rows)

1. **`UnfilteredSerializer.readComplexColumn` `:680-688`.** Per cell: `Cell.serializer.deserialize` →
   `builder.addCell`.
   - **Evidence needed:** the dump holder chain. The allowed Summary root-cause bullet already names the holder: "every
     read deserializes the whole collection into one row … ≈ 150 B per item: one `ArrayCell`, `CellPath`,
     `HeapByteBuffer` and `byte[]` per item".
   - **Why the tool missed it.** The frame is on the thrower chain, and the tool searched the right window: the method
     starts at `:662` and its 31-line window covers `:682-688`. It listed the frame under `frames_without_allocation`.
     The tool's allocation regex matches `new`, `allocate`, copies and collection adds. It does not match a `deserialize`
     call that allocates the cell's four objects inside a loop, or `builder.addCell`.
   - So this miss comes from the regex's limits, not from missing evidence.
2. **`ReadResponse.build` `:197-203`.** The replica's serialised copy of the same row (`DataOutputBuffer` growth).
   - **Evidence needed:** the mechanism analysis. The site is named only in the case's §2.1 (L98), which the allow-list
     does not read. Neither the thrower stack nor the dump points to it.
   - This is a fifth evidence category beyond the four in §3.1 step 8, and it is reported as such.

## What this means for the claims

- **C1 on C-U3 is weak.** The thrower frame and the dump evidence put the right method on the tool's frame list. Still,
  a person had to turn that into a charge point with the right size: a computed per-cell shell size rather than the
  thrower's `byte[]`. A second point needed the mechanism analysis.
- **Reporting.**
  - C-U3 is reported as "tool: thrower site only; D1 rows added in review".
  - The evidence for the two added rows is "dump holder chain" and "mechanism analysis (outside the allow-list)".
  - The C-U3 rows count in the raw-vs-final difference.
- **The D1 > THROWER comparison on C-U3 (§4.3, §5.2) is unaffected.** The two arms use the frozen §3.2 rows:
  THROWER = the tool's rank-1 row, D1 = the two added rows. The tool's miss is the reason that comparison is worth
  running: charging at the thrower undercounts the holder.
- **No tool change and no allow-list change** (E-D5). A regex that matches `deserialize` calls in loops would be
  fitted to this case after seeing its output.
