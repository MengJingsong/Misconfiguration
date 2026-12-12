# Brief: one audit sheet for a human spot audit (O7)

## What this is for

The repository `/proj/misconfiguration-PG0/git-repos/Misconfiguration` holds a research project: an
AI-driven pipeline finds configurations of Cassandra, Hadoop and HBase where the documented memory
limits fail and a node runs out of memory. Each "phase-2" case has a case file in
`experiments/OOM-exp/<system>/cases/<stem>/<stem>.md` (sections: 1 Candidate, 2 Design solution
(stage 1, frozen before any run), 3 Runs (stage 2), 4 Conclusion), a row in
`experiments/OOM-exp/<system>/cases/_INDEX.md`, and raw material next to it (`harness/`, `logs/`,
sometimes `amendments.md`, `scripts/`, `jira/`). The rules a verdict must satisfy (V1–V7) are in
`experiments/OOM-exp/verification-protocol.md`.

Reviewers of the paper will object that the authors (through the AI) both ran the experiments and
judged them. To answer that, two humans (the PhD student and the advisor) re-check 10 randomly drawn
"true positive" verdicts by hand. You prepare the sheet for ONE of these cases. The humans read your
sheet instead of the 50–95 KB case file, then decide whether they agree with the verdict.

So the sheet must be **faithful and neutral**. It is evidence for the auditors, not advocacy:
- Report what the files say, with file path and line number for every quoted item, so a human can
  open the place and check it.
- Do not smooth over anything. If the design was changed after readings existed, if a prediction
  was missed, if a run was excluded, if the heap was smaller than the shipped default, if the case
  file and the raw logs disagree, say so plainly. Finding such a thing is a useful result.
- Do not give your own overall verdict on whether the case is a true positive. That is the humans'
  job. You may list concrete points they should look at.

## What to do

1. Read the case file in full, its `_INDEX.md` row, `amendments.md` if present, and the parts of
   `verification-protocol.md` you need (definition of true positive, V1–V7, deployment vs
   diagnostic, verified-OOM vs verified-gap).
2. Establish the order of events with git where you can: when section 2 (the frozen design) was
   committed and when the first results were committed
   (`git log --follow --format='%h %ad %s' --date=iso -- <case file>`; `git show <hash>:<path>` to
   look at an old version). State whether the predictions in today's file are the same as in the
   commit that froze them. If you cannot establish it, say "未能确认".
3. Check the key readings against the raw logs yourself: pick the 3–6 numbers the verdict rests on
   (e.g. the OutOfMemoryError lines, the predicted-vs-measured quantity, the number of failing runs,
   the control/intervention runs that did NOT fail) and find them in `logs/` (or the harness
   output). Mark each 已核对 (with the log path and line), 未找到, or 不一致 (give both values).
   Raw run data that lives only on an experiment node (`/mydata/...`) is not reachable; say so
   rather than guess.
4. Write the sheet to the output path given in your task. **Write nothing inside the repository**
   and change nothing there (read-only: no git commands that modify state). Do not contact any
   experiment node, start any process, or use the network.

## The sheet

Language: Chinese, plain and direct, for a systems researcher who has not read this case. Keep
identifiers, config names, code, and verbatim quotes in English. Explain any project label the first
time it appears (e.g. what "tier T", "condition B", "V3" mean here). Give numbers with units.
Length: about one page, 70–100 lines of markdown. Use exactly these sections:

```
# O7 抽查 <n>/10 — <System> <ID>：<一句话标题>

- 案例文件 / 索引行 / 机制类别 / 证据状态（OOM 或 gap；deployment 或 diagnostic）/ 3-a JIRA 标签 / 3-b 客户端触发级别
  （各一行，取自 _INDEX.md 该行，注明行号）

## 1. 声明
（3–6 句：哪个上限或哪个持有内存的结构；文档或代码承诺了什么；案例声称它怎样失效；
谁、用什么操作能触发；后果。给出关键代码位置。）

## 2. 冻结的设计和预测
（运行前冻结的内容：堆大小和关键配置（与出厂默认是否一致）、各个 condition/arm 是什么、
每个 condition 预测的结果、判定规则。预测原文逐字引用，带行号。
冻结时间与第一次读数时间（git）；之后有没有改过设计或判定规则，改了什么，在读数之前还是之后。）

## 3. 读数
（一张表：condition | 预测 | 实测 | 运行次数（失败/总数）| 日志位置 | 你的核对结果。
包括对照组和干预组（不应该 OOM 的那些）。）

## 4. 记录的判定
（案例文件的结论原文要点；它如何从冻结的判定规则推出；V1–V7 各条的状态；
严格判定与宽松判定是否不同（"strict"/"lenient"、"owner call"、"frozen vs corrected"）；
是否有被排除或重跑的运行。）

## 5. 复核时值得看的点
（最多 6 条，具体、中立，每条指向文件和行号。例如：堆是否小于出厂默认；触发负载是否现实；
预测与实测差多少；干预是否真的隔离了声明的机制；有没有读数后的改动；你核对时发现的不一致。
没有就写"没有发现"。）

## 6. 复核记录
| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
```

## Your final message

Reply with: the output path; a 3–5 line summary of the case; and a list of anything you could not
verify or found inconsistent (or "none"). No more than 15 lines.
