# TODO — ATC '27 投稿冲刺 / ATC '27 submission push

*创建于 2026-12-08（Jingsong 与 AI 协调会话），原名根目录 `TODO-12-8-2026.md`，2026-12-08 移到这里。*
*Created 2026-12-08 (Jingsong with the AI coordinator session) as `TODO-12-8-2026.md` in the repo root; moved here on 2026-12-08.*

- **目标 / Goal：** ATC '27，截稿 **2027-01-19**。先把 HBase 和结果可信度补到可以投稿。
  ATC '27, deadline **2027-01-19**. First bring HBase and the credibility of the results up to a submittable level.
- **进度更新于 / Progress as of：** 2026-12-17（进度细节自 2026-12-09 移到 [`TODO-ATC27-log.md`](TODO-ATC27-log.md) / progress details moved to the log on 2026-12-09）

## 从哪里看什么 / Where to look

本文件是进度的统一入口；其他文件只链接到下列来源，不再重抄进度或数字。
This file is the single entry point for progress; other files link to the sources below instead of restating progress or numbers.

| 想知道 / To find | 看这里 / Look here |
|---|---|
| 论文冲刺的整体进度 / Progress of the ATC push | 本文件；每项的历史在 [`TODO-ATC27-log.md`](TODO-ATC27-log.md) / this file; each item's history in the log |
| 结果数字（严格和宽松）/ Result numbers (strict and lenient) | [`paper/results.py`](results.py)（由各 `_INDEX.md` 生成，不手抄 / generated from the `_INDEX.md` files, never copied by hand）；严格 ≠ 宽松（人工改判定）/ strict ≠ lenient (human changes): [`paper/human-changes/human-changes.py`](human-changes/human-changes.py) |
| 流水线每一步的产出和还剩什么 / Each pipeline step: output and what is left | [`experiments/FLOWCHART.md`](../experiments/FLOWCHART.md) §5.1、§5.2 |
| 单个 case / A single case | `_INDEX.md` 和 case 文件：phase 1 在 `experiments/capacity-enforcement-exp/<system>/stage3-ai-deep-read/…`，phase 2 在 `experiments/OOM-exp/<system>/cases/` |
| 论文规划和叙述决定 / Paper plan and framing | [`paper/PAPER-PLAN.md`](PAPER-PLAN.md) |
| 新会话怎么开始 / How a new session starts | [`HANDOFF.md`](../HANDOFF.md)、`HANDOFF-<Name>.md`（操作说明，不是当前状态 / how-to, not current status） |

**图例 / Legend：** ✅ 完成 done · 🔄 进行中 in progress · ⏸ 等前置项 waiting on another item · ⬜ 未开始 not started · ⏭ 推迟到截稿后 deferred past the deadline · ➖ 已并入他项 merged into another item

## 进度总览 / Progress overview

| 部分 / Part | ✅ | 🔄 | ⏸ | ⬜ | ⏭ | ➖ | 共 / Total |
|---|---|---|---|---|---|---|---|
| 一、你做的 / Owner | 4 | 6 | 0 | 4 | 0 | 0 | 14 |
| 二、AI 做的 / AI | 7 | 6 | 1 | 4 | 1 | 2 | 21 |

## 如何更新本文件 / How to update this file

- 任何会话（owner 或 agent）完成、推进或阻塞了下面某一项，就在**同一个 commit** 里更新两处：
  Any session (owner or agent) that finishes, advances or blocks an item updates two places **in the same commit**:
  - 本文件：改状态符号、勾掉子项、把该项的"最新"行换成这一次的一句话（日期 + commit 或文件路径），并刷新上面的总览表和"进度更新于"日期。"最新"行最多两行，不写结果数字，细节写进日志。
    This file: change the status mark, tick the sub-items, replace the item's "Latest" line with one sentence on this step (date + commit or file path), and refresh the overview table and the "as of" date. The "Latest" line is at most two lines and carries no result numbers; details go to the log.
  - [`TODO-ATC27-log.md`](TODO-ATC27-log.md)：在该项一节末尾追加一条带日期的记录（附 commit 或文件路径），只追加不改旧记录；该项还没有一节就按编号顺序新建 `## <编号>`，并在本文件该项加"进度日志"链接。
    [`TODO-ATC27-log.md`](TODO-ATC27-log.md): append one dated entry (with the commit or file path) at the end of the item's section, append only; if the item has no section yet, add `## <number>` in number order and add the "Log" link under the item here.
- 只改自己那一项的几行，不重排、不改写别人的项，减少两人同时推送时的冲突；推送前 `git pull --rebase --autostash origin main`。
  Edit only the lines of your item; do not reorder or rewrite other items, so concurrent pushes rarely conflict. `git pull --rebase --autostash origin main` before pushing.
- 新任务加在对应部分的末尾，编号顺延（O13、A19 …），不改已有编号（其他文件按编号引用）。
  New tasks go at the end of their part with the next number (O13, A19, …); existing numbers never change, because other files cite them.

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

