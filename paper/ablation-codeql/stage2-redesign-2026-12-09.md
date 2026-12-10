# Improving stage 2 (A15 brought forward?) — discussion of 2026-12-09

*Owner and AI, 2026-12-09. Nothing decided or run yet; decisions in §6. Linked from TODO A15 and A12.*

## 1. The premise, corrected

- Stage 2 today reads **only the CodeQL row text, no source**, 200 units per agent
  (`capacity-enforcement-exp/hadoop/stage2-ai-preprocessing/README.md`). It is already the cheapest step.
- Every condition of the ablation uses the same stage 3; they differ only in how candidates are produced:
  (a) CodeQL + banding, (b) b1 reads the source, (c) CodeQL without banding.
- In the pilot (`pilot-2026-12-08.md`) (b) was cheaper per item because nearly all cost is stage 3:
  - (a), completed, sends 24 A–C units of S-nfs3 to stage 3, at most 5 of them real checks. Row text alone does not
    stop false candidates such as offset arithmetic and equality comparisons.
  - CodeQL missed 3 items (relocated Guava cache bounds; a capacity passed as a constructor argument), so (a) ≤ 5/8,
    (b) 8/8.
  - Per stage-3 agent: (a) ≈ 5 agents per item found, (b) < 2.
  - (c) was not run in the pilot. The pilot's "tokens" are each agent's final context size, not consumption.

## 2. The direction (owner's proposal, AI agrees)

Let stage 2 see the code around the entry and replace bands by **predicted probability of success in several tiers**;
stage 3 unchanged. The aim is a higher hit rate of what goes to stage 3 (fewer stage-3 agents), not a cheaper stage 2.
This is TODO A15 (coarse-judge layer), deferred past the deadline on 2026-12-08; doing it brings A15 forward.

## 3. How

- **(a) is not replaced.** A12 gets an extra condition **(a2) = new stage 2 + unchanged stage 3**, recorded in
  `DESIGN.md` §12 as an amendment **before** the full run.
- **No tokens.** Measure **recall against the number of stage-3 agents** (top-k read → share of R found), comparing
  (a), (a2) and (b).
- **Retrospective check first (≈ 1.5–2 days, no nodes).** Run only the new stage 2 on units that already have an
  outcome; go on only if it ranks better than the current bands.

## 4. Context for the new stage 2 (by priority)

1. The enclosing method body (cut at the CodeQL location, with comments and Javadoc).
2. Definitions of the operands and constants (a CodeQL query resolves them).
3. The configuration key's default and description (`*-default.xml`, `cassandra.yaml`): often unit and purpose.
4. What happens when the check fails: throw, refuse, block, or log only.
5. The type of the bounded object: `byte[]`, `ByteBuffer`, a collection, …
6. File path and module: server, client, tools or test.
7. Optional: reachable from an RPC/REST entry; how tests use the key; other CodeQL units in the same method.

## 5. Cautions

- The context must not contain any existing stage-3 conclusion or stage-4 result, including those of neighbouring
  units in the same class; otherwise the check is inflated.
- A better stage 2 only re-orders units CodeQL found; it cannot recover CodeQL's misses (that is A13).
- The paper's results come from (a); (a2) can only be "an improvement and its first validation". Prepare the answer
  to "why not re-run everything with the improved version".
- It takes time from the A18 prototype and from writing.

### Added by the AI after the summary (2026-12-09)

- **The stage-4 sample is lopsided.** Hadoop's 66 stage-4 cases are 49 positive (TP 42 + weak TP 7), 11 negative
  (TN 10 + weak TN 1), FN 1, undetermined 5 (`experiments/FLOWCHART.md` §5.1); HBase's are almost all positive, and both
  come from band A. With ≈ 15 negatives a ranking score is weak, and the sample cannot show whether the new stage 2
  lifts real checks out of bands B–D.
- **Add the pilot scope as a second, cheaper test.** S-nfs3's **165 units across all bands**
  (`pilot/units-nfs3.csv`) already have a reference set R of 8 items from blind adjudication. Run the new stage 2 on
  the 165 units, map R's items to units (as `analyze.py` / §5.4 of the design do), and draw the recall-versus-k curve
  for the new ranking against the current bands. No stage-3 agent is needed. Limits: one scope, 8 items, and R is
  pooled; the 3 items CodeQL cannot see stay missing for both rankings.

## 6. For the owner to decide

1. Bring A15 forward and do the retrospective check (stage-4 units + the S-nfs3 ranking test)?
2. If it passes, add (a2) to the A12 full run?
3. What A12's cost dimension reports: recorded in O13.
