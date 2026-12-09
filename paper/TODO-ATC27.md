# TODO — ATC '27 投稿冲刺 / ATC '27 submission push

*创建于 2026-12-08（Jingsong 与 AI 协调会话），原名根目录 `TODO-12-8-2026.md`，2026-12-08 移到这里。*
*Created 2026-12-08 (Jingsong with the AI coordinator session) as `TODO-12-8-2026.md` in the repo root; moved here on 2026-12-08.*

- **目标 / Goal：** ATC '27，截稿 **2027-01-19**。先把 HBase 和结果可信度补到可以投稿。
  ATC '27, deadline **2027-01-19**. First bring HBase and the credibility of the results up to a submittable level.
- **进度更新于 / Progress as of：** 2026-12-09

**图例 / Legend：** ✅ 完成 done · 🔄 进行中 in progress · ⏸ 等前置项 waiting on another item · ⬜ 未开始 not started · ⏭ 推迟到截稿后 deferred past the deadline · ➖ 已并入他项 merged into another item

## 进度总览 / Progress overview

| 部分 / Part | ✅ | 🔄 | ⏸ | ⬜ | ⏭ | ➖ | 共 / Total |
|---|---|---|---|---|---|---|---|
| 一、你做的 / Owner | 2 | 1 | 1 | 8 | 0 | 0 | 12 |
| 二、AI 做的 / AI | 3 | 2 | 2 | 6 | 1 | 2 | 16 |

## 如何更新本文件 / How to update this file

- 任何会话（owner 或 agent）完成、推进或阻塞了下面某一项，就在**同一个 commit** 里更新这里：改状态符号、勾掉子项、在该项的"进度"行加一条带日期的记录（附 commit 或文件路径），并刷新上面的总览表和"进度更新于"日期。
  Any session (owner or agent) that finishes, advances or blocks an item updates it here **in the same commit**: change the status mark, tick the sub-items, add one dated line to the item's "Progress" list (with the commit or file path), and refresh the overview table and the "as of" date.
- 只改自己那一项的几行，不重排、不改写别人的项，减少两人同时推送时的冲突；推送前 `git pull --rebase --autostash origin main`。
  Edit only the lines of your item; do not reorder or rewrite other items, so concurrent pushes rarely conflict. `git pull --rebase --autostash origin main` before pushing.
- 新任务加在对应部分的末尾，编号顺延（O13、A17 …），不改已有编号（其他文件按编号引用）。
  New tasks go at the end of their part with the next number (O13, A17, …); existing numbers never change, because other files cite them.

## 贯穿全程的规则 / Rules that hold throughout

- **严格 + 宽松两套数字 / Strict and lenient counts.**
  - 论文对每个计数同时报告严格数（冻结设计的字面结果）和宽松数（计入 call 里提议的修正）。回应 W6（作者兼裁定者），对应整改项 9。（2026-12-09 起宽松数不再以 owner 接受为前提。）
    For every count the paper reports the strict count (literal result of the frozen design) and the lenient count (with the correction each call proposes). Answers W6 (author as judge); remediation item 9. (From 2026-12-09 the lenient count no longer depends on an owner acceptance.)
  - 2026-12-08 裁定：43、44、46、50 的修正接受（43、44、46 宽松数为真阳性、严格数为弱真阳性；50 没改任何 band，两套都是真阳性）；42、45 按修正后的设计重跑（attempt 2）。
    Rulings of 2026-12-08: corrections for 43, 44, 46, 50 accepted (43, 44, 46: TP lenient, weak TP strict; 50 changed no band, TP in both); 42 and 45 re-run with the corrected design (attempt 2).
- **AI 不对外发任何东西 / The AI sends nothing outside.**
  - 上报、发帖、邮件、开 issue 都由你从自己的账号发；AI 只写草稿。API key 由你创建、自己保管，不发给 AI。
    You send every report, post, email and issue from your own accounts; the AI only drafts. You create and keep the API key; do not send it to the AI.