- ✅ **O1. 周四（12-10）和导师定上报方式 / Thursday (12-10): decide the reporting approach with the advisor**
  - 要定的五件事 / Five decisions:
    - [x] 上不上报：报，作为 OOM 问题（不是安全漏洞）；例外见下一项 / Whether to report at all: yes, as OOM issues (not security vulnerabilities); exception in the next line.
    - [x] 渠道：公开 JIRA；例外（owner 2026-12-10）：在项目自己的安全设置打开后、无凭证仍成立的 5 个（Cassandra B9、B13、B19；Hadoop C1、B32）走 security@ 私下报告（`upstream-report/security-policies.md`）/ Channel: public JIRA; exception (owner, 2026-12-10): the 5 cases that hold with the project's own security settings on and no credentials (Cassandra B9, B13, B19; Hadoop C1, B32) go privately to security@. —— 原问题：私下（security@ 或私有 JIRA）还是公开 JIRA / Channel: private (security@ or private JIRA) or public JIRA.
    - [x] 双盲：JIRA 显示的是用户 ID，用不含真名的账号即可，不必推迟 / Double-blind: JIRA shows the user ID; an account without the real name is enough, no need to wait. —— 原问题：双盲期间怎么报（匿名账号，或推迟到投稿后）/ How to report during double-blind review (an account that hides the authors, or wait until after submission).
    - [x] 是否等披露期：公开 JIRA 的不等；走 security@ 的 5 个按 ASF 流程，修复发布前不公开复现脚本 / Embargo: none for the public JIRA reports; the 5 security@ reports follow the ASF process, reproductions not published before a fix release.
    - [ ] 第一批发哪几个：由 A3 按"OOM 问题、公开 JIRA"重新提议，owner 在 O2 审定 / First wave: A3 proposes it again for public JIRA as OOM issues; the owner settles it in O2.
  - 候选：`paper/upstream-report/README.md` 第一批 8 个（按触发条件、所需权限、JIRA 标签排序，已按根因去重）。定下来之前 AI 只准备材料，不写最终措辞。
    Candidates: the first wave of 8 in `paper/upstream-report/README.md` (ranked by trigger, privilege and JIRA label; deduplicated by root cause). Until decided, the AI prepares material only, no final wording.
  - 最新 / Latest: 2026-12-10：补充例外——5 个在安全设置打开后无凭证仍成立的 case（B9、B13、B19、C1、B32）走 security@ 私下报告，其余照旧走公开 JIRA。/ Exception added: the 5 cases that hold with security on and no credentials (B9, B13, B19, C1, B32) go privately to security@; the rest stay on public JIRA.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o1`](TODO-ATC27-log.md#o1)

- 🔄 **O2. 审稿并从自己账号发出上报 / Review the reports and send them from your own account** — O1、A3 已完成，可以开始 / O1 and A3 done, can start
  - 逐份检查 / Check each report:
    - [ ] 复现步骤能照做 / Reproduction steps can be followed as written.
    - [ ] 措辞准确、不夸大 / Wording accurate, not overstated.
    - [ ] 不泄露身份或无关信息 / No identity or unrelated information leaked.
  - [ ] 从你的账号发出，在 `paper/upstream-report/README.md` 跟踪表记下链接和日期 / Send from your account; record link and date in the tracking table of `paper/upstream-report/README.md`.
  - 开发者回复（确认、拒绝、"按设计如此"）是 W3 的证据，越早发越可能赶在截稿前收到。
    Developer replies (confirmed, rejected, "works as designed") are the W3 evidence; the earlier they go out, the likelier replies arrive before the deadline.
  - 最新 / Latest: 2026-12-17：owner 定先发 security@ 前三份（Hadoop C1、Cassandra B13、U2），用学校邮箱、署真名；发送前复查完成，纯文本邮件在 `upstream-report/drafts/outbox/`；尚未发出。/ Owner: send the first three security@ reports from the university address under the real name; pre-send checks done, plain-text emails in `drafts/outbox/`; not sent yet.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o2`](TODO-ATC27-log.md#o2)

- 🔄 **O3. 随时裁定 HBase stage 4 的 owner call / Rule on HBase stage-4 owner calls as they come** — 持续项 / ongoing until A1 ends
  - worker 读数后发现分析脚本或流程缺陷时，并排保留冻结结果和修正结果并提交 owner call；AI 汇总并给建议（接受或重跑受影响的层），你回复"接受"或"重跑"。每次裁定记进结果文件和 retry list，并进入严格/宽松两套数字。
    When a worker finds a script or procedure defect after a reading, it keeps frozen and corrected results side by side and files an owner call; the AI collects them with a suggestion (accept, or re-run the affected tier); you reply "accept" or "re-run". Each ruling goes into the results file and the retry list, and into the strict/lenient counts.
  - 最新 / Latest: 2026-12-10：order 103 的两个 call 已裁定（owner 同意：删去与源码矛盾的 WARN 带，宽松记真阳性，严格仍为未定）；A1 已结束（见 `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/`）。/ Order 103's two calls ruled (owner accepted: band dropped, lenient TP, strict stays undetermined); A1 has ended.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o3`](TODO-ATC27-log.md#o3)

- ✅ **O4. 批准 HBase phase 2 第一波 / Approve HBase phase 2, wave 1** — 2026-12-09 批准 / approved 2026-12-09
  - HBase 的 stage 5 在 stage 4 之前跑过（owner 2026-12-07），候选和 wave-1 前 10 名已在 `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` 里，不依赖 stage 4 结果。AI 为前 10 名列出触发方式和预计节点时间，你决定跑哪些。这决定论文里 HBase 有没有 OOM 级别结果（W8）。
    HBase stage 5 ran before stage 4 (owner 2026-12-07); the candidates and the wave-1 top 10 are in `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` and do not depend on stage-4 results. The AI lists each top-10 candidate's trigger and expected node time; you decide which run. This decides whether the paper has OOM-level HBase results (W8).
  - 最新 / Latest: 2026-12-09：批准 wave 1（triage 前 10 + OC-460）；计划 `experiments/OOM-exp/hbase/wave1-plan.md`。/ Wave 1 approved (triage top 10 + OC-460); plan in `experiments/OOM-exp/hbase/wave1-plan.md`.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o4`](TODO-ATC27-log.md#o4)

- ✅ **O5. 批准 Kerberos 环境搭建 / Approve the Kerberos setup**
  - W2 质疑没开安全认证时的结果。需在节点上搭 KDC、给 Hadoop/HBase 开 Kerberos，再重跑 C1、C5、U11、B32（见 A7）。会改节点系统软件和配置（krb5 包、principal、keytab）。
    W2 questions results without security. It needs a KDC, Kerberos for Hadoop/HBase, and re-runs of C1, C5, U11, B32 (see A7). It changes system software and configuration on the nodes (krb5 packages, principals, keytabs).
  - [x] 批准 / Approve
  - [x] 选定节点 / Choose the nodes
  - 最新 / Latest: 2026-12-08：批准；MiniKdc、单节点 `pc26`，范围 C1 → B32 → C5（U11 不跑）。/ Approved; MiniKdc on one node, `pc26`; scope C1 → B32 → C5 (U11 dropped).
  - 进度日志 / Log: [`TODO-ATC27-log.md#o5`](TODO-ATC27-log.md#o5)

- ⬜ **O6. 领取 API 额度并创建 key（自己保管）/ Claim the API credit and create the key (keep it yourself)** — 可选；只有 A15 必须用，而 A15 已推迟到截稿后，所以截稿前纯属可选 / optional; only A15 requires it, and A15 is deferred past the deadline, so before the deadline it is purely optional
  - 主要作用是减轻订阅的 5 小时用量窗口压力，让测评和对照不和 A1 抢窗口。原则（pipeline review §6）：探索性的重活走订阅，范围明确、可脚本化的测评和对照走 API。必须走 API 的只有 A15；A8、A10、A12 可走 API 也可走订阅；A9 的瓶颈是节点时间，走订阅。
    Mainly relieves the subscription's 5-hour usage window, so evaluations and comparisons do not compete with A1. Rule (pipeline review §6): exploratory heavy work on the subscription; well-scoped, scriptable evaluations on the API. Only A15 requires the API; A8, A10 and A12 can use either; A9 is bound by node time and stays on the subscription.
  - [ ] 领取额度 / Claim the credit
  - [ ] 创建 key，放进节点环境变量或只有你能读的文件 / Create the key; put it in an environment variable or an owner-only file on the nodes
  - [ ] 告诉 AI 变量名或路径（不发 key 本身）/ Tell the AI the variable name or path (never the key)
  - 最新 / Latest: —

- 🔄 **O7. 和导师抽查约 10 个真阳性 / Spot-audit about 10 true positives with the advisor** — 整改项 7 / item 7
  - [x] AI 随机抽约 10 个真阳性，每个一页摘要：声明、冻结预测、读数、判定 / The AI draws ~10 TPs at random, one page each: claim, frozen prediction, readings, verdict
  - [ ] 你和导师逐个复核，记下不同意之处 / You and the advisor check each verdict and note disagreements
  - 对 W6 最直接的人工证据；论文可写"两位作者独立复核 N 个，一致率 X"。
    The most direct human evidence against W6; the paper can say "two authors independently re-checked N cases, agreement X".
  - 最新 / Latest: 2026-12-12：按固定种子抽出 10 个并各写一页复核单（`paper/spot-audit/`：`draw.py`、`sheets/`、README 含复核记录表和跨案例问题）；待你和导师逐个复核。/ 10 cases drawn with a fixed seed, one audit sheet each (`paper/spot-audit/`); the owner and the advisor now check each.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o7`](TODO-ATC27-log.md#o7)

- 🔄 **O8. 写相关工作 / Write the related work** — 整改项 11（W9）/ item 11 (W9)
  - [x] AI 用论文检索给候选清单和每篇一句话摘要 / The AI gives a candidate list from a paper search, one line each
  - [ ] 你决定比较哪些、怎么定位并行文 / You decide what to compare, the positioning and the text
  - 最新 / Latest: 2026-12-16：E1（调紧上限）第 1 步纸面核对完成，5 个案例的建议和两种结果的措辞草稿在 `paper/related-work/E1-tightened-limits/PROPOSALS.md`，待 owner 定。/ E1 (tightened limits) step 1 desk check done; proposals and outcome wording for the owner in `paper/related-work/E1-tightened-limits/PROPOSALS.md`.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o8`](TODO-ATC27-log.md#o8)

- ⬜ **O9. 起草 Cassandra 那一半 / Draft the Cassandra half**
  - Cassandra 结果已齐（phase 1 和 phase 2）。你起草叙述和例子；数字从 `paper/results.py` 取，不手抄。
    Cassandra results are complete (phase 1 and 2). You draft the narrative and examples; numbers come from `paper/results.py`, not by hand.
  - 最新 / Latest: —

- 🔄 **O10. 全文写作和最终决定 / Writing the paper and the final calls**
  - [ ] 摘要和贡献点 / Abstract and contributions
  - [ ] 哪些结果进正文、哪些放附录 / Main text vs appendix
  - [x] 是否按时投稿：投 ATC '27（和导师 2026-12-10 确认）/ Whether to submit on time: ATC '27 (confirmed with the advisor, 2026-12-10)
  - AI 提供冻结的数字和图，并按 PAPER-PLAN 检查一致性（见 A14）。
    The AI provides frozen numbers and figures and checks consistency against PAPER-PLAN (see A14).
  - 最新 / Latest: 2026-12-12：§2 初稿（`atc27-paper` `sections/2-background.tex`，例子 Hadoop C1）、机制示意图（`figures/mechanisms.tex`）、V4 干预复核（[`v4-interventions/`](v4-interventions/README.md)，B21 待 owner 裁定）；此前：摘要、§1、§3、§8、流程图。/ §2 first draft, the mechanisms figure, and the V4 intervention audit (`paper/v4-interventions/`; B21 awaits the owner's ruling); earlier: abstract, §1, §3, §8, the pipeline figure.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o10`](TODO-ATC27-log.md#o10)

- ⬜ **O11. 抽查局部召回参考集的边界项 / Spot-check the borderline items of the local recall reference set**
  - Cassandra memtable 的局部召回（`paper/recall-memtable/`）参考集有 11 个边界项，你的判定会改变分母和召回率。看那里的 README 逐项标"算 / 不算"。
    The Cassandra memtable local recall (`paper/recall-memtable/`) has 11 borderline items in its reference set; your calls change the denominator and the recall. Mark each "counts / does not count" per the README there.
  - 最新 / Latest: —

- ✅ **O12. 2027-01-05 决定 HBase 在论文里的定位 / On 2027-01-05, decide HBase's role in the paper** — 整改项 12（W8）/ item 12 (W8)
  - 到那天 HBase Phase 2（A5）若还没有真阳性，就把 HBase 定位为可移植性证据（Phase 1 + 可移植性日志），不再追 OOM 结果；有的话照常写进主结果。
    If HBase phase 2 (A5) has no true positive by then, HBase is framed as portability evidence (phase 1 + the portability log) and no more OOM results are chased; otherwise it goes into the main results as planned.
  - [x] 同时定：论文怎么报 Hadoop 缺失的 token 数——不报（2026-12-09 改定）（只能从 git 时间重建，见 A16）/ Also decide how the paper reports Hadoop's missing token figure (only reconstructable from git times, see A16)
  - 最新 / Latest: 2026-12-09：owner 改定——论文不报告 token 数（Hadoop 没有记录；HBase 日志记的是最终上下文大小而非消耗，见 A16）；HBase 写进主结果不变。/ Revised by the owner: the paper reports no token counts (Hadoop's were never logged; the HBase log recorded final context size, not consumption, see A16); HBase in the main results unchanged.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o12`](TODO-ATC27-log.md#o12)

- 🔄 **O13. 不报 token 之后，论文怎么报流水线成本 / With no token counts, how the paper reports pipeline cost** — owner 之后决定 / owner decides later
  - [ ] 是否用天数和改动行数代替（portability log 已有：每个 stage 的用时、prompt/查询改动行数；Hadoop 和 HBase 都改了 0 行 CodeQL 查询逻辑）/ Report days and lines changed instead? (already in the portability logs: time per stage, prompt/query lines changed; both ports changed 0 lines of CodeQL query logic)
  - [ ] CodeQL 消融（A12）原本以 token 衡量成本：改用召回率 + agent 数 / 用时，还是只报召回率 / The CodeQL ablation (A12) measured cost in tokens: switch to recall + agents / time, or report recall only
  - 最新 / Latest: 2026-12-10：owner 定成本指标：迁移成本按流水线改动程度，模型用量按 API 价折美元，人工介入 = 严格与宽松判定不同的个数；`paper/human-changes/`、`paper/model-cost/` 两个脚本完成；会话记录只覆盖最近 3.5 天，早期成本待定。/ Both scripts done; transcripts cover only the last 3.5 days.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o13`](TODO-ATC27-log.md#o13)


- ⬜ **O14. 待你回答的问题（汇总）/ Open questions waiting for the owner (collected)** — 2026-12-10 起；答一条勾一条，决定记进对应项的日志 / answered ones are ticked, the decision goes to that item's log
  - [ ] U12 是否发 security@（草稿 `paper/upstream-report/drafts/hbase-U12.md`）；3-a 用 `regression` 并在正文这样写；HMaster 不补跑、写"同一段代码，未实测"；Put 1 KiB 105/112 照实写；RPC TLS 是否补跑（约半天，一台空闲节点）（A19）/ U12: send to security@?; keep `regression` and use it in the body; no HMaster run; state the 105/112; run RPC TLS?
  - [ ] forged-peer 报告（`drafts/cassandra-B31-B30-U18.md`）是否提前到第一批，走 security@ 还是公开 JIRA（U18、B30 出厂堆 3/3）（A3）/ Move the forged-peer report to wave 1, and which channel?
  - [ ] 只有服务中断、没有 OOM 的案例（B23、R20、U17）是否作为第二批可用性问题上报（A3）/ Report the service-loss-only cases as availability issues in wave 2?
  - [ ] 成本是否以 HBase 为主报，写明早期会话记录缺失（`paper/model-cost/README.md`）（O13）/ Report cost mainly from HBase, stating the missing early transcripts?
  - [ ] 49 条无法机械归类的记录是否按区间报（确定 40，最多 89）（`paper/human-changes/README.md`）（O13）/ Report human changes as a range (40 certain, at most 89)?
  - [ ] Hadoop H 48、H 57（读数后的修正，未标为例外）是否像 58 一样过目（O3）/ Review Hadoop H 48 and H 57 like exception 58?
  - [ ] 空闲节点 pc26、pc34、pc85、pc89、pc91 接什么任务（AI 建议：HBase stage 4 剩余 orders，A1）/ What the five free nodes take on
  - [x] S1 论文核心论点的范围——已定（2026-12-11）：一个问题、两种答案。问题是"出厂的整套上限能否管住节点内存"；答案一是上限存在但失效（convergence、bypass、combo），先讲；答案二是没有有效上限（两类 unprotected，含 unprotected configuration）；§4 按这两类分组（O10）/ S1 decided: one question, two answers; lead with limits that fail; unprotected configuration counts as no effective limit; §4 grouped by the two families
  - [ ] S2 CFP 把附录算进 12 页：A11 计划的"附录保留变体明细"改为删去，还是匿名补充材料或 artifact 链接（需在 HotCRP 确认能否交补充材料）（O10、A11）/ S2 appendices count toward the 12 pages: drop A11's variant appendix, or an anonymized supplement?
  - [x] S3 前两页放什么核心结果——已定（2026-12-11、12-12）：机制示意图放前两页（在 §1），表 1 留在 §4；不用 RQ 编号，引言一句话提三个问题；保留 4–5 个编号 Finding 框；贡献三条；引子例子用 Hadoop C1（O10）/ S3 decided: the mechanisms figure on the first two pages (in §1), Table 1 stays in §4; no RQ numbers; 4–5 finding boxes; three contributions; motivating example Hadoop C1
  - [ ] S4 01-05 原型没有可信开销数据时，§5 缩到约 0.5 页，省下的约 1 页给 §4 还是 §8（O10、A18）/ S4 if §5 shrinks, the freed page goes to §4 or §8?
  - 最新 / Latest: 2026-12-12：S1、S3 已定（含引子例子 Hadoop C1）；S2、S4 和其余各条仍待定。/ S1 and S3 decided (motivating example: Hadoop C1); S2, S4 and the other questions still open.
  - 进度日志 / Log: [`TODO-ATC27-log.md#o14`](TODO-ATC27-log.md#o14)
---

## 二、AI 做的部分（按顺序）/ Part 2 — What the AI does (in order)

- ✅ **A1. 完成 HBase stage 4（42–112），含 42/45 的 attempt 2 / Finish HBase stage 4 (orders 42–112), including attempt 2 of 42 and 45**
  - 7 台节点（pc75、pc99、pc72、pc82、pc85、pc89、pc91）上最多 6 个 worker，一个节点一次一个 case。每个 case：
    Up to 6 workers on 7 nodes (pc75, pc99, pc72, pc82, pc85, pc89, pc91), one case per node at a time. Per case:
    - 冻结设计和分析脚本（先跑已知答案输入，再在真实小规模运行上端到端跑一遍）/ Freeze the design and analysis scripts (known-answer inputs, then an end-to-end real small run)
    - 单元层和集群层各一次 / Unit tier and cluster tier once each
    - 给出判定 / Give a verdict
  - 子项 / Sub-items:
    - [x] 1–41 入库（TP 32、弱 TP 3、TN 2、弱 TN 1、未定 3；814366b48）/ Orders 1–41 filed (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3; 814366b48)
    - [x] 优先：wave-1 候选所在的 case 文件（OC-288、232、219、196、181、314、411、243、309、176 的来源；`phase1-oom-candidates.md`）/ First: the case files that hold the wave-1 candidates (sources of OC-288, 232, 219, 196, 181, 314, 411, 243, 309, 176; `phase1-oom-candidates.md`)
    - [x] 其余 orders：owner 2026-12-10 决定只跑 66–72，再给每个尚无样本的约束族跑一个代表（该族最小的 order：74、75、77、79、80、83、85、102、103、105、107、110），然后停；论文写明这个抽样规则 / The rest: owner decided on 2026-12-10 to run 66–72 plus one representative per constraint family without a sample (its lowest order: 74, 75, 77, 79, 80, 83, 85, 102, 103, 105, 107, 110), then stop; the paper states this sampling rule
    - [x] 42 attempt 2：只重跑集群层（PC2 冻结在客户端的 CallQueueTooBigException 文本上；pc82）/ 42 attempt 2: cluster tier only (PC2 frozen on the client's CallQueueTooBigException text; pc82)
    - [x] 45 attempt 2：两层都重跑（单元层堆 + Netty 直接内存一起计；集群层按 epoch 选客户端那一行；pc85）/ 45 attempt 2: both tiers (unit tier counts heap + Netty direct memory; cluster tier picks the client line by epoch; pc85)
  - 每批结束：commit + push，更新 FLOWCHART 数字，汇总 owner call 给你（O3）。
    After each batch: commit and push, update the FLOWCHART numbers, and collect owner calls for you (O3).
  - 最新 / Latest: 2026-12-10：完成：抽样的 12 个代表全部入库（第三轮会话，最后 107、110；`bf8133df2` 之后的提交），其余 25 个按 owner 抽样决定不跑，节点释放。计数见 `experiments/FLOWCHART.md` §5.1。/ Done: all 12 sampled representatives filed (third session, last 107 and 110); the other 25 are not run per the owner's sampling decision; nodes freed. Counts in FLOWCHART §5.1.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a1`](TODO-ATC27-log.md#a1)

- ✅ **A2. measure-lib：真实守护进程检查，并接入 worker 提示词 / measure-lib: real-daemon checks, then wire it into the worker prompt**
  - 共享 JVM 测量库（`experiments/measure-lib/`）：以后的 case 用同一套验证过的测量方法，减少"读数后发现仪器缺陷"。
    The shared JVM measurement library (`experiments/measure-lib/`): later cases use one validated measurement method, cutting "instrument defect found after the reading".
  - [x] 已知答案测试和 Hadoop NameNode 检查 / Known-answer tests and the Hadoop NameNode check (d10b0fe5c)
  - [x] 修 `ready`：除 localhost 外也试主机 FQDN（HBase 绑定主机地址）/ `ready` also tries the host FQDN (HBase binds the host address)
  - [x] 修 `jmx get`：MBean 未注册或正在重注册时重试 / `jmx get` retries an MBean that is not (re-)registered yet
  - [x] 修 `poll`：读不出的样本记 NA，不沿用旧值 / `poll` writes NA for an unreadable sample instead of keeping the old value
  - [x] `daemon_check_hbase.sh` 在 pc91 通过 / `daemon_check_hbase.sh` passes on pc91
  - [x] 接入 HBase stage-4 worker 提示词，FLOWCHART 改动日志加一行 / Wired into the HBase stage-4 worker prompt; FLOWCHART change-log line added
  - 最新 / Latest: 2026-12-08：完成（fd84803f6）。/ Done (fd84803f6).
  - 进度日志 / Log: [`TODO-ATC27-log.md#a2`](TODO-ATC27-log.md#a2)

- ✅ **A3. 起草第一批 8 份上报 / Draft the first wave of 8 reports** — O1 已定（2026-12-10），可以开始 / O1 decided (2026-12-10), can start
  - 按 O1 定的渠道和格式，每份含：受影响版本、配置项、最小复现（命令和预期输出）、观察到的内存或资源后果、建议的修复。
    In the channel and format decided in O1; each draft has: affected versions, the setting, a minimal reproduction (commands and expected output), the observed memory or resource consequence, a suggested fix.
  - [x] 候选清单和流程准备（`paper/upstream-report/README.md`、`candidates.py`；d10b0fe5c）/ Candidate list and procedure prepared (d10b0fe5c)
  - [x] 8 份草稿放 `paper/upstream-report/drafts/`，交你审（O2）/ 8 drafts in `paper/upstream-report/drafts/` for your review (O2)
  - AI 不发送。/ The AI sends nothing.
  - 最新 / Latest: 2026-12-12：第一批建议名单汇总成一页，每份附简介（`drafts/FIRST-WAVE.md`），交 O2 定。/ First-wave proposal summarised on one page with a short introduction per report (`drafts/FIRST-WAVE.md`), for O2.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a3`](TODO-ATC27-log.md#a3)

- ✅ **A4. 读各项目的安全政策页 / Read each project's security-policy page** — 周四前 / before Thursday 12-10
  - [x] Apache Hadoop
  - [x] Apache HBase
  - [x] Apache Cassandra
  - 每个项目：哪类问题算安全问题、是否要求私下报告、披露期多长。整理成一页供周四讨论，并据此定每份上报的渠道。
    Per project: which issues count as security issues, whether private reporting is required, how long the embargo is. One page for Thursday; use it to pick each report's channel.
  - 最新 / Latest: 2026-12-09：完成，一页总结 [`upstream-report/security-policies.md`](upstream-report/security-policies.md)。HBase、Cassandra 有成文威胁模型，把不安全配置排除在外。/ Done; one-page summary in `upstream-report/security-policies.md`. HBase and Cassandra have written threat models that exclude insecure configurations.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a4`](TODO-ATC27-log.md#a4)

- ✅ **A5. HBase phase 2 第一波 / HBase phase 2, wave 1** — O4 已批准；节点优先；专用会话执行 / O4 approved; node priority; run by a dedicated session
  - 按 OOM-exp 流程 / Through the OOM-exp flow:
    - [x] 设计 / Design
    - [x] V1–V7 验证 / V1–V7 verification
    - [x] 3-a JIRA 查重 / 3-a JIRA check
    - [x] 3-b 客户端触发 / 3-b client trigger
  - 目标：HBase 也有"普通客户端可把服务器打到 OOM"一级的结果。已有线索：请求大小上限按连接计算（o48）；池化直接内存不受 fatal 水位限制（o50）；有界内存约 2 × 250 × 队列数 × 请求大小（o51）。
    Goal: HBase results at the level of "an ordinary client can drive the server to OOM". Leads: the request-size cap is per connection (o48); pooled direct memory is not bounded by the fatal watermark (o50); bounded memory ≈ 2 × 250 × queues × request size (o51).
  - [x] 准备：`experiments/OOM-exp/hbase/`（README、`node-requirements.md`、`wave1-plan.md`、空 `_INDEX.md` 和 retry list）；HBase git 历史 `~/jira-s3/hbase-history.git`（会话节点）；stage-4 线索入候选清单 OC-460–463 / Prepared: `experiments/OOM-exp/hbase/` (README, `node-requirements.md`, `wave1-plan.md`, empty `_INDEX.md` and retry list); HBase git history `~/jira-s3/hbase-history.git` (session node); stage-4 leads added as OC-460–463
  - 最新 / Latest: 2026-12-09：wave 1 完成，owner call 全部裁定，B1、B11 的 confirm run 完成。结果见 `experiments/OOM-exp/hbase/_INDEX.md`，裁定见 `wave1-plan.md`。/ Wave 1 done, all owner calls ruled, B1 and B11 confirm runs done. Results in `experiments/OOM-exp/hbase/_INDEX.md`, rulings in `wave1-plan.md`.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a5`](TODO-ATC27-log.md#a5)

- ➖ **A6. W1：用出厂默认堆重跑 / W1: re-run at the shipped default heap** — 整改项 2；已并入 A11 / item 2; merged into A11
  - 多数 Hadoop case 和部分 Cassandra case 已有出厂默认堆的读数，所以先从已有数据填 A11 的"默认堆下是否 OOM"列，只给缺读数的 case 补跑。内容见 A11。
    Most Hadoop cases and some Cassandra cases already have readings at the shipped default heap, so A11's "OOM at the default heap" column is filled from existing data first, with runs only for the cases that lack one. See A11.
  - 最新 / Latest: 2026-12-08：并入 A11。/ Merged into A11.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a6`](TODO-ATC27-log.md#a6)

- ✅ **A7. W2：开安全认证重跑 C1、C5、U11（B32 只补有 KDC 的一组）/ W2: re-run C1, C5 and U11 with security on (B32: only the arm with a KDC)** — 整改项 3 / item 3
  - [x] 在选定节点搭 KDC / Set up a KDC on the chosen nodes
  - [x] 给相关服务开 Kerberos（Hadoop 另开 SASL 和 block token）/ Enable Kerberos (plus SASL and block tokens for Hadoop)
  - [x] 重跑 C1、C5、U11，说明认证打开后触发条件是否仍成立（例如是否需要已认证用户）/ Re-run C1, C5, U11; report whether the trigger still holds with authentication on (e.g. needs an authenticated user) — U11 按 owner 2026-12-08 决定不跑 / U11 dropped by the owner on 2026-12-08
  - [x] B32：block token 和 SASL 下已 OOM（2026-12-08 的 B32-sec confirm run，无 KDC）；只补有 KDC 的一组 / B32 already OOMs with block tokens and SASL on (B32-sec confirm run of 2026-12-08, no KDC); only the arm with a KDC is added
  - [x] 找生产事故或用户报告作旁证 / Find production incidents or user reports as supporting evidence
  - 最新 / Latest: 2026-12-09：Kerberos 重跑和旁证检索完成；见各 `experiments/OOM-exp/hadoop/stage3b-client-trigger/<case>.md` 的 "Kerberos arm" 节和 `stage3-jira-check/<case>-incidents.md`。/ Kerberos re-runs and corroboration search done; see the "Kerberos arm" sections and `stage3-jira-check/<case>-incidents.md`.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a7`](TODO-ATC27-log.md#a7)

- ➖ **A8. 对 29 个"新"标签做盲复核 / Blind re-check of the 29 "new" labels** — 已并入 A10 / merged into A10
  - phase 2 里 29 个 case 标为 JIRA 上没有的新问题。新 agent 在看不到原标签时重新查 JIRA 和邮件列表，与原标签比对，报告一致率并列出不一致的 case。回应"新颖性是作者自己判的"。
    29 phase-2 cases are labelled new (not in JIRA). Fresh agents, blind to the labels, search JIRA and the mailing lists again; compare, report the agreement rate, list disagreements. Answers "novelty was judged by the authors".
  - 这是 A10"JIRA 匹配"那一维的子集，在 A10 里一次做完。/ A subset of A10's "JIRA match" dimension; done once inside A10.
  - 最新 / Latest: 2026-12-08：并入 A10。/ Merged into A10.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a8`](TODO-ATC27-log.md#a8)

- ⬜ **A9. 独立 agent 重跑（缩小版）/ Independent-agent re-runs (reduced)** — 订阅（瓶颈是节点时间）/ subscription (bound by node time)
  - V1–V7 已要求每个条件至少 3 次失败运行，运行层面的可重复性已有；这里补的是"换一个 agent 是否得出同一结论"。2–3 个代表 case，各由新 agent 从冻结设计重跑 1–2 次，报告判定是否一致、测量值的离散程度。
    V1–V7 already require ≥ 3 failing runs per condition, so run-level repeatability exists; this adds "does a different agent reach the same verdict". 2–3 representative cases, each re-run 1–2 times by a fresh agent from the frozen design; report verdict agreement and the spread of measured values.
  - 最新 / Latest: 2026-12-08：缩为 2–3 个 case、各 1–2 次。/ Reduced to 2–3 cases, 1–2 runs each.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a9`](TODO-ATC27-log.md#a9)

- ⬜ **A10. 双标注和一致率 / Dual labelling with an agreement rate** — 整改项 9；API 或订阅都行 / item 9; API or subscription
  - [ ] 两个独立会话各自给每个 case 标机制类别、客户端类型、JIRA 匹配 / Two independent sessions each label mechanism class, client type and JIRA match
  - [ ] JIRA 匹配那一维对 29 个"新"标签盲做（看不到原标签，重新查 JIRA 和邮件列表；原 A8）/ The JIRA dimension is done blind for the 29 "new" labels (no sight of the original label; JIRA and mailing lists searched again; was A8)
  - [ ] 算一致率（如 Cohen's κ），列出不一致的 case / Report agreement (e.g. Cohen's κ) and list disagreements
  - 与 O7、A9 合起来是对 W6 的系统性回应。严格字面结果的记录已是现行规则（见上面"贯穿全程的规则"），不在此重复。
    With O7 and A9, the systematic answer to W6. Recording the strict literal outcome is already a standing rule (see the rules above) and is not repeated here.
  - 最新 / Latest: 2026-12-08：并入 A8。/ A8 merged in.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a10`](TODO-ATC27-log.md#a10)

- 🔄 **A11. 根因去重和三个新列 / Root-cause dedup and three new columns** — 整改项 5–6 / items 5–6
  - [ ] 结果表按根因合并变体（回应 W4）；正文报去重数，附录保留变体明细 / Merge variants by root cause (W4); main text reports the deduplicated count, appendix keeps the variants
  - [ ] 新列：触发代价 / New column: trigger cost
  - [ ] 新列：所需最低权限 / New column: lowest privilege needed
  - [ ] 新列：默认堆下是否 OOM——先从已有读数填，只给缺读数的关键 case 用各系统出厂默认堆（`experiments/measure-lib/systems.json`）补跑（原 A6）/ New column: OOM at the default heap — filled from existing readings first; only key cases without one are run at the shipped default heap (`experiments/measure-lib/systems.json`) (was A6)
  - [ ] 主表同时报告默认堆和 2 GiB；只在收紧预算下成立的 case 单独分组（W1）/ Main table reports both the default heap and 2 GiB; cases that hold only under a tightened budget grouped separately (W1)
  - [ ] 新列：开认证后是否仍成立（回应 W2 的真实性问题，不涉及安全分类），标出证据类型：实测 / 代码推断 / 不成立 / 未知；数据多已有（Cassandra 3-b、Hadoop A7 的 Kerberos 重跑、HBase confirm run）/ New column: still holds with authentication on (answers W2's realism question, not a security classification), marked by evidence type: run / by code / does not hold / unknown; data mostly exist (Cassandra 3-b, Hadoop A7 Kerberos runs, HBase confirm runs)
  - [ ] 默认堆按机器内存规格报告（owner 2026-12-10）：出厂堆随内存变化（Cassandra min(½ RAM, 31,744 MiB)，Hadoop/HBase 为 JVM 默认 ¼ RAM），每个 case 报"出厂配置下仍 OOM 的最大内存规格"；配合触发代价一列；"只有 GC 停顿、服务不可用"单独一类，不算 OOM；~~未在默认堆跑过的 case 按此换算归组~~（owner 2026-12-12 改为标"未测量"）、不全部补跑 / Report the default heap by machine size (owner 2026-12-10): the shipped heap depends on RAM (Cassandra min(½ RAM, 31,744 MiB); Hadoop/HBase the JVM default ¼ RAM), so each case reports the largest RAM size at which shipped defaults still OOM; with the trigger-cost column; "GC service loss only" a separate class, not an OOM; cases never run at a default heap grouped by this mapping, not all re-run
  - [x] owner 已定（2026-12-10：提高一级，`candidates.py` 的 RAISED）：有前提的权限级别是否提高一级（B11 的"无授权"只在 RS 堆 ≲ 5 GiB 时成立；S8 的"表写权限"要求布局已存在），现按较低级别排 / Owner to decide: rank conditional privilege levels one tier higher? (B11 no-grant only at RS heap ≲ 5 GiB; S8 table writer only given an existing layout); ranked at the lower tier for now
  - [ ] 默认堆补跑（2026-12-12，交接文件 [`a11-columns/HANDOFF-default-heap.md`](a11-columns/HANDOFF-default-heap.md)，新会话从这里开始）/ Default-heap runs (handoff file; a new session starts there)
    - 选择标准（owner 2026-12-12 同意）：补跑按论文的哪句话缺论据来选，不按案例属性选；原来按"谁能触发"分的三档作废 / Selection rule (owner, 2026-12-12): a run is chosen by the sentence of the paper that lacks evidence, not by a property of the case; the earlier tiers by reachability are withdrawn
    - [x] 开跑前的关卡（owner 2026-12-12 同意）：AI 先核对 A 批和无凭据案例的 "check" 行交 owner 确认、先定措辞、A 批全部纸面检查、截止日 2026-12-31（owner 已确认）/ Gate before any run (owner, 2026-12-12): AI proposes categories for the "check" rows of batch A and the no-credential cases for the owner to confirm, wording fixed first, paper check of all of batch A, cut-off 2026-12-31 (owner confirmed)
    - [x] A 批（论点有洞处）：A1 Cassandra convergence 8 个（出 1 个确认就停）→ A2 combo S1 → A3 B31（只是补全）；R14 不跑（owner 定：图 1 (c) 换成 R22）；设计 → 冻结 → 运行（做法同 A17）/ Batch A (holes in the argument): A1 eight Cassandra convergence cases (stop at the first confirmation), A2 combination S1, A3 B31 (completeness only); R14 not run (owner: Figure 1(c) is now R22); design, freeze, run (as in A17)
    - [x] 默认堆列进 `gen-numbers.py` 的宏（owner 已同意；`\<Sys>Def…`，草稿：`DefCheck` 为 0 前未核对）/ The default-heap column as macros in `gen-numbers.py` (owner go; `\<Sys>Def…`, draft until `DefCheck` is 0)
    - [ ] B 批（让 Finding 5 的分布完整）：其余客户端单独触发、没读数的 15 个 Cassandra 案例——A 批出结果后由 owner 定 / Batch B (completes Finding 5's distribution): the other 15 client-alone Cassandra cases without a reading — the owner decides after batch A
    - [x] 跑之前定好结果怎么写（Cassandra convergence 和 combo 两格"确认 / 没确认"的措辞）——owner 2026-12-12 同意提前到开跑前，措辞待 owner 定稿 / Fix before the runs how the Cassandra convergence and combination cells are worded either way — moved before the runs (owner, 2026-12-12); wording for the owner to finalize
    - [x] 没跑过的标"未测量"、不按换算归组——owner 2026-12-12 确认（会改掉上一条 12-10 的"按此换算归组"）/ Label cases without a run "not measured" instead of grouping them by conversion — owner confirmed 2026-12-12 (would replace the 12-10 rule above)
    - [x] owner 确认 AI 对 "check" 行的建议表（`a11-columns/check-proposals.md`），先确认无凭据的和 convergence 的案例 / Owner confirms the AI's proposals for the rows marked "check" (`a11-columns/check-proposals.md`), the no-credential and the convergence cases first
  - 最新 / Latest: 2026-12-17：默认堆列定稿：owner 核对完全部行（[`a11-columns/check-proposals.md`](a11-columns/check-proposals.md)、[`check-proposals-2.md`](a11-columns/check-proposals-2.md)），check 行 0；Cassandra convergence 由 C2、C9 在出厂预算下确认；B 批待 owner 定。/ Default-heap column final: the owner checked every row (check 0); Cassandra convergence confirmed at the shipped budget by C2 and C9; batch B for the owner.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a11`](TODO-ATC27-log.md#a11)

- ⬜ **A12. CodeQL 预处理消融的完整运行 / Full run of the CodeQL-preprocessing ablation** — 整改项 10；可走订阅，有 API 额度时可走 API / item 10; can run on the subscription, or on the API once O6 is done
  - [x] 消融设计冻结（`paper/ablation-codeql/DESIGN.md`；1de330cc0）/ Ablation design frozen (1de330cc0)
  - [x] 试点（`paper/ablation-codeql/pilot-2026-12-08.md`）/ Pilot run
  - [ ] 完整运行：约 95 个 agent、约 14.0M token，上限 17.5M（DESIGN D3）。走订阅时分两个用量窗口并避开 A1；走 API 时先提交一小批看余额，再放大 / Full run: ≈ 95 agents, ≈ 14.0 M tokens, cap 17.5 M (DESIGN D3). On the subscription: split over two usage windows, clear of A1; on the API: a small batch first, watch the balance, then scale up
  - [ ] 论文把 CodeQL 改写成"提供可枚举的搜索空间"，如实报告消融结果（试点显示子系统规模上"省 token"不一定成立）/ Paper reframes CodeQL as "an enumerable search space" and reports the ablation honestly (the pilot suggests "saves tokens" may not hold at subsystem scale)
  - 最新 / Latest: 2026-12-08：试点完成；不再等 O6。/ Pilot done; no longer waits on O6.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a12`](TODO-ATC27-log.md#a12)

- ⏸ **A13. CodeQL 重定位盲区：截稿前量化并写明，修复推迟 / CodeQL relocation blind spot: quantify and state it before the deadline, fix later** — 整改项 5、10；等 A12 / items 5 and 10; waits on A12
  - CodeQL 看不到重定位（shaded）的库调用，例如 Hadoop、HBase 里重定位的 Guava 缓存上限和 Netty；试点因此漏了 3 项。放在消融之后，以免改动冻结的消融设计。
    CodeQL cannot see relocated (shaded) library calls, e.g. relocated Guava cache limits and Netty in Hadoop and HBase; the pilot missed 3 items for this. Done after the ablation so its frozen design stays unchanged.
  - 截稿前 / Before the deadline:
    - [ ] 量化盲区：三个系统里有多少重定位（shaded）的库调用落在 CodeQL 看不到的地方 / Quantify it: how many relocated (shaded) library calls in the three systems CodeQL cannot see
    - [ ] 论文如实写出盲区 / State the blind spot in the paper
  - ⏭ 截稿后（新候选截稿前走不完 stage 3→Phase 2）/ After the deadline (new candidates could not get through stage 3 → phase 2 in time):
    - [ ] 修复并重跑 stage 1，报告新增候选数 / Fix it, re-run stage 1, report the new candidates
    - [ ] 加按子系统直接读源码作为第二个发现来源 / Add direct per-subsystem source reading as a second discovery source
  - 最新 / Latest: 2026-12-08：修复和第二发现来源推迟到截稿后。/ Fix and second discovery source deferred past the deadline.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a13`](TODO-ATC27-log.md#a13)

- ⬜ **A14. 冻结数字和图 / Freeze the numbers and figures** — 从 2027-01-12 起 / from 2027-01-12
  - [ ] 所有数字只从 `paper/results.py` 生成（严格和宽松两套）/ Every number comes only from `paper/results.py` (strict and lenient)
  - [ ] 图由脚本生成并入库；数据变了就重新生成，不手改 / Figures produced by script and committed; regenerate on any data change, never edit by hand
  - [ ] 最后核对正文每个数字与表格、图一致 / Final check that every number in the text matches the tables and figures
  - 最新 / Latest: —

- ⏭ **A15. 粗判层 pilot / Coarse-judge layer pilot** — 推迟到截稿后（论文中至多写作 future work）；pipeline review 改动 4 + 5 前半（整改表第 13 项，W7）；必须走 API，等 O6 / deferred past the deadline (at most future work in the paper); review changes 4 + first half of 5 (remediation row 13, W7); API only, waits on O6
  - 在消融试点范围（165 个 unit）上，用 CodeQL 抽取检查所在方法和操作数声明的局部上下文，每个 unit 单次 API 调用输出结构化粗判（只排序不淘汰），顺带按"约束 × 方法"去重。约 $4。
    On the ablation pilot scope (165 units), extract each check's enclosing method and operand declarations with CodeQL; one API call per unit returns a structured coarse judgement (ranks, never drops), and units pointing at the same check are merged by "constraint × method". About $4.
  - [ ] 写上下文抽取查询和 prompt / Write the context-extraction query and the prompt
  - [ ] 在 pilot 范围上跑 / Run on the pilot scope
  - [ ] 看两件事：5 个可达检查是否都排在前面；送去深读的数量能从 24 降到多少 / Check: are all 5 reachable checks ranked near the top; how far the deep-read count drops from 24
  - 不改动冻结的消融设计（A12）；结果作为论文的改进方向或附加实验。/ Does not change the frozen ablation design (A12); reported as a pipeline improvement or an extra experiment.
  - 最新 / Latest: 2026-12-09：owner 提议提前（stage 2 看入口附近代码、按成功概率分档；A12 加条件 (a2)），讨论和待定事项见 `paper/ablation-codeql/stage2-redesign-2026-12-09.md`；仍待 owner 决定。/ Owner proposed bringing it forward (stage 2 sees the code around the entry, probability tiers; condition (a2) in A12); discussion and open decisions in `ablation-codeql/stage2-redesign-2026-12-09.md`; owner to decide.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a15`](TODO-ATC27-log.md#a15)

- 🔄 **A16. HBase 可移植性日志记到 Phase 2 结束 / Keep the HBase portability log through phase 2** — 持续项 / ongoing
  - `experiments/capacity-enforcement-exp/hbase/portability-log.md`（2026-12-07 起实时记录）：stage 4、stage 5 和 HBase Phase 2 每一步改了哪些 prompt/查询、用了多少天和 token。这是"方法可移植"的证据，事后无法重建（Hadoop 就缺 token 数）。为 O12 准备 Hadoop token 数的报告方式建议。
    `experiments/capacity-enforcement-exp/hbase/portability-log.md` (logged live since 2026-12-07): for stage 4, stage 5 and HBase phase 2, which prompts/queries changed and how many days and tokens each took. This is the evidence for the "portable method" claim and cannot be rebuilt afterwards (Hadoop lacks its token figure). Propose to O12 how to report Hadoop's token figure.
  - 最新 / Latest: 2026-12-09：论文不报告 token（O12 改定），HBase Phase 1 不再重测；日志此后只记改动和用时。wave 1 实测见 `experiments/OOM-exp/hbase/token-usage.md`。/ No tokens in the paper (O12 revised), HBase phase 1 not re-measured; the log now records only changes and time. Wave-1 measurement in `OOM-exp/hbase/token-usage.md`.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a16`](TODO-ATC27-log.md#a16)

- ✅ **A17. 改正 Cassandra 出厂默认堆并补跑关键 case / Correct Cassandra's shipped default heap and re-run key cases** — owner 2026-12-09 决定三项都做，同日开始 / owner decided on 2026-12-09 to do all three, started the same day; W1
  - Cassandra 5.0.9 出厂用 G1（`jvm11-server.options:63`），`cassandra-env.sh` 在 G1 下的堆上限是 31,744 MiB；`experiments/measure-lib/systems.json` 写的 15,872 MiB 只在 CMS 下成立（在 125 GiB 节点上它恰是默认 direct memory 上限）。不少 Cassandra"默认堆"读数实际跑在 15,872 MiB。
    Cassandra 5.0.9 ships G1 (`jvm11-server.options:63`), under which `cassandra-env.sh` caps the heap at 31,744 MiB; the 15,872 MiB in `experiments/measure-lib/systems.json` holds only under CMS (on 125 GiB nodes it is the default direct-memory limit). Many Cassandra "default heap" readings ran at 15,872 MiB.
  - [x] 改正 `systems.json`（改动测量配置，按 FLOWCHART 规则同一 commit 记一行）/ Correct `systems.json` (a measurement-config change; one FLOWCHART change-log line in the same commit)
  - [x] 已在 15,872 MiB 跑的读数，在 A11 默认堆一列和论文中如实标为"低于出厂默认"/ Label readings taken at 15,872 MiB as "below the shipped default" in A11's column and the paper
  - [x] 只给上报候选和论文例子里的关键 Cassandra case 在 31,744 MiB 补跑（需节点时间）/ Re-run at 31,744 MiB only the key Cassandra cases (report candidates, paper examples); needs node time
  - 最新 / Latest: 2026-12-10：完成：10 个补跑全部入库（`experiments/OOM-exp/cassandra/default-heap/README.md` 结果表）；并入 A11 默认堆一列由上报会话做；节点释放。/ Done: all 10 re-runs filed (results table in that README); folding them into A11's default-heap column is the report session's; nodes freed.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a17`](TODO-ATC27-log.md#a17)

- 🔄 **A18. 通用修复：修复模式分析 + 原型 / Generic solution: fix-pattern analysis + a prototype** — owner 2026-12-10 选方案 B；在新会话中开始 / owner chose option B on 2026-12-10; to start in a new session; 回应"只是找 bug"（ATC CFP："propose and implement a compelling solution … demonstrate the practicality and benefits"）
  - 思路：四类机制对应同一个修复原则——**按内存实际被持有的量计费，并计入全节点的统一预算**（convergence：各上限不合计 → 全局预算；bypass：计费的量 ≠ 持有的量 → 在持有处按实际占用计费；unprotected accumulation：无上限 → 加上限或计入全局预算）。
    Idea: the four mechanism classes point to one fix principle: **charge memory where and as it is actually held, against one node-wide budget** (convergence: limits never summed → a global budget; bypass: charged quantity ≠ held quantity → charge the real footprint at the holder; unprotected accumulation: no limit → a limit or a charge to the global budget).
  - 第一步，修复模式分析 / Step 1, fix patterns (≈ 2–3 天 / days):
    - [x] 从每个真阳性已验证的干预（V1–V7 要求干预 ×3 或论证不可行；见各 case 文件和 `_INDEX.md`）归纳出几种修复模式，统计每种覆盖多少 case（按 `candidates.py` 的根因去重后计）/ From each true positive's verified intervention (V1–V7 require intervention ×3 or an argued infeasibility; see the case files and `_INDEX.md`), derive a few fix patterns and count the cases each covers (after `candidates.py`'s root-cause merge)
    - [x] 结果放 `paper/fix-patterns/`，由脚本从 case 文件生成，不手抄 / Results in `paper/fix-patterns/`, generated from the case files, not typed by hand
  - 第二步，原型 / Step 2, prototype (≈ 2–3 周 / weeks):
    - [x] 实现一个"按实际持有量计费的全节点内存账本"（可做成共享 Java 库或 JVM agent），先写设计并冻结评估方案（与 V1–V7 同样：冻结预测和分析脚本）/ Build a node-wide memory accountant that charges the actually held bytes (a shared Java library or a JVM agent); write and freeze the design and the evaluation plan first (as in V1–V7: frozen predictions and analysis scripts)
    - [ ] 每个系统选 2–3 个代表 case，覆盖不同机制；在原 case 的冻结设计下证明原型挡住 OOM / 2–3 representative cases per system, covering different mechanisms; show the prototype stops the OOM under each case's frozen design
    - [ ] 测开销：正常负载下的吞吐和延迟（有、无原型对比），以及会不会误拒正常请求 / Measure overhead: throughput and latency under a normal workload, with vs. without the prototype, and whether it refuses legitimate requests
    - [ ] 论文：一节"修复模式与原型"，诚实报告覆盖范围和开销；完整通用机制写作后续工作 / Paper: a "fix patterns and prototype" section reporting coverage and overhead honestly; the fully general mechanism is future work
  - 风险：一旦称为"方案"，审稿人会问开销、通用性、误伤；与写作（O8–O10）抢时间，节点时间与 A17、HBase Kerberos 补跑冲突。建议：第一步 12-13 前完成；原型最迟 01-05 定稿，到时没有可信的开销数据就只报告修复模式。
    Risks: once called a solution, reviewers ask about overhead, generality and false refusals; it competes with writing (O8–O10) and with node time for A17 and the HBase Kerberos runs. Suggested: step 1 by 12-13; the prototype settled by 01-05 at the latest; if there is no credible overhead data by then, the paper reports the fix patterns only.
  - 最新 / Latest: 2026-12-17：owner 签署 Hadoop F2（`prototype/hooks/hadoop/f2/F2-SIGNED`），分析脚本同时冻结（`prototype/analysis/MANIFEST.sha256`）；正式运行先在 pc91 开始，pc82 部分等节点空出。/ Owner signed the Hadoop F2; analysis scripts frozen; counted runs start on pc91.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a18`](TODO-ATC27-log.md#a18)

- 🔄 **A19. HBase 认证前 SASL 帧上限线索：Kerberos 下实测 / HBase pre-SASL frame lead: a run under Kerberos** — owner 2026-12-10 批准；pc85 / approved by the owner 2026-12-10; pc85
  - 代码和 JIRA 核查认为可能是"无凭证、开安全设置后仍成立"的 OOM（SASL 完成前帧长上限 `Integer.MAX_VALUE`，无连接数和空闲超时上限）；成立则走 security@。/ Code and JIRA check: a plausible no-credential OOM that holds with security on (pre-SASL frame cap `Integer.MAX_VALUE`, no connection cap or idle timeout); if confirmed it goes to security@.
  - [x] 代码和 JIRA 核查（`experiments/OOM-exp/hbase/leads/sasl-preauth-frame.md`）/ Code and JIRA check
  - [x] Kerberos kit（MiniKdc，单节点安全 HBase）和冻结设计（stage 1）/ Kerberos kit (MiniKdc, single-node secured HBase) and frozen design (stage 1)：U12（`OOM-exp/hbase/kerberos/`）/ U12
  - [x] 新 agent 按冻结设计实测（stage 2），给出判定 / Counted runs by a fresh agent from the frozen design (stage 2), verdict
  - [x] 成立则起草 security@ 报告交 O2 / If confirmed, draft a security@ report for O2
  - 最新 / Latest: 2026-12-12：owner 定 U12 发 security@（风险提示留待与导师复核）；草稿改稿、附件清理版 `drafts/attachments/hbase-U12/`（`c8dd061d1`）；RPC TLS 补跑完成（pc75，`experiments/OOM-exp/hbase/rpc-tls/`），结果写入草稿正文。/ Owner: send U12 to security@ (risk note kept for the advisor); draft revised, attachments prepared; RPC TLS arm done, result in the draft body.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a19`](TODO-ATC27-log.md#a19)

- 🔄 **A20. Yang 的 Phase 2 wave 2（Hadoop + HBase，MacBook，`branch-yang`）/ Yang's phase-2 wave 2 (Hadoop + HBase, MacBook, `branch-yang`)** — owner 2026-12-11；约 40 小时 / about 40 hours
  - 名单、Mac 环境、git 和裁定规则见 [`HANDOFF-Yang.md`](../HANDOFF-Yang.md)：OC-127、OC-409、OC-22，替补 OC-393；所有 owner call 由 Jingsong 裁定（经 `collab/yang/to-jingsong.md`）；12-31 后不开新设计，01-05 后不收新结果。/ List, Mac setup, git and ruling rules in `HANDOFF-Yang.md`: OC-127, OC-409, OC-22, reserve OC-393; Jingsong rules every owner call (via `collab/yang/to-jingsong.md`); no new design after 12-31, no new result after 01-05.
  - [x] 交接文件和分支 / Handoff file and branch
  - [ ] Mac 环境搭建 / Mac setup
  - [ ] OC-127 · [ ] OC-409 · [ ] OC-22 · [ ] （替补 / reserve）OC-393
  - [ ] 合并到 main：Jingsong 同时更新 FLOWCHART、本文件和 PAPER-PLAN，并在 Linux 节点补跑出厂默认堆一组（A11）/ Merged into main: Jingsong updates FLOWCHART, this file and PAPER-PLAN, and runs the shipped-default-heap arm on a Linux node (A11)
  - 最新 / Latest: 2026-12-11：改为所有 owner call 由 Jingsong 裁定（`branch-yang` `f980bc049`）。/ Every owner call now goes to Jingsong (`branch-yang` `f980bc049`).
  - 进度日志 / Log: [`TODO-ATC27-log.md#a20`](TODO-ATC27-log.md#a20)

- 🔄 **A21. 两个对照组：纯 AI（BL1）和纯静态分析（BL2）/ Two baselines: AI alone (BL1) and static analysis alone (BL2)** — owner 与导师 2026-12-17；不并入 A12 / owner and advisor 2026-12-17; separate from A12
  - 设计 [`paper/baselines/DESIGN.md`](baselines/DESIGN.md)：BL1 在隔离环境（mount namespace + 只给 Read/Grep/Glob，不能上网、查 JIRA 或读仓库）只给一句话；BL2a 现成工具（CodeQL 标准 Java 套件，SpotBugs 可选）；BL2b stage-1 查询结果直接当结论。都和已确认真阳性比对，偏差如实写。/ BL1: one sentence in an isolated sandbox (no web, JIRA or repo); BL2a off-the-shelf tools; BL2b stage-1 output as a detector; all scored against the confirmed TPs, bias stated.
  - [x] 隔离环境和审计脚本，用假源码验证 / Sandbox and audit script, checked on a dummy source tree
  - [x] owner 审 DESIGN §8 三点后冻结 / Owner reviews DESIGN §8, then freeze
  - [x] BL1：3 个系统 × 3 次，审计，盲判匹配 / BL1: 3 systems × 3 replicas, audit, blind matching
  - [x] BL1：抽约 10 条未匹配说法走验证流程（12-31 截止）/ BL1: verify ~10 sampled unmatched claims (cut-off 12-31)
  - [x] BL2a、BL2b / BL2a and BL2b
  - [ ] 结果表和论文文字 / Results table and paper text
  - 最新 / Latest: 2026-12-17：BL1 敏感性运行（DESIGN 修订 11）全部跑完并盲判、评分，结果在 `paper/baselines/results/bl1-ext.md`；V2 已回写 Cassandra 候选表（owner 同意）；下一步是结果表和论文文字。/ Sensitivity runs scored (`results/bl1-ext.md`); V2 written back to the Cassandra list; next: results table and paper text.
  - 进度日志 / Log: [`TODO-ATC27-log.md#a21`](TODO-ATC27-log.md#a21)