- **截稿前 Phase 1 只收尾、不扩张 / Before the deadline, phase 1 only closes out, it does not grow**（owner，2026-12-08）
  - 不开新的 stage-3 批次（Jingsong 的 Cassandra、Hadoop、HBase 队列都暂停；Yang 的 Hadoop 队列由 Yang 自己决定）。guided stage-3 agent 不再推进。
    No new stage-3 batches (Jingsong's Cassandra, Hadoop and HBase queues are paused; Yang's Hadoop queue is Yang's call). The guided stage-3 agent is not pushed further.
  - 三个系统的 Phase 1 都冻结（Cassandra、Hadoop 2026-12-08；HBase 2026-12-09，含正在跑的 58、59、62–65 及之后任何 HBase Phase 1 call）：不再跑 stage 4-R 重试，owner call 不再逐个裁定，论文按"严格 + 宽松"两套数字报告（严格 = 冻结设计的字面结果，宽松 = 计入 call 里提议的修正）。HBase 未跑的 orders 仍按 A1 在空闲节点上跑，同样适用本条。
    Phase 1 of all three systems is frozen (Cassandra and Hadoop 2026-12-08; HBase 2026-12-09, including the running orders 58, 59, 62–65 and any later HBase phase-1 call): no more stage 4-R retries and no owner call ruled one by one; the paper reports strict (literal result of the frozen design) and lenient (with the correction the call proposes) counts. HBase orders not yet run still run on free nodes per A1, under the same rule.
  - 例外：读数之后改了 band 或判定映射的 call（42、45 那类）由 HBase stage 4 会话单独标出（"读数后改设计"），owner 看一眼，论文里也单独列出。
    Exception: a call that changed a band or the verdict mapping after readings existed (the 42/45 kind) is flagged separately by the HBase stage-4 session ("design changed after readings"); the owner looks at each, and the paper lists them separately.
  - Phase 2 的 owner call 不适用本条，仍由 owner 逐个裁定。
    Phase-2 owner calls are outside this rule; the owner still rules each one.
  - 节点优先级：HBase Phase 2（A5）、W1/W2 补跑（A11、A7）优先于 HBase Phase 1 stage 4 的剩余 case（A1）。
    Node priority: HBase phase 2 (A5) and the W1/W2 runs (A11, A7) come before the remaining HBase phase-1 stage-4 cases (A1).
- **数字不抄进本文件 / No result numbers are copied into this file.** 本文件只记状态、日期、commit 和链接；数字以 `paper/results.py`、`experiments/FLOWCHART.md` §5.1 为准。
  This file records status, dates, commits and links only; numbers live in `paper/results.py` and `experiments/FLOWCHART.md` §5.1.

---

## 一、你做的部分（按顺序）/ Part 1 — What you do (in order)

- ⬜ **O1. 周四（12-10）和导师定上报方式 / Thursday (12-10): decide the reporting approach with the advisor**
  - 要定的五件事 / Five decisions:
    - [ ] 上不上报 / Whether to report at all.
    - [ ] 渠道：私下（security@ 或私有 JIRA）还是公开 JIRA / Channel: private (security@ or private JIRA) or public JIRA.
    - [ ] 双盲期间怎么报（匿名账号，或推迟到投稿后）/ How to report during double-blind review (an account that hides the authors, or wait until after submission).
    - [ ] 是否等披露期（embargo）/ Whether to wait out an embargo.
    - [ ] 第一批发哪几个 / Which reports go in the first wave.
  - 候选：`paper/upstream-report/README.md` 第一批 8 个（按触发条件、所需权限、JIRA 标签排序，已按根因去重）。定下来之前 AI 只准备材料，不写最终措辞。
    Candidates: the first wave of 8 in `paper/upstream-report/README.md` (ranked by trigger, privilege and JIRA label; deduplicated by root cause). Until decided, the AI prepares material only, no final wording.
  - 进度 / Progress: —

- ⏸ **O2. 审稿并从自己账号发出上报 / Review the reports and send them from your own account** — 等 O1、A3 / waits on O1, A3
  - 逐份检查 / Check each report:
    - [ ] 复现步骤能照做 / Reproduction steps can be followed as written.
    - [ ] 措辞准确、不夸大 / Wording accurate, not overstated.
    - [ ] 不泄露身份或无关信息 / No identity or unrelated information leaked.
  - [ ] 从你的账号发出，在 `paper/upstream-report/README.md` 跟踪表记下链接和日期 / Send from your account; record link and date in the tracking table of `paper/upstream-report/README.md`.
  - 开发者回复（确认、拒绝、"按设计如此"）是 W3 的证据，越早发越可能赶在截稿前收到。
    Developer replies (confirmed, rejected, "works as designed") are the W3 evidence; the earlier they go out, the likelier replies arrive before the deadline.
  - 进度 / Progress: —

- 🔄 **O3. 随时裁定 HBase stage 4 的 owner call / Rule on HBase stage-4 owner calls as they come** — 持续项 / ongoing until A1 ends
  - worker 读数后发现分析脚本或流程缺陷时，并排保留冻结结果和修正结果并提交 owner call；AI 汇总并给建议（接受或重跑受影响的层），你回复"接受"或"重跑"。每次裁定记进结果文件和 retry list，并进入严格/宽松两套数字。
    When a worker finds a script or procedure defect after a reading, it keeps frozen and corrected results side by side and files an owner call; the AI collects them with a suggestion (accept, or re-run the affected tier); you reply "accept" or "re-run". Each ruling goes into the results file and the retry list, and into the strict/lenient counts.
  - 进度 / Progress:
    - 2026-12-08：裁定 42–46、50（见上面"两条规则"）。/ Ruled on 42–46 and 50 (see the two rules above).
    - 2026-12-08 23:10：待裁定——54 的三项（客户端堆不足、尚无读数时的第二次冻结；unpooled 分配器 + NMT 仪器；priority-100 updateConfiguration），AI 建议全部接受（后两项在冻结前，严格与宽松数相同）。/ Waiting: order 54's three calls (second freeze after a client-heap defect with no reading; unpooled allocator + NMT instrument; priority-100 updateConfiguration); the AI suggests accepting all three (the last two were before the freeze, so strict = lenient).
    - 2026-12-09：规则改变——HBase Phase 1 的 owner call 不再逐个裁定，按严格 + 宽松两套数报告；本项只剩审看"读数后改了 band 或判定映射"的例外（见上面"贯穿全程的规则"）。/ Rule change: HBase phase-1 owner calls are no longer ruled one by one but reported as strict + lenient; this item now covers only reviewing the "band or verdict mapping changed after readings" exceptions (see the rules above).
    - 2026-12-08 23:25：已裁定——54 的三项和 56 的 A6（RegionServer 堆 2→8 GiB，读数后改，集群层全部重跑）全部接受；严格读见各结果文件的"Owner ruling"一节。/ Ruled: order 54's three calls and order 56's A6 (RS heap 2→8 GiB after first readings, whole cluster tier re-run) all accepted; strict readings in each results file's "Owner ruling" section.
    - 2026-12-09 例外（读数后改设计）/ Exception (design changed after readings): **58** `hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize` — A14 在集群层 attempt a 读数（冻结脚本判 Refuted）后，把冻结的平坦性规则（D'(S) ≥ ½ D'(5000)）限到 S = 20、200；该规则在 S = 1000 与设计自己的预测（0.499×）矛盾，差 0.09 %；band 未改，集群层整层重跑（attempt b，冻结脚本也判 Confirmed）。严格：弱真阳性；宽松：真阳性。/ A14, after cluster attempt a read Refuted under the frozen script, limited the frozen flatness rule (D'(S) ≥ ½ D'(5000)) to S = 20, 200; at S = 1000 the rule contradicted the design's own prediction (0.499×) and missed by 0.09 %; bands unchanged, the whole cluster tier re-ran (attempt b, Confirmed under the frozen script too). Strict: weak true positive; lenient: true positive.

- ✅ **O4. 批准 HBase phase 2 第一波 / Approve HBase phase 2, wave 1** — 2026-12-09 批准 / approved 2026-12-09
  - HBase 的 stage 5 在 stage 4 之前跑过（owner 2026-12-07），候选和 wave-1 前 10 名已在 `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` 里，不依赖 stage 4 结果。AI 为前 10 名列出触发方式和预计节点时间，你决定跑哪些。这决定论文里 HBase 有没有 OOM 级别结果（W8）。
    HBase stage 5 ran before stage 4 (owner 2026-12-07); the candidates and the wave-1 top 10 are in `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` and do not depend on stage-4 results. The AI lists each top-10 candidate's trigger and expected node time; you decide which run. This decides whether the paper has OOM-level HBase results (W8).
  - 进度 / Progress:
    - 2026-12-08：去掉对 A1 的依赖（整理排程）。/ Dependency on A1 removed (schedule review).
    - 2026-12-09：批准 triage 前 10 名 + OC-460（stage-4 o56 的线索）为第 11 名；最多 6 个同时跑、每节点一个、按排名补位；stage 4 不再开新 case，节点给 phase 2；由新开的专用会话执行。o48、o50、o51 的线索也加进候选（OC-461–463）。计划：`experiments/OOM-exp/hbase/wave1-plan.md`。/ Approved the triage top 10 + OC-460 (stage-4 o56 lead) as rank 11; up to 6 at once, one per node, refilled in rank order; stage 4 starts no new cases and its nodes go to phase 2; run by a new dedicated session. The o48, o50, o51 leads were added as candidates too (OC-461–463). Plan: `experiments/OOM-exp/hbase/wave1-plan.md`.

- ✅ **O5. 批准 Kerberos 环境搭建 / Approve the Kerberos setup**
  - W2 质疑没开安全认证时的结果。需在节点上搭 KDC、给 Hadoop/HBase 开 Kerberos，再重跑 C1、C5、U11、B32（见 A7）。会改节点系统软件和配置（krb5 包、principal、keytab）。
    W2 questions results without security. It needs a KDC, Kerberos for Hadoop/HBase, and re-runs of C1, C5, U11, B32 (see A7). It changes system software and configuration on the nodes (krb5 packages, principals, keytabs).
  - [x] 批准 / Approve
  - [x] 选定节点 / Choose the nodes
  - 进度 / Progress:
    - 2026-12-08：批准，按推荐方案：KDC 用 Hadoop 自带的 `MiniKdc`（普通用户进程，不装 krb5 包、不改 `/etc`），单节点，范围 C1 → B32 → C5（U11 不跑：它的 Kerberos 组只能确认"任意 principal"）。节点 `pc26`：原定 `pc75`，但开工时 A1 刚占用它；`pc26` 空闲、没有其他实验在用。/ Approved as recommended: KDC = Hadoop's own `MiniKdc` (an ordinary user process; no krb5 packages, no `/etc` changes), one node, scope C1 → B32 → C5 (U11 dropped: its Kerberos arm could only confirm "any principal"). Node `pc26`: `pc75` was planned, but A1 had just taken it; `pc26` was idle and used by no other experiment.

- ⬜ **O6. 领取 API 额度并创建 key（自己保管）/ Claim the API credit and create the key (keep it yourself)** — 可选；只有 A15 必须用，而 A15 已推迟到截稿后，所以截稿前纯属可选 / optional; only A15 requires it, and A15 is deferred past the deadline, so before the deadline it is purely optional
  - 主要作用是减轻订阅的 5 小时用量窗口压力，让测评和对照不和 A1 抢窗口。原则（pipeline review §6）：探索性的重活走订阅，范围明确、可脚本化的测评和对照走 API。必须走 API 的只有 A15；A8、A10、A12 可走 API 也可走订阅；A9 的瓶颈是节点时间，走订阅。
    Mainly relieves the subscription's 5-hour usage window, so evaluations and comparisons do not compete with A1. Rule (pipeline review §6): exploratory heavy work on the subscription; well-scoped, scriptable evaluations on the API. Only A15 requires the API; A8, A10 and A12 can use either; A9 is bound by node time and stays on the subscription.
  - [ ] 领取额度 / Claim the credit
  - [ ] 创建 key，放进节点环境变量或只有你能读的文件 / Create the key; put it in an environment variable or an owner-only file on the nodes
  - [ ] 告诉 AI 变量名或路径（不发 key 本身）/ Tell the AI the variable name or path (never the key)
  - 进度 / Progress: —

- ⬜ **O7. 和导师抽查约 10 个真阳性 / Spot-audit about 10 true positives with the advisor** — 整改项 7 / item 7
  - [ ] AI 随机抽约 10 个真阳性，每个一页摘要：声明、冻结预测、读数、判定 / The AI draws ~10 TPs at random, one page each: claim, frozen prediction, readings, verdict
  - [ ] 你和导师逐个复核，记下不同意之处 / You and the advisor check each verdict and note disagreements
  - 对 W6 最直接的人工证据；论文可写"两位作者独立复核 N 个，一致率 X"。
    The most direct human evidence against W6; the paper can say "two authors independently re-checked N cases, agreement X".
  - 进度 / Progress: —

- ⬜ **O8. 写相关工作 / Write the related work** — 整改项 11（W9）/ item 11 (W9)
  - [ ] AI 用论文检索给候选清单和每篇一句话摘要 / The AI gives a candidate list from a paper search, one line each
  - [ ] 你决定比较哪些、怎么定位并行文 / You decide what to compare, the positioning and the text
  - 进度 / Progress: —

- ⬜ **O9. 起草 Cassandra 那一半 / Draft the Cassandra half**
  - Cassandra 结果已齐（phase 1 和 phase 2）。你起草叙述和例子；数字从 `paper/results.py` 取，不手抄。
    Cassandra results are complete (phase 1 and 2). You draft the narrative and examples; numbers come from `paper/results.py`, not by hand.
  - 进度 / Progress: —

- ⬜ **O10. 全文写作和最终决定 / Writing the paper and the final calls**
  - [ ] 摘要和贡献点 / Abstract and contributions
  - [ ] 哪些结果进正文、哪些放附录 / Main text vs appendix
  - [ ] 是否按时投稿 / Whether to submit on time
  - AI 提供冻结的数字和图，并按 PAPER-PLAN 检查一致性（见 A14）。
    The AI provides frozen numbers and figures and checks consistency against PAPER-PLAN (see A14).
  - 进度 / Progress: —

- ⬜ **O11. 抽查局部召回参考集的边界项 / Spot-check the borderline items of the local recall reference set**
  - Cassandra memtable 的局部召回（`paper/recall-memtable/`）参考集有 11 个边界项，你的判定会改变分母和召回率。看那里的 README 逐项标"算 / 不算"。
    The Cassandra memtable local recall (`paper/recall-memtable/`) has 11 borderline items in its reference set; your calls change the denominator and the recall. Mark each "counts / does not count" per the README there.
  - 进度 / Progress: —

- ⬜ **O12. 2027-01-05 决定 HBase 在论文里的定位 / On 2027-01-05, decide HBase's role in the paper** — 整改项 12（W8）/ item 12 (W8)
  - 到那天 HBase Phase 2（A5）若还没有真阳性，就把 HBase 定位为可移植性证据（Phase 1 + 可移植性日志），不再追 OOM 结果；有的话照常写进主结果。
    If HBase phase 2 (A5) has no true positive by then, HBase is framed as portability evidence (phase 1 + the portability log) and no more OOM results are chased; otherwise it goes into the main results as planned.
  - [ ] 同时定：论文怎么报 Hadoop 缺失的 token 数（只能从 git 时间重建，见 A16）/ Also decide how the paper reports Hadoop's missing token figure (only reconstructable from git times, see A16)
  - 进度 / Progress: —

---

## 二、AI 做的部分（按顺序）/ Part 2 — What the AI does (in order)

- 🔄 **A1. 完成 HBase stage 4（42–112），含 42/45 的 attempt 2 / Finish HBase stage 4 (orders 42–112), including attempt 2 of 42 and 45**
  - 7 台节点（pc75、pc99、pc72、pc82、pc85、pc89、pc91）上最多 6 个 worker，一个节点一次一个 case。每个 case：
    Up to 6 workers on 7 nodes (pc75, pc99, pc72, pc82, pc85, pc89, pc91), one case per node at a time. Per case:
    - 冻结设计和分析脚本（先跑已知答案输入，再在真实小规模运行上端到端跑一遍）/ Freeze the design and analysis scripts (known-answer inputs, then an end-to-end real small run)
    - 单元层和集群层各一次 / Unit tier and cluster tier once each
    - 给出判定 / Give a verdict
  - 子项 / Sub-items:
    - [x] 1–41 入库（TP 32、弱 TP 3、TN 2、弱 TN 1、未定 3；814366b48）/ Orders 1–41 filed (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3; 814366b48)
    - [ ] 优先：wave-1 候选所在的 case 文件（OC-288、232、219、196、181、314、411、243、309、176 的来源；`phase1-oom-candidates.md`）/ First: the case files that hold the wave-1 candidates (sources of OC-288, 232, 219, 196, 181, 314, 411, 243, 309, 176; `phase1-oom-candidates.md`)
    - [ ] 其余 orders 排在 A5、A7、A11 之后用空闲节点跑；截稿前跑不完就停在已跑的样本上，论文按样本报告 / The rest run on free nodes after A5, A7 and A11; whatever is not run by the deadline stays unrun and the paper reports the sample
    - [x] 42 attempt 2：只重跑集群层（PC2 冻结在客户端的 CallQueueTooBigException 文本上；pc82）/ 42 attempt 2: cluster tier only (PC2 frozen on the client's CallQueueTooBigException text; pc82)
    - [x] 45 attempt 2：两层都重跑（单元层堆 + Netty 直接内存一起计；集群层按 epoch 选客户端那一行；pc85）/ 45 attempt 2: both tiers (unit tier counts heap + Netty direct memory; cluster tier picks the client line by epoch; pc85)
  - 每批结束：commit + push，更新 FLOWCHART 数字，汇总 owner call 给你（O3）。
    After each batch: commit and push, update the FLOWCHART numbers, and collect owner calls for you (O3).
  - 进度 / Progress:
    - 2026-12-08：1–41 入库；第二轮会话（≈17:55 起）在跑 42 起，42–50 已有读数，owner call 已裁定（见 O3），尚未入库。记录：`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md`。
      Orders 1–41 filed; the second session (from ≈17:55) is running 42 onward; 42–50 have readings and their owner calls are ruled (O3), not yet filed. Log: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md`.
    - 2026-12-08：排程调整——降到 A5、A7、A11 之后，wave-1 来源 case 优先；正在跑的会话按原顺序跑完当前批次，新顺序从下一个会话起生效。/ Re-prioritised: after A5, A7 and A11, wave-1 source cases first; the session now running finishes its batch in the old order, and the new order applies from the next session.
    - 2026-12-08 23:10：42–55、57、60 入库（全部 TP；43、44、46 按裁定，严格读为弱 TP）；42、45 attempt 2 均为 TP（42 只重跑集群层，45 两层），retry 第 9、10 行关闭；合计 57/112 已跑：TP 48、弱 TP 3、TN 2、弱 TN 1、未定 3。在跑 56、58、59、61–63（6 个 worker）。attempt 入库脚本 `jingsong/file-stage4-attempt.py`。/ Orders 42–55, 57, 60 filed (all TP; 43, 44, 46 by ruling, weak TP strictly); 42 and 45 attempt 2 both TP (42 cluster tier only, 45 both tiers), retry rows 9 and 10 closed; 57/112 run: TP 48, weak TP 3, TN 2, weak TN 1, undetermined 3. Running 56, 58, 59, 61–63 (6 workers). Attempt filing script `jingsong/file-stage4-attempt.py`.
    - 2026-12-08 23:25：owner 决定停止启动新 case，节点让给 HBase phase 2（A5）；在跑的 58、59、62–65 跑完入库，66–112 本会话不跑（之后在 A5、A7、A11 之后用空闲节点跑）。已跑 59/112（56、61 新入库，均为 TP；TP 50）。56 的发现是 phase 2 线索：2 GiB 堆的 RegionServer 被一次被接受的 96 MiB put 打到 OOM 退出。/ Owner stopped new cases; nodes go to HBase phase 2 (A5); 58, 59, 62–65 finish and are filed; 66–112 not run in this session (later, after A5, A7, A11). 59/112 run (56, 61 newly filed, both TP; TP 50). Lead for phase 2 from 56: one accepted 96 MiB put OOM-killed a 2 GiB-heap RegionServer.
    - 2026-12-09：按新规则入库 58（宽松 TP，严格弱 TP，"读数后改设计"例外，见 O3）；已跑 60/112（宽松 TP 51）。在跑 59、62–65，跑完直接入库，节点交 HBase phase 2 会话。/ Filed 58 under the new rule (lenient TP, strict weak TP; a "design changed after readings" exception, see O3); 60/112 run (lenient TP 51). 59, 62–65 running; filed when done, then their nodes go to the HBase phase-2 session.
    - 2026-12-09：59 入库（严格 = 宽松 = TP，无 call）；已跑 61/112（宽松 TP 52）；pc89 交 phase 2。/ Order 59 filed (strict = lenient = TP, no call); 61/112 run (lenient TP 52); pc89 handed to phase 2.
    - 2026-12-09：64 入库（真阴性，严格 = 宽松，无 call；边界情况：一次 C−2 字节的 put 让 RegionServer OOM 被杀，上游候选）；已跑 62/112；pc91 交 phase 2。/ Order 64 filed (true negative, strict = lenient, no call; edge case: one put of a C−2-byte cell OOM-killed the RegionServer, upstream candidate); 62/112 run; pc91 handed to phase 2.
    - 2026-12-09：65 入库（TP，严格 = 宽松，无 call；发现：堆调节器调低池上限后被移出的 chunk 仍存活，上游候选）；已跑 63/112（宽松 TP 53）；pc72 交 phase 2。/ Order 65 filed (TP, strict = lenient, no call; finding: lowering the pool limit via the heap tuner keeps the removed chunks alive, upstream candidate); 63/112 run (lenient TP 53); pc72 handed to phase 2.
    - 2026-12-09：63 入库（TP，严格 = 宽松，无 call；发现：默认 60 s chore 下空间配额超出 L 的 111 %）；已跑 64/112（宽松 TP 54）；pc82 交 phase 2。/ Order 63 filed (TP, strict = lenient, no call; finding: at the default 60 s chores the space quota overshoots by 111 % of L); 64/112 run (lenient TP 54); pc82 handed to phase 2.
    - 2026-12-09 00:50：62 入库（TP，严格 = 宽松；冻结前 instcheck 调整不算例外）。本会话结束：42–65 共 24 个 + 42、45 的 attempt 2，已跑 65/112（宽松 TP 55、弱 TP 3、TN 3、弱 TN 1、未定 3；例外 1 个：58）。所有节点已交 HBase phase 2；下一个 order 66（排在 A5、A7、A11 之后）。/ Order 62 filed (TP, strict = lenient; pre-freeze instcheck changes are not an exception). Session end: orders 42–65 (24) + attempt 2 of 42 and 45; 65/112 run (lenient TP 55, weak TP 3, TN 3, weak TN 1, undetermined 3; one exception: 58). All nodes handed to HBase phase 2; next order 66 (after A5, A7, A11).

- ✅ **A2. measure-lib：真实守护进程检查，并接入 worker 提示词 / measure-lib: real-daemon checks, then wire it into the worker prompt**
  - 共享 JVM 测量库（`experiments/measure-lib/`）：以后的 case 用同一套验证过的测量方法，减少"读数后发现仪器缺陷"。
    The shared JVM measurement library (`experiments/measure-lib/`): later cases use one validated measurement method, cutting "instrument defect found after the reading".
  - [x] 已知答案测试和 Hadoop NameNode 检查 / Known-answer tests and the Hadoop NameNode check (d10b0fe5c)
  - [x] 修 `ready`：除 localhost 外也试主机 FQDN（HBase 绑定主机地址）/ `ready` also tries the host FQDN (HBase binds the host address)
  - [x] 修 `jmx get`：MBean 未注册或正在重注册时重试 / `jmx get` retries an MBean that is not (re-)registered yet
  - [x] 修 `poll`：读不出的样本记 NA，不沿用旧值 / `poll` writes NA for an unreadable sample instead of keeping the old value
  - [x] `daemon_check_hbase.sh` 在 pc91 通过 / `daemon_check_hbase.sh` passes on pc91
  - [x] 接入 HBase stage-4 worker 提示词，FLOWCHART 改动日志加一行 / Wired into the HBase stage-4 worker prompt; FLOWCHART change-log line added
  - 进度 / Progress:
    - 2026-12-08：完成（fd84803f6）。/ Done (fd84803f6).

- ⏸ **A3. 起草第一批 8 份上报 / Draft the first wave of 8 reports** — 等 O1 / waits on O1
  - 按 O1 定的渠道和格式，每份含：受影响版本、配置项、最小复现（命令和预期输出）、观察到的内存或资源后果、建议的修复。
    In the channel and format decided in O1; each draft has: affected versions, the setting, a minimal reproduction (commands and expected output), the observed memory or resource consequence, a suggested fix.
  - [x] 候选清单和流程准备（`paper/upstream-report/README.md`、`candidates.py`；d10b0fe5c）/ Candidate list and procedure prepared (d10b0fe5c)
  - [ ] 8 份草稿放 `paper/upstream-report/drafts/`，交你审（O2）/ 8 drafts in `paper/upstream-report/drafts/` for your review (O2)
  - AI 不发送。/ The AI sends nothing.
  - 进度 / Progress: —

- ⬜ **A4. 读各项目的安全政策页 / Read each project's security-policy page** — 周四前 / before Thursday 12-10
  - [ ] Apache Hadoop
  - [ ] Apache HBase
  - [ ] Apache Cassandra
  - 每个项目：哪类问题算安全问题、是否要求私下报告、披露期多长。整理成一页供周四讨论，并据此定每份上报的渠道。
    Per project: which issues count as security issues, whether private reporting is required, how long the embargo is. One page for Thursday; use it to pick each report's channel.
  - 进度 / Progress:
    - 2026-12-08：`paper/upstream-report/README.md` §4 已写 ASF 的通用规则（私下报给项目或 ASF 安全团队），各项目页面还没逐个读。/ `paper/upstream-report/README.md` §4 has the general ASF rule (report privately to the project or ASF security team); the per-project pages are not read yet.

- ✅ **A5. HBase phase 2 第一波 / HBase phase 2, wave 1** — O4 已批准；节点优先；专用会话执行 / O4 approved; node priority; run by a dedicated session
  - 按 OOM-exp 流程 / Through the OOM-exp flow:
    - [x] 设计 / Design
    - [x] V1–V7 验证 / V1–V7 verification
    - [x] 3-a JIRA 查重 / 3-a JIRA check
    - [x] 3-b 客户端触发 / 3-b client trigger
  - 目标：HBase 也有"普通客户端可把服务器打到 OOM"一级的结果。已有线索：请求大小上限按连接计算（o48）；池化直接内存不受 fatal 水位限制（o50）；有界内存约 2 × 250 × 队列数 × 请求大小（o51）。
    Goal: HBase results at the level of "an ordinary client can drive the server to OOM". Leads: the request-size cap is per connection (o48); pooled direct memory is not bounded by the fatal watermark (o50); bounded memory ≈ 2 × 250 × queues × request size (o51).
  - [x] 准备：`experiments/OOM-exp/hbase/`（README、`node-requirements.md`、`wave1-plan.md`、空 `_INDEX.md` 和 retry list）；HBase git 历史 `~/jira-s3/hbase-history.git`（会话节点）；stage-4 线索入候选清单 OC-460–463 / Prepared: `experiments/OOM-exp/hbase/` (README, `node-requirements.md`, `wave1-plan.md`, empty `_INDEX.md` and retry list); HBase git history `~/jira-s3/hbase-history.git` (session node); stage-4 leads added as OC-460–463
  - 进度 / Progress:
    - 2026-12-09：准备完成；wave 1 = 11 个候选，估计约 60–100 节点小时、6 台节点上约 12–18 小时（stage 2）。等专用会话启动。/ Prepared; wave 1 = 11 candidates, about 60–100 node-hours, about 12–18 h of wall clock on 6 nodes (stage 2). Waiting for the dedicated session to start.
    - 2026-12-09：专用会话启动；11 个设计全部冻结（B1 OC-288、B2 OC-232、B3 OC-219、B4 OC-196、U5 OC-181、B6 OC-314、C7 OC-411、S8 OC-243、B9 OC-309、C10 OC-176、B11 OC-460，`experiments/OOM-exp/hbase/cases/`，commit 97e7ef09d 起）；B1（pc75）、U5（pc89）、B6（pc99）、B2（pc91）、S8（pc72）、B3（pc82）stage 2 在跑，B4、C7、B9、C10、B11 等节点。/ Dedicated session started; all 11 designs frozen (B1 OC-288, B2 OC-232, B3 OC-219, B4 OC-196, U5 OC-181, B6 OC-314, C7 OC-411, S8 OC-243, B9 OC-309, C10 OC-176, B11 OC-460, `experiments/OOM-exp/hbase/cases/`, from commit 97e7ef09d); stage 2 running for B1 (pc75), U5 (pc89), B6 (pc99), B2 (pc91), S8 (pc72), B3 (pc82); B4, C7, B9, C10 and B11 waiting for a node.
    - 2026-12-09：**第一个 HBase 真阳性 B1**（OC-288，bypass，`verified-OOM · deployment`）：一次普通客户端 Append（k 个同列 1 字节 delta，作用于约 10 MiB 的 cell）在 2 GiB 和出厂默认 30 GiB 堆上都 3/3 把 RegionServer 打到堆 OOM 并 `kill -9`；3-a/3-b 在跑；B4 在 pc85 开跑。/ **First HBase true positive, B1** (OC-288, bypass, `verified-OOM · deployment`): one stock-client Append of k equal-column one-byte deltas on a ≈ 10 MiB cell kills the RegionServer (heap OOM, `kill -9`) 3/3 at 2 GiB and 3/3 at the shipped default 30 GiB heap; 3-a/3-b running; B4 started on pc85.
    - 2026-12-09：**第二个 HBase 真阳性 B6**（OC-314，bypass，`verified-OOM · deployment`）：连接头不带 VersionInfo 就跳过 100 MiB multi 上限，一个约 24 KB 的 2,400 个 Get 的 multi 在 2 GiB 上 4/4、30 个 multi 在出厂默认 30 GiB 上 3/3 把 RegionServer 打到堆 OOM；3-a/3-b 在跑；C7 在 pc75 开跑。/ **Second HBase true positive, B6** (OC-314, bypass, `verified-OOM · deployment`): a connection header without VersionInfo skips the 100 MiB multi cap; one ≈ 24 KB multi of 2,400 Gets kills a 2 GiB RS 4/4, 30 multis the shipped default 30 GiB heap 3/3; 3-a/3-b running; C7 started on pc75.
    - 2026-12-09：B1 的 3-a / 3-b 完成：3-a `new`（只有相关 issue，最近的是 HBASE-13073 Not A Problem；master、branch-2 未改；无文档）；3-b alone · unauthenticated network client [table writer]（加固后只需 WRITE，不需 READ；RegionServer 被杀，其上所有 region 受影响）。新建 `experiments/OOM-exp/hbase/stage3-jira-check/`、`stage3b-client-trigger/` 的 README；`paper/results.py` 加入 HBase 级别名。B6 的 3-a / 3-b 在跑。/ B1 stage 3-a and 3-b done: 3-a `new` (related issues only, the closest HBASE-13073 Not A Problem; master and branch-2 unchanged; not documented); 3-b alone · unauthenticated network client [table writer] (secured: WRITE only, no READ; RegionServer killed with all its regions). Added the HBase stage-3 READMEs; `paper/results.py` knows the HBase level name. B6 stage 3 running.
    - 2026-12-09：B6 的 3-b 完成：alone · unauthenticated network client [table reader]（Kerberos 下 SASL 之后才解析连接头，VersionInfo 仍可省略，代码判断；asynchbase 的 multi-get 是无意触发的形式，未跑）。B6 的 3-a 在跑。/ B6 stage 3-b done: alone · unauthenticated network client [table reader] (under Kerberos the header is parsed after SASL and VersionInfo is still optional, by code; asynchbase multi-get is the careless form, not run). B6 stage 3-a running.
    - 2026-12-09：B6 的 3-a 完成：`known-fixed (incomplete)`——HBASE-14946（exact，修复 48e217a7db 在 2.6.7 中）有意只给报告版本 ≥ 1.2 的客户端加上限，而 VersionInfo 是客户端自报的可选字段；HBASE-17408 partial（只在官方客户端限行数）；只在 release notes 中有说明（stage 1 曾判为 `new`、无文档，已更正）。两个真阳性的 3-a / 3-b 均已完成。/ B6 stage 3-a done: `known-fixed (incomplete)`: HBASE-14946 (exact; fix 48e217a7db in 2.6.7) caps only clients that report version ≥ 1.2, by design, and VersionInfo is an optional, self-declared field; HBASE-17408 partial (a stock-client row limit); documented in the release notes only (corrects stage 1's `new`, undocumented). Both true positives now have 3-a and 3-b.
    - 2026-12-09：**第三个 HBase 真阳性 B3**（OC-219，bypass，`verified-OOM · deployment`）：连接头指定 `DefaultCodec` 压缩，约 2 MB 的请求 cell block（zlib 炸弹）在 Netty event loop 上被解压到 2 GiB + 1 MiB，而所有上限都按压缩后的字节计；2 GiB 堆一次请求 3/3、出厂默认 30 GiB 堆 32 个并发连接 3/3 杀死 RegionServer，HMaster 同样被杀；对照和干预各 0/3。B9 的 stage 2 在 pc99 启动；B3 的 3-a / 3-b 在跑。/ Third HBase true positive B3 (OC-219, bypass): a header naming `DefaultCodec` makes the event loop inflate a ≈ 2 MB request cell block (zlib bomb) to 2 GiB + 1 MiB while every cap charges compressed bytes; RS killed 3/3 by one request at 2 GiB and 3/3 by 32 concurrent connections at the shipped 30 GiB default, HMaster the same way; controls and intervention 0/3 each. B9 stage 2 started on pc99; B3 3-a/3-b running.
    - 2026-12-09：B3 的 3-b 完成：alone · unauthenticated network client [any authenticated principal, no grant]——解压发生在 event loop 上、分派之前，早于所有 AccessController / quota 检查；Kerberos 下要先完成 SASL（不是 pre-auth，代码判断）；RegionServer 和 HMaster 都可被杀。"无授权的已认证主体"低于 ruling 8 的级别列表，待 owner 决定。B3 的 3-a 在跑。/ B3 stage 3-b done: alone · unauthenticated network client [any authenticated principal, no grant]: inflation on the event loop before dispatch, ahead of every AccessController/quota check; SASL first under Kerberos (not pre-auth, by code); RS and HMaster both killable. The no-grant level is below ruling 8's list (owner call). B3 3-a running.
    - 2026-12-09：B3 的 3-a 完成：`new`——32 个查询，解压炸弹、解压后大小相关查询 0 命中；只有相关 issue（HBASE-15212、HBASE-14598、HBASE-26604 等）；所有分支未改；无文档，且 `RELEASENOTES.md:9244` 称上限"在分配任何资源前"拒绝请求，只对线上字节成立。三个真阳性的 3-a / 3-b 均已完成。/ B3 stage 3-a done: `new`: 32 queries, 0 hits for a decompression bomb or decompressed size; related only (HBASE-15212, HBASE-14598, HBASE-26604, …); all branch heads unchanged; not documented, and `RELEASENOTES.md:9244` says the cap rejects "before allocating any resources", true only for wire bytes. All three true positives now have 3-a and 3-b.
    - 2026-12-09：**第四个 HBase 真阳性 U5**（OC-181，unprotected configuration，`verified-OOM · deployment`）：客户端只发请求不读 socket，RegionServer 保留每个响应，每个约 155 B 的响应占住一整块 66,560 B 的缓冲区（Netty 只计约 252 B），watermark 出厂为 0（关闭）；2 GiB 堆 3/3、出厂默认 30 GiB 堆 3/3 杀死 RegionServer；设置 watermark（干预）0/3，HBASE-27947 的可选控制无效。C10 的 stage 2 在 pc82 启动；U5 的 3-a / 3-b 在跑。/ Fourth HBase true positive U5 (OC-181, unprotected configuration): a client that never reads its socket makes the RS keep every response, each ≈ 155-B response pinning a whole 66,560-B buffer (Netty counts ≈ 252 B), watermarks ship 0 (off); RS killed 3/3 at 2 GiB and 3/3 at the shipped 30 GiB default; watermarks set (intervention) 0/3, HBASE-27947's opt-in controls do nothing. C10 stage 2 started on pc82; U5 3-a/3-b running.
    - 2026-12-09：U5 的 3-b 完成：alone · unauthenticated network client [any authenticated principal, no grant：对承载 hbase:meta 的 RegionServer 发 meta 的 Get（所有用户都可读 meta）；其他 RegionServer 需 table reader]；SASL 之后才排队响应（不是 pre-auth）；无意触发只在多个客户端同时卡住时可能。U5 的 3-a 在跑。/ U5 stage 3-b done: alone · unauthenticated network client [any authenticated principal, no grant: Gets on hbase:meta against its RegionServer (everyone may READ meta); table reader elsewhere]; responses queued only after SASL (not pre-auth); careless form only in aggregate. U5 3-a running.
    - 2026-12-09：U5 的 3-a 完成：`known-fixed (incomplete)`——HBASE-27947（exact，可选修复 29ecfc50e2 在 2.6.7 中）watermark 出厂为 0，开启后按 Netty 待发字节（每个响应约 253 B）而不是实际占用（约 67.7 kB）计，且只按 channel；HBASE-20303 exact、仍 open，全局上限从未实现；HBASE-16165 partial；只在 release notes 中有说明。待 owner 决定是否改为 `known-open`。四个真阳性的 3-a / 3-b 均已完成。/ U5 stage 3-a done: `known-fixed (incomplete)`: HBASE-27947 (exact; opt-in fix 29ecfc50e2 in 2.6.7) ships its watermarks at 0 and, when on, counts Netty's pending bytes (≈ 253 B per response) rather than the ≈ 67.7 kB held, per channel only; HBASE-20303 exact and open (global limit never built); HBASE-16165 partial; release notes only. Owner call: `known-open` instead. All four true positives now have 3-a and 3-b.
    - 2026-12-09：**第五个 HBase 真阳性 B2**（OC-232，bypass，`verified-OOM · deployment`，堆边界低于出厂默认）：一次伪造的约 256 MiB `reportRSFatalError` 在 HMaster 堆上被复制约 8 次（分配 13 N），而调用队列只按 N 计；2 GiB 堆 3/3 被杀；堆边界 3 GiB（单连接）/ 6 GiB（四连接，8 GiB 1/5）；出厂默认 30 GiB 两种负载都 0/3。B11 的 stage 2 在 pc89 启动，wave 1 全部开始；B2 的 3-a / 3-b 在跑。/ Fifth HBase true positive B2 (OC-232, bypass; heap boundary below the shipped default): one forged ≈ 256 MiB `reportRSFatalError` is copied ≈ 8× on the HMaster heap (13 N allocated) while the call queue charges N; HMaster killed 3/3 at 2 GiB; boundary 3 GiB (one connection) / 6 GiB (four; 8 GiB 1/5); the shipped 30 GiB default 0/3 with each load. B11 stage 2 started on pc89, all of wave 1 started; B2 3-a/3-b running.
    - 2026-12-09：B2 的 3-b 完成：given HMaster heap ≤ 6 GiB（单连接 ≤ 3 GiB）· unauthenticated network client [any authenticated principal, no grant]——masterregion 服务 ACL 出厂为 `*`，handler 不检查发送者或 server name，备用 master 同样可被杀；ruling 8 中"RegionServer principal，加固后排除"只在收紧 ACL 时成立（待 owner）；stage 2 攻击者用的是 daemon 用户，open-default 级别来自代码。B2 的 3-a 在跑。/ B2 stage 3-b done: given HMaster heap ≤ 6 GiB (≤ 3 GiB on one connection) · unauthenticated network client [any authenticated principal, no grant]: the masterregion service ACL ships `*`, the handler checks neither sender nor server name, backup masters too; ruling 8's "RegionServer principal, out once secured" holds only with a narrowed ACL (owner call); stage 2's attacker ran as the daemon user, so the open-default level is from code. B2 3-a running.
    - 2026-12-09：B2 的 3-a 完成：`new`——40 个查询，只有相关 issue（HBASE-19402 open：RegionServerStatusService RPC 不检查调用者；HBASE-4275、HBASE-18517、HBASE-30092）；所有分支未改；无文档。五个真阳性的 3-a / 3-b 均已完成。/ B2 stage 3-a done: `new`: 40 queries, related only (HBASE-19402 open: RegionServerStatusService RPCs do not check the caller; HBASE-4275, HBASE-18517, HBASE-30092); all branch heads unchanged; not documented. All five true positives now have 3-a and 3-b.
    - 2026-12-09：**第六个 HBase 真阳性 B9**（OC-309，bypass，`verified-OOM · deployment`，堆边界 4 GiB）：multi 上限触发后，其后每个 action 仍各自生成一对字符串化的 `MultiActionResultTooLarge`（每对 832 B）；一次普通客户端 250 万个 Get 的批量请求在 2 GiB 堆 3/3 杀死 RegionServer，4 GiB 1/1；8 GiB 和出厂默认 30 GiB 堆是 GC 服务丧失加 ZooKeeper 超时 abort（3/3），无 OOM。干预在去掉报告线程的请求渲染（B11 的 holder）后 0/3（修正 A1）。B9 的 3-a / 3-b 在跑。/ Sixth HBase true positive B9 (OC-309, bypass; heap boundary 4 GiB): after the multi cap trips, every further action still gets its own stringified `MultiActionResultTooLarge` pair (832 B each); one stock-client batch Get of 2.5 M actions kills a 2 GiB RS 3/3, 4 GiB 1/1; at 8 GiB and the shipped 30 GiB default, GC service loss and a ZooKeeper-expiry abort 3/3, no OOM. Intervention 0/3 once the report thread's request rendering (B11's holder) is patched out (amendment A1). B9 3-a/3-b running.
    - 2026-12-09：B9 的 3-b 完成：given RegionServer heap ≤ 4 GiB · unauthenticated network client [any authenticated principal, no grant（代码：指定不存在的 family 或无权读的 Get 通过计入的异常对触发上限）；实际运行用 table reader]；出厂 30 GiB 堆上无条件即可让 RegionServer 丧失服务（无 OOM）；普通客户端不拆分批量 Get，约 100 万 key 的批量在 ≤ 2–4 GiB 堆可无意触发。B9 的 3-a 在跑。/ B9 stage 3-b done: given RegionServer heap ≤ 4 GiB · unauthenticated network client [any authenticated principal, no grant (code: missing-family or denied Gets trip the cap through counted exception pairs); table reader as run]; at the shipped 30 GiB heap the RegionServer is lost alone, without OOM; the stock client does not split batch Gets, so a ≈ 1 M-key batch is a careless form at ≤ 2–4 GiB. B9 3-a running.
    - 2026-12-09：B9 的 3-a 完成：`known-open`——HBASE-17433（exact，2017 年起 open：multi 响应中每个 action 各带字符串化的异常，去重从未实现）；HBASE-19715（exact，Cannot Reproduce：拒绝分支每个 action 重建一对，缓存修复从未提交）；HBASE-17387/17445/17408 partial（已在 2.6.7，未覆盖触发上限后的部分）；所有分支未改；只有 release notes 的泛泛警告。六个真阳性的 3-a / 3-b 均已完成。/ B9 stage 3-a done: `known-open`: HBASE-17433 (exact, open since 2017: per-action stringified exceptions in multi responses, dedup never built); HBASE-19715 (exact, Cannot Reproduce: the refusal branch rebuilds a pair per action, the cache fix never committed); HBASE-17387/17445/17408 partial (in 2.6.7, not covering the post-trip pairs); all branch heads unchanged; release notes only, generic. All six true positives now have 3-a and 3-b.
    - 2026-12-09：**第七个 HBase 真阳性 C7**（OC-411，convergence，`verified-OOM · deployment`）：`hbase.table.max.rowsize`（1 GiB）按每次调用检查、从不跨调用累加，每个整行 Get 持有约 2 倍行大小；2 个并发的普通客户端 Get（合法的约 1 GiB 行）在 2 GiB 堆 3/3、30 个在出厂默认 30 GiB 堆 3/3 杀死 RegionServer（边界 17–20）；对照和干预（上限降到 256 MiB）0/12。无意触发（careless）。C7 的 3-a / 3-b 在跑。/ Seventh HBase true positive C7 (OC-411, convergence): `hbase.table.max.rowsize` (1 GiB) is checked per call and never summed, each whole-row Get holds ≈ 2 × the row; 2 concurrent stock-client Gets of legal ≈ 1 GiB rows kill a 2 GiB RS 3/3 and 30 kill the shipped 30 GiB default 3/3 (boundary 17–20); controls and the 256 MiB-cap intervention 0/12. Careless client. C7 3-a/3-b running.
    - 2026-12-09：C7 的 3-b 完成：alone · unauthenticated network client [table writer + reader（一张表的读写权，或 table creator）；table reader 需有可读的近上限行]；并发数是攻击者自选的量而非条件；无授权者在读之前被拒（代码）；宽行应用并发整行读取即可无意触发，客户端 60 s 重发会放大。stage 2 以 daemon 用户运行，open-default 级别来自代码。C7 的 3-a 在跑。/ C7 stage 3-b done: alone · unauthenticated network client [table writer + reader (RW on one table, or a table creator); table reader given near-cap rows it may read]; the concurrency is attacker-chosen volume, not a condition; no grant is denied before the read (code); careless form plausible (wide-row readers; the client's 60-s re-send amplifies). Stage 2 ran as the daemon user, so the open-default level is from code. C7 3-a running.
    - 2026-12-09：C7 的 3-a 完成：`known-wontfix / by design`——HBASE-26122（exact，Won't Fix）：可选的 Get 大小上限提交后次日即被回退，以"改用 hbase.table.max.rowsize"关闭，而该上限出厂仍是 1 GiB；HBASE-10925/15414/12930/6747 partial；所有分支未改；只在参考手册中有泛泛说明。`paper/results.py` 加入 playbook 已有的 `known-wontfix / by design` 和 `regression` 标签。七个真阳性的 3-a / 3-b 均已完成。/ C7 stage 3-a done: `known-wontfix / by design`: HBASE-26122 (exact, Won't Fix): an opt-in Get size limit was committed and reverted the next day, closed "to utilize hbase.table.max.rowsize instead", which still ships at 1 GiB; HBASE-10925/15414/12930/6747 partial; all branch heads unchanged; documented generically in the reference guide only. `paper/results.py` now knows the playbook's `known-wontfix / by design` and `regression` labels. All seven true positives now have 3-a and 3-b.
    - 2026-12-09：C10（OC-176）判为 **retry**（`verified-gap · deployment`）：停住的 256 MiB 半帧把 Netty 直接内存填满，2 GiB 和出厂 30 GiB 堆都 3/3 抛出并捕获 `OutOfDirectMemoryError`，RegionServer 仍在；但另一个用户的操作在所有保持阶段都 ≥ 94 % 成功，ruling 1 的终点 0/6。已写入 `experiments/OOM-exp/hbase/phase2-retry-list.md`（第一行）；stage 1 的 JIRA JSON 移入 case 文件夹 `jira/`。/ C10 (OC-176) **retry** (`verified-gap · deployment`): stalled 256 MiB partial frames fill Netty's direct memory; caught `OutOfDirectMemoryError` 3/3 at 2 GiB and at the shipped 30 GiB with the RS up, but another user stays ≥ 94 % successful in every hold, ruling-1 endpoint 0/6. First row of the HBase retry list; stage-1 JIRA JSON moved into the case folder's `jira/`.
    - 2026-12-09：**第八个 HBase 真阳性 S8**（OC-243，combo，`verified-OOM · deployment`）：每个被写入的 store 占住一块不计入的 2 MiB MSLAB chunk，而 memstore 计数只算 cell，所以全局上限从不触发 flush；每个 store 一次 50 B 的 Put，约 965 个 store 在 2 GiB 堆 3/3、约 15,076 个（6,100 region × 3 family）在出厂默认 30 GiB 堆 3/3 杀死 RegionServer；关 MSLAB 或给 chunk 计数的补丁可阻止。无意触发（careless）。S8 的 3-a / 3-b 在跑。/ Eighth HBase true positive S8 (OC-243, combo): each written store pins an uncharged 2 MiB MSLAB chunk while the memstore counter charges only the cell, so no flush ever triggers; one 50-B Put per store kills a 2 GiB RS at ≈ 965 stores 3/3 and the shipped 30 GiB default at ≈ 15,076 stores (6,100 regions × 3 families) 3/3; MSLAB off or a charge-the-chunk patch stops it. Careless client. S8 3-a/3-b running.
    - 2026-12-09：S8 的 3-b 完成：alone · unauthenticated network client [table creator；table writer 需已有布局]——建表者自定 region × family 数，默认配置下没有任何上限；新表 region 轮转分配，一次写入可同时打掉所有 RegionServer；无授权者在 prePut 被拒（代码）；无意触发对应 HBASE-21436 的现场报告。S8 的 3-a 在跑。/ S8 stage 3-b done: alone · unauthenticated network client [table creator; table writer given an existing layout]: the creator picks regions × families, capped by nothing at defaults; round-robin placement lets one write pass take down every RegionServer; no grant is denied in prePut (code); careless form matches HBASE-21436's field report. S8 3-a running.
    - 2026-12-09：S8 的 3-a 完成：`known-wontfix / by design`——HBASE-21436（exact）在 2022 年清理旧 issue 时以 Incomplete 关闭，未修复；HBASE-3680（Won't Fix）、HBASE-7092（Invalid）、HBASE-19959（open）、HBASE-16194 partial；所有分支未改；参考手册 `performance.mdx:83` 明确警告"数千个 region × MSLAB 极端情况下会 OOME"。八个真阳性的 3-a / 3-b 均已完成。/ S8 stage 3-a done: `known-wontfix / by design`: HBASE-21436 (exact) closed Incomplete unfixed in the 2022 stale sweep; HBASE-3680 (Won't Fix), HBASE-7092 (Invalid), HBASE-19959 (open), HBASE-16194 partial; all branch heads unchanged; the reference guide (`performance.mdx:83`) explicitly warns that thousands of regions × MSLAB can OOME. All eight true positives now have 3-a and 3-b.
    - 2026-12-09：**第九个 HBase 真阳性 B4**（OC-196，bypass，`verified-OOM · deployment`，RegionServer 堆边界在 16 GiB 以上、低于出厂默认）：RS/HMaster 在 Netty event loop 上解析请求的 protobuf param，空的重复 `QualifierValue` 每个 2 字节在堆上膨胀为 60 B（30×），而 1 GiB call-queue 上限在解析时完全看不到；一个未认证的 128 MB raw-RPC `Mutate` 在 2 GiB 时打死 RS 5/5、HMaster 3/3，RS 4 GiB、16 GiB 各 1/1；出厂默认 30 GiB 时 RS 只有服务中断没有 OOM（0/6），HMaster 退出 1/3；对照和干预（解析前按 32 × param 计费）0/3。3-a、3-b 在跑；B11 stage 2 仍在 pc89。/ Ninth HBase true positive B4 (parse-time 30× protobuf amplification; RS boundary above 16 GiB, below the default). `experiments/OOM-exp/hbase/cases/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes/`
    - 2026-12-09：B4 的 3-b 完成：given RS heap ≤ 16 GiB · unauthenticated network client [any authenticated principal, no grant]——param 在 event loop 上、派发之前解析，早于所有权限检查，不需要表、region 或合法请求；Kerberos 下不是认证前（先 SASL）；没有粗心客户端形式。出厂 30 GiB 时 RS 没有 OOM 但 6/6 被打掉（full GC 抖动后 ZooKeeper 过期或 YouAreDead 退出），HMaster 1/3 OOM 退出、其余 ZooKeeper 过期退出；已按日志更正索引 Result 和 case §4（判定不变）。/ B4 3-b done; shipped-heap outcome corrected from the run logs. `experiments/OOM-exp/hbase/stage3b-client-trigger/B4.md`
    - 2026-12-09：B4 的 3-a 完成：`known-fixed (incomplete)`，只有 partial——HBASE-5190（1 GiB call-queue 字节上限，修复在 2.6.7，按解析后的线上字节计费）、HBASE-3813（讨论过按解析后的 param 大小计费，只提交了调用数上限）、HBASE-11223（4 M 个小 Delete 的 batch 让 RS GC 崩溃，以重复关闭）；没有任何 issue 报告解析时约 30× 的膨胀或解析期间不计费；所有分支未改；未写入文档（参考手册 `important.mdx:38` 反而说该上限约束进行中的请求）。/ B4 3-a done. `experiments/OOM-exp/hbase/stage3-jira-check/B4.md`
    - 2026-12-09：**第十个 HBase 真阳性 B11**（OC-460，bypass，`verified-OOM · deployment`，默认堆上为 Mixed）：RS 心跳每 3 秒把每个运行中调用的 protobuf param 渲染成转义的 `TextFormat` 文本（二进制 Put 的 13.3×），1 GiB call-queue 上限从不计入；一次普通客户端 96 MiB put 在 2 GiB 上 3/3 打死 RS；出厂默认 30 GiB 堆在 memstore 和 block cache 达到出厂容量后，4 个并发 255 MiB put 3/3 打死 RS（无该负载时边界约 16 GiB，1/3）；对照和干预（只渲染类名）0/3。wave 1 的 stage 2 全部完成（10 真阳性、1 retry），勾选 V1–V7；B11 的 3-a、3-b 在跑。/ Tenth HBase true positive B11; wave-1 stage 2 complete. `experiments/OOM-exp/hbase/cases/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text/`
    - 2026-12-09：B11 的 3-b 完成：alone · unauthenticated network client [table writer；出厂堆上 table creator（自建预分区表即可搭出 Mixed 负载）；无授权者按代码也可，前提是堆 ≲ 5 GiB 或全局 memstore 阻塞写入——调用在 prePut 之前已是 RUNNING 并被渲染]；RS 被打掉，每台可重复；无意形式是 2 GiB 时一次普通 96 MiB 宽行 Put；web UI `/dump` 可按需触发渲染（仅记录）。/ B11 3-b done. `experiments/OOM-exp/hbase/stage3b-client-trigger/B11.md`
    - 2026-12-09：B11 的 3-a 完成：`known-open`——HBASE-30092（exact，Patch Available；PR #8489 只记录类名，2026-11-20 一次批准，11-23 有人反对去掉 UI 视图的 param，提议按大小截断，之后无进展；任何分支都未合入）；所有分支未改；未写入文档。**wave 1 完成**：11 个 case，10 个真阳性（bypass 7、convergence 1、combo 1、unprotected configuration 1），1 个 retry（C10）；3-a new 3、known 7；3-b alone 7、given a condition 3。owner calls 汇总交给 owner。/ B11 3-a done; wave 1 complete. `experiments/OOM-exp/hbase/stage3-jira-check/B11.md`
    - 2026-12-09：owner 对 wave 1 的 20 个 owner call 全部按建议裁定（"yes to all"）：ruling 9–12 写入 `node-requirements.md`（新增最低级别 any authenticated principal, no grant；默认堆以下的堆边界照算；B3、B4、B11 的 stage 2 在开放默认下算 confirmed；"documented" 的读法）；15 个重复候选关闭为 covered（OC-221 → B3；OC-369/382/384/388 → S8；OC-463 及 OC-137/144/148/153/162/167/180/189/206 → B4）；B11 的 wave-plan 措辞更正；stage-2/3 brief 更新；B1（pc75）和 B11（pc89）的 confirm run 已开始。全部裁定见 `experiments/OOM-exp/hbase/wave1-plan.md`「Owner rulings of 2026-12-09」。/ All wave-1 owner calls ruled; confirm runs for B1 and B11 started.
    - 2026-12-09：B1 的 confirm run 完成（pc75，AccessController + `simple`，无 KDC，2 GiB）：只有 W 的用户 Append 3/3 打死 RS（第一个 OOM 在 `reckonDeltasByStore`），只有 R 的用户 3/3 被拒、无 OOM；该用户读不到 owner 的 cell 也能触发。标签改为 alone · unauthenticated network client [table writer] (confirmed)。另更正 B1.md：默认的 `SecurityAuth.audit`（INFO）会记录每个连接的来源 IP 和用户。/ B1 confirm runs: table writer confirmed. `experiments/OOM-exp/hbase/stage3b-client-trigger/B1.md`
    - 2026-12-09：B11 的 confirm run 完成（pc89，AccessController + `simple`，无 KDC，2 GiB）：只有 W 的用户一次 96 MiB Put 3/3 打死 RS；**没有任何授权的用户**连续发 96 MiB 全零 Put，每个都在 prePut 被拒，但运行中已被心跳渲染，3/3 打死 RS（8–127 个 Put，8.6–37.6 s）。B11 标签记为 confirmed；无授权路径在出厂堆上（memstore 阻塞写入）仍只是代码推断。/ B11 confirm runs: table writer and no-grant both confirmed at 2 GiB. `experiments/OOM-exp/hbase/stage3b-client-trigger/B11.md`

- ➖ **A6. W1：用出厂默认堆重跑 / W1: re-run at the shipped default heap** — 整改项 2；已并入 A11 / item 2; merged into A11
  - 多数 Hadoop case 和部分 Cassandra case 已有出厂默认堆的读数，所以先从已有数据填 A11 的"默认堆下是否 OOM"列，只给缺读数的 case 补跑。内容见 A11。
    Most Hadoop cases and some Cassandra cases already have readings at the shipped default heap, so A11's "OOM at the default heap" column is filled from existing data first, with runs only for the cases that lack one. See A11.
  - 进度 / Progress:
    - 2026-12-08：并入 A11（排程整理）。/ Merged into A11 (schedule review).

- ✅ **A7. W2：开安全认证重跑 C1、C5、U11（B32 只补有 KDC 的一组）/ W2: re-run C1, C5 and U11 with security on (B32: only the arm with a KDC)** — 整改项 3 / item 3
  - [x] 在选定节点搭 KDC / Set up a KDC on the chosen nodes
  - [x] 给相关服务开 Kerberos（Hadoop 另开 SASL 和 block token）/ Enable Kerberos (plus SASL and block tokens for Hadoop)
  - [x] 重跑 C1、C5、U11，说明认证打开后触发条件是否仍成立（例如是否需要已认证用户）/ Re-run C1, C5, U11; report whether the trigger still holds with authentication on (e.g. needs an authenticated user) — U11 按 owner 2026-12-08 决定不跑 / U11 dropped by the owner on 2026-12-08
  - [x] B32：block token 和 SASL 下已 OOM（2026-12-08 的 B32-sec confirm run，无 KDC）；只补有 KDC 的一组 / B32 already OOMs with block tokens and SASL on (B32-sec confirm run of 2026-12-08, no KDC); only the arm with a KDC is added
  - [x] 找生产事故或用户报告作旁证 / Find production incidents or user reports as supporting evidence
  - 进度 / Progress:
    - 2026-12-08：范围缩小（B32 已部分覆盖）。/ Scope narrowed (B32 partly covered already).
    - 2026-12-09：`pc26` 上的 Kerberos kit（MiniKdc；Kerberos、授权、块令牌、SASL 传输保护、HTTPS；冒烟 5/5；`experiments/OOM-exp/hadoop/kerberos/`）。设计和分析脚本都在计数运行前冻结。**C1** 确认：无凭证、SASL 认证字节，K-T2G 3/3（k = 15，NameNode 退出），K-NONE 1/1 被拒。**B32**：SASL 第一步无凭证 OOM，严格 5/6（未确认），owner call 1（一次攻击者 OOM 没有栈，冻结脚本判 False）若接受则宽松 5/5 确认；DataNode 6/6 退出。**C5** 确认"任意用户名"：普通 principal alice K-ANY 3/3（k = 116），无凭证 K-NOCRED 1/1 在分配前被拒。见各 `stage3b-client-trigger/<case>.md` 的 "Kerberos arm" 节。/ Kerberos kit on `pc26` (MiniKdc; Kerberos, authorization, block tokens, SASL data-transfer protection, HTTPS; smoke 5/5; `experiments/OOM-exp/hadoop/kerberos/`). Designs and analysis scripts frozen before the counted runs. **C1** confirmed: no credential, SASL auth byte, K-T2G 3/3 (k = 15, NameNode exits), K-NONE 1/1 refused. **B32**: SASL step-1 OOM with no credential, strict 5/6 (not confirmed); owner call 1 (one attacker OOM printed without a stack, read as False by the frozen script) would make it 5/5 confirmed (lenient); DataNode exited 6/6. **C5** confirmed "any user name": ordinary principal alice K-ANY 3/3 (k = 116), no-credential K-NOCRED 1/1 refused before the allocation. See the "Kerberos arm" section of each `stage3b-client-trigger/<case>.md`.
    - 2026-12-09：owner 接受 B32 的 owner call 1：宽松 5/5 确认，严格仍为 5/6（两套都报告）；`_INDEX.md` 的 C1、C5、B32 3-b 格写入 Kerberos 结果；`pc26` 上的运行数据（25 GB）和 Hadoop 编译结果（7 GB）按 owner 要求删除。/ Owner accepted B32 owner call 1: lenient 5/5 confirmed, strict stays 5/6 (both reported); the C1, C5 and B32 stage-3-b cells of `_INDEX.md` carry the Kerberos results; `pc26` run data (25 GB) and Hadoop build (7 GB) deleted at the owner's request.
    - 2026-12-09：旁证检索完成（C1、C5、B32、U11 各一个新 agent，只读，查询只含技术词）。判定标准见 `experiments/OOM-exp/hadoop/stage3-jira-check/README.md` 末节（T1 计入；T1? 列出不计；T2 类别级单列不计，owner 交 AI 决定）。**C1** 有 T1 旁证，但都在单帧上限（HADOOP-9676）之前、都是单个超大声明长度，无 Kerberos 集群的报告；**C5、B32、U11** 在 T1 都没有旁证。B32：外来流量确实会打到 DataNode 传输端口（含一个 Kerberos + SASL 集群），但都在 `vintPrefixed` 之前的版本号或 SASL magic 检查处被拒，触发需要手工构造的报文头。U11：大诊断信息在生产中常见，但表现为 ZooKeeper 状态存储失败而非 RM 堆。见 `stage3-jira-check/<case>-incidents.md`。 / Corroboration search done (one fresh agent each for C1, C5, B32, U11; read only, queries with technical terms only). Criteria in the last section of `experiments/OOM-exp/hadoop/stage3-jira-check/README.md` (T1 counted; T1? listed, not counted; T2 class-level, listed separately and not counted, decided by the AI at the owner's request). **C1** has T1 corroboration, all from before the per-frame cap (HADOOP-9676) and each a single huge declared length, none from a Kerberos cluster; **C5, B32, U11** are not corroborated at T1. B32: foreign traffic does reach the DataNode transfer port (one cluster with Kerberos + SASL), but it is refused at the version or SASL magic check before `vintPrefixed`, so the trigger needs a hand-crafted header. U11: large diagnostics are common in production but surfaced as ZooKeeper state-store failures, not RM heap. See `stage3-jira-check/<case>-incidents.md`.

- ➖ **A8. 对 29 个"新"标签做盲复核 / Blind re-check of the 29 "new" labels** — 已并入 A10 / merged into A10
  - phase 2 里 29 个 case 标为 JIRA 上没有的新问题。新 agent 在看不到原标签时重新查 JIRA 和邮件列表，与原标签比对，报告一致率并列出不一致的 case。回应"新颖性是作者自己判的"。
    29 phase-2 cases are labelled new (not in JIRA). Fresh agents, blind to the labels, search JIRA and the mailing lists again; compare, report the agreement rate, list disagreements. Answers "novelty was judged by the authors".
  - 这是 A10"JIRA 匹配"那一维的子集，在 A10 里一次做完。/ A subset of A10's "JIRA match" dimension; done once inside A10.
  - 进度 / Progress:
    - 2026-12-08：并入 A10（排程整理）。/ Merged into A10 (schedule review).

- ⬜ **A9. 独立 agent 重跑（缩小版）/ Independent-agent re-runs (reduced)** — 订阅（瓶颈是节点时间）/ subscription (bound by node time)
  - V1–V7 已要求每个条件至少 3 次失败运行，运行层面的可重复性已有；这里补的是"换一个 agent 是否得出同一结论"。2–3 个代表 case，各由新 agent 从冻结设计重跑 1–2 次，报告判定是否一致、测量值的离散程度。
    V1–V7 already require ≥ 3 failing runs per condition, so run-level repeatability exists; this adds "does a different agent reach the same verdict". 2–3 representative cases, each re-run 1–2 times by a fresh agent from the frozen design; report verdict agreement and the spread of measured values.
  - 进度 / Progress:
    - 2026-12-08：从"每个 3–5 次"缩为上面的规模（排程整理）。/ Reduced from "3–5 times each" to the scale above (schedule review).

- ⬜ **A10. 双标注和一致率 / Dual labelling with an agreement rate** — 整改项 9；API 或订阅都行 / item 9; API or subscription
  - [ ] 两个独立会话各自给每个 case 标机制类别、客户端类型、JIRA 匹配 / Two independent sessions each label mechanism class, client type and JIRA match
  - [ ] JIRA 匹配那一维对 29 个"新"标签盲做（看不到原标签，重新查 JIRA 和邮件列表；原 A8）/ The JIRA dimension is done blind for the 29 "new" labels (no sight of the original label; JIRA and mailing lists searched again; was A8)
  - [ ] 算一致率（如 Cohen's κ），列出不一致的 case / Report agreement (e.g. Cohen's κ) and list disagreements
  - 与 O7、A9 合起来是对 W6 的系统性回应。严格字面结果的记录已是现行规则（见上面"贯穿全程的规则"），不在此重复。
    With O7 and A9, the systematic answer to W6. Recording the strict literal outcome is already a standing rule (see the rules above) and is not repeated here.
  - 进度 / Progress:
    - 2026-12-08：并入 A8；删去与现行规则重复的子项（排程整理）。/ A8 merged in; the sub-item that repeated a standing rule removed (schedule review).

- ⬜ **A11. 根因去重和三个新列 / Root-cause dedup and three new columns** — 整改项 5–6 / items 5–6
  - [ ] 结果表按根因合并变体（回应 W4）；正文报去重数，附录保留变体明细 / Merge variants by root cause (W4); main text reports the deduplicated count, appendix keeps the variants
  - [ ] 新列：触发代价 / New column: trigger cost
  - [ ] 新列：所需最低权限 / New column: lowest privilege needed
  - [ ] 新列：默认堆下是否 OOM——先从已有读数填，只给缺读数的关键 case 用各系统出厂默认堆（`experiments/measure-lib/systems.json`）补跑（原 A6）/ New column: OOM at the default heap — filled from existing readings first; only key cases without one are run at the shipped default heap (`experiments/measure-lib/systems.json`) (was A6)
  - [ ] 主表同时报告默认堆和 2 GiB；只在收紧预算下成立的 case 单独分组（W1）/ Main table reports both the default heap and 2 GiB; cases that hold only under a tightened budget grouped separately (W1)
  - 进度 / Progress:
    - 2026-12-08：并入 A6；补跑部分有节点优先权（排程整理）。/ A6 merged in; its runs have node priority (schedule review).

- ⬜ **A12. CodeQL 预处理消融的完整运行 / Full run of the CodeQL-preprocessing ablation** — 整改项 10；可走订阅，有 API 额度时可走 API / item 10; can run on the subscription, or on the API once O6 is done
  - [x] 消融设计冻结（`paper/ablation-codeql/DESIGN.md`；1de330cc0）/ Ablation design frozen (1de330cc0)
  - [x] 试点（`paper/ablation-codeql/pilot-2026-12-08.md`）/ Pilot run
  - [ ] 完整运行：约 95 个 agent、约 14.0M token，上限 17.5M（DESIGN D3）。走订阅时分两个用量窗口并避开 A1；走 API 时先提交一小批看余额，再放大 / Full run: ≈ 95 agents, ≈ 14.0 M tokens, cap 17.5 M (DESIGN D3). On the subscription: split over two usage windows, clear of A1; on the API: a small batch first, watch the balance, then scale up
  - [ ] 论文把 CodeQL 改写成"提供可枚举的搜索空间"，如实报告消融结果（试点显示子系统规模上"省 token"不一定成立）/ Paper reframes CodeQL as "an enumerable search space" and reports the ablation honestly (the pilot suggests "saves tokens" may not hold at subsystem scale)
  - 进度 / Progress:
    - 2026-12-08：试点完成。/ Pilot done.
    - 2026-12-08：改为不依赖 O6（pipeline review §6：不动冻结设计时可留在订阅上）。/ No longer waits on O6 (pipeline review §6: it can stay on the subscription when the frozen design is unchanged).

- ⏸ **A13. CodeQL 重定位盲区：截稿前量化并写明，修复推迟 / CodeQL relocation blind spot: quantify and state it before the deadline, fix later** — 整改项 5、10；等 A12 / items 5 and 10; waits on A12
  - CodeQL 看不到重定位（shaded）的库调用，例如 Hadoop、HBase 里重定位的 Guava 缓存上限和 Netty；试点因此漏了 3 项。放在消融之后，以免改动冻结的消融设计。
    CodeQL cannot see relocated (shaded) library calls, e.g. relocated Guava cache limits and Netty in Hadoop and HBase; the pilot missed 3 items for this. Done after the ablation so its frozen design stays unchanged.
  - 截稿前 / Before the deadline:
    - [ ] 量化盲区：三个系统里有多少重定位（shaded）的库调用落在 CodeQL 看不到的地方 / Quantify it: how many relocated (shaded) library calls in the three systems CodeQL cannot see
    - [ ] 论文如实写出盲区 / State the blind spot in the paper
  - ⏭ 截稿后（新候选截稿前走不完 stage 3→Phase 2）/ After the deadline (new candidates could not get through stage 3 → phase 2 in time):
    - [ ] 修复并重跑 stage 1，报告新增候选数 / Fix it, re-run stage 1, report the new candidates
    - [ ] 加按子系统直接读源码作为第二个发现来源 / Add direct per-subsystem source reading as a second discovery source
  - 进度 / Progress:
    - 2026-12-08：修复和第二发现来源推迟到截稿后（排程整理）。/ Fix and second discovery source deferred past the deadline (schedule review).

- ⬜ **A14. 冻结数字和图 / Freeze the numbers and figures** — 从 2027-01-12 起 / from 2027-01-12
  - [ ] 所有数字只从 `paper/results.py` 生成（严格和宽松两套）/ Every number comes only from `paper/results.py` (strict and lenient)
  - [ ] 图由脚本生成并入库；数据变了就重新生成，不手改 / Figures produced by script and committed; regenerate on any data change, never edit by hand
  - [ ] 最后核对正文每个数字与表格、图一致 / Final check that every number in the text matches the tables and figures
  - 进度 / Progress: —

- ⏭ **A15. 粗判层 pilot / Coarse-judge layer pilot** — 推迟到截稿后（论文中至多写作 future work）；pipeline review 改动 4 + 5 前半（整改表第 13 项，W7）；必须走 API，等 O6 / deferred past the deadline (at most future work in the paper); review changes 4 + first half of 5 (remediation row 13, W7); API only, waits on O6
  - 在消融试点范围（165 个 unit）上，用 CodeQL 抽取检查所在方法和操作数声明的局部上下文，每个 unit 单次 API 调用输出结构化粗判（只排序不淘汰），顺带按"约束 × 方法"去重。约 $4。
    On the ablation pilot scope (165 units), extract each check's enclosing method and operand declarations with CodeQL; one API call per unit returns a structured coarse judgement (ranks, never drops), and units pointing at the same check are merged by "constraint × method". About $4.
  - [ ] 写上下文抽取查询和 prompt / Write the context-extraction query and the prompt
  - [ ] 在 pilot 范围上跑 / Run on the pilot scope
  - [ ] 看两件事：5 个可达检查是否都排在前面；送去深读的数量能从 24 降到多少 / Check: are all 5 reachable checks ranked near the top; how far the deep-read count drops from 24
  - 不改动冻结的消融设计（A12）；结果作为论文的改进方向或附加实验。/ Does not change the frozen ablation design (A12); reported as a pipeline improvement or an extra experiment.
  - 进度 / Progress:
    - 2026-12-08：推迟到截稿后（排程整理：截稿前 6 周不开发新的流水线层）。/ Deferred past the deadline (schedule review: no new pipeline layer six weeks before the deadline).

- 🔄 **A16. HBase 可移植性日志记到 Phase 2 结束 / Keep the HBase portability log through phase 2** — 持续项 / ongoing
  - `experiments/capacity-enforcement-exp/hbase/portability-log.md`（2026-12-07 起实时记录）：stage 4、stage 5 和 HBase Phase 2 每一步改了哪些 prompt/查询、用了多少天和 token。这是"方法可移植"的证据，事后无法重建（Hadoop 就缺 token 数）。为 O12 准备 Hadoop token 数的报告方式建议。
    `experiments/capacity-enforcement-exp/hbase/portability-log.md` (logged live since 2026-12-07): for stage 4, stage 5 and HBase phase 2, which prompts/queries changed and how many days and tokens each took. This is the evidence for the "portable method" claim and cannot be rebuilt afterwards (Hadoop lacks its token figure). Propose to O12 how to report Hadoop's token figure.
  - 进度 / Progress:
    - 2026-12-08：日志已覆盖 stage 1–5；stage 4 和 Phase 2 继续记。/ The log covers stages 1–5; stage 4 and phase 2 continue.
