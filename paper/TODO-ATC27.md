# TODO — ATC '27 投稿冲刺 / ATC '27 submission push

*创建于 2026-12-08（Jingsong 与 AI 协调会话），原名根目录 `TODO-12-8-2026.md`，2026-12-08 移到这里。*
*Created 2026-12-08 (Jingsong with the AI coordinator session) as `TODO-12-8-2026.md` in the repo root; moved here on 2026-12-08.*

- **目标 / Goal：** ATC '27，截稿 **2027-01-19**。先把 HBase 和结果可信度补到可以投稿。
  ATC '27, deadline **2027-01-19**. First bring HBase and the credibility of the results up to a submittable level.
- **进度更新于 / Progress as of：** 2026-12-08

**图例 / Legend：** ✅ 完成 done · 🔄 进行中 in progress · ⏸ 等前置项 waiting on another item · ⬜ 未开始 not started

## 进度总览 / Progress overview

| 部分 / Part | ✅ | 🔄 | ⏸ | ⬜ | 共 / Total |
|---|---|---|---|---|---|
| 一、你做的 / Owner | 0 | 1 | 2 | 7 | 10 |
| 二、AI 做的 / AI | 1 | 1 | 5 | 8 | 15 |

## 如何更新本文件 / How to update this file

- 任何会话（owner 或 agent）完成、推进或阻塞了下面某一项，就在**同一个 commit** 里更新这里：改状态符号、勾掉子项、在该项的"进度"行加一条带日期的记录（附 commit 或文件路径），并刷新上面的总览表和"进度更新于"日期。
  Any session (owner or agent) that finishes, advances or blocks an item updates it here **in the same commit**: change the status mark, tick the sub-items, add one dated line to the item's "Progress" list (with the commit or file path), and refresh the overview table and the "as of" date.
- 只改自己那一项的几行，不重排、不改写别人的项，减少两人同时推送时的冲突；推送前 `git pull --rebase --autostash origin main`。
  Edit only the lines of your item; do not reorder or rewrite other items, so concurrent pushes rarely conflict. `git pull --rebase --autostash origin main` before pushing.
- 新任务加在对应部分的末尾，编号顺延（O11、A16 …），不改已有编号（其他文件按编号引用）。
  New tasks go at the end of their part with the next number (O11, A16, …); existing numbers never change, because other files cite them.

## 两条贯穿全程的规则 / Two rules that hold throughout

- **严格 + 宽松两套数字 / Strict and lenient counts.**
  - 论文对每个计数同时报告严格数（冻结设计的字面结果）和宽松数（计入 owner 接受的事后修正）。回应 W6（作者兼裁定者），对应整改项 9。
    For every count the paper reports the strict count (literal result of the frozen design) and the lenient count (with owner-accepted post-reading corrections). Answers W6 (author as judge); remediation item 9.
  - 2026-12-08 裁定：43、44、46、50 的修正接受（43、44、46 宽松数为真阳性、严格数为弱真阳性；50 没改任何 band，两套都是真阳性）；42、45 按修正后的设计重跑（attempt 2）。
    Rulings of 2026-12-08: corrections for 43, 44, 46, 50 accepted (43, 44, 46: TP lenient, weak TP strict; 50 changed no band, TP in both); 42 and 45 re-run with the corrected design (attempt 2).
- **AI 不对外发任何东西 / The AI sends nothing outside.**
  - 上报、发帖、邮件、开 issue 都由你从自己的账号发；AI 只写草稿。API key 由你创建、自己保管，不发给 AI。
    You send every report, post, email and issue from your own accounts; the AI only drafts. You create and keep the API key; do not send it to the AI.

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

- ⏸ **O4. 批准 HBase phase 2 第一波 / Approve HBase phase 2, wave 1** — 等 A1 / waits on A1
  - HBase stage 4（42–112）跑完后，AI 从真阳性和 stage 5 线索里挑 OOM-exp 候选，列出触发方式和预计节点时间；你决定跑哪些。这决定论文里 HBase 有没有 OOM 级别结果。
    After HBase stage 4 (42–112), the AI picks OOM-exp candidates from the true positives and stage-5 leads, with each one's trigger and expected node time; you decide which run. This decides whether the paper has OOM-level HBase results.
  - 进度 / Progress: —

- ⬜ **O5. 批准 Kerberos 环境搭建 / Approve the Kerberos setup**
  - W2 质疑没开安全认证时的结果。需在节点上搭 KDC、给 Hadoop/HBase 开 Kerberos，再重跑 C1、C5、U11、B32（见 A7）。会改节点系统软件和配置（krb5 包、principal、keytab）。
    W2 questions results without security. It needs a KDC, Kerberos for Hadoop/HBase, and re-runs of C1, C5, U11, B32 (see A7). It changes system software and configuration on the nodes (krb5 packages, principals, keytabs).
  - [ ] 批准 / Approve
  - [ ] 选定节点 / Choose the nodes
  - 进度 / Progress: —

- ⬜ **O6. 领取 API 额度并创建 key（自己保管）/ Claim the API credit and create the key (keep it yourself)** — 可选；只有 A15 必须用 / optional; only A15 requires it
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
    - [ ] 42–112 跑完并入库 / Orders 42–112 run and filed
    - [ ] 42 attempt 2：只重跑集群层（PC2 冻结在客户端的 CallQueueTooBigException 文本上；pc82）/ 42 attempt 2: cluster tier only (PC2 frozen on the client's CallQueueTooBigException text; pc82)
    - [ ] 45 attempt 2：两层都重跑（单元层堆 + Netty 直接内存一起计；集群层按 epoch 选客户端那一行；pc85）/ 45 attempt 2: both tiers (unit tier counts heap + Netty direct memory; cluster tier picks the client line by epoch; pc85)
  - 每批结束：commit + push，更新 FLOWCHART 数字，汇总 owner call 给你（O3）。
    After each batch: commit and push, update the FLOWCHART numbers, and collect owner calls for you (O3).
  - 进度 / Progress:
    - 2026-12-08：1–41 入库；第二轮会话（≈17:55 起）在跑 42 起，42–50 已有读数，owner call 已裁定（见 O3），尚未入库。记录：`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md`。
      Orders 1–41 filed; the second session (from ≈17:55) is running 42 onward; 42–50 have readings and their owner calls are ruled (O3), not yet filed. Log: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md`.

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

- ⏸ **A5. HBase phase 2 第一波 / HBase phase 2, wave 1** — 等 O4 / waits on O4
  - 按 OOM-exp 流程 / Through the OOM-exp flow:
    - [ ] 设计 / Design
    - [ ] V1–V7 验证 / V1–V7 verification
    - [ ] 3-a JIRA 查重 / 3-a JIRA check
    - [ ] 3-b 客户端触发 / 3-b client trigger
  - 目标：HBase 也有"普通客户端可把服务器打到 OOM"一级的结果。已有线索：请求大小上限按连接计算（o48）；池化直接内存不受 fatal 水位限制（o50）；有界内存约 2 × 250 × 队列数 × 请求大小（o51）。
    Goal: HBase results at the level of "an ordinary client can drive the server to OOM". Leads: the request-size cap is per connection (o48); pooled direct memory is not bounded by the fatal watermark (o50); bounded memory ≈ 2 × 250 × queues × request size (o51).
  - 进度 / Progress: —

- ⬜ **A6. W1：用出厂默认堆重跑 / W1: re-run at the shipped default heap** — 整改项 2 / item 2
  - [ ] 关键 case 用各系统出厂默认堆（`experiments/measure-lib/systems.json`）重跑 / Re-run key cases at each system's shipped default heap (`experiments/measure-lib/systems.json`)
  - [ ] 主表同时报告默认堆和 2 GiB；只在收紧预算下成立的 case 单独分组 / Main table reports both default heap and 2 GiB; cases that hold only under a tightened budget grouped separately
  - 进度 / Progress: —

- ⏸ **A7. W2：开安全认证重跑 C1、C5、U11、B32 / W2: re-run C1, C5, U11 and B32 with security on** — 整改项 3；等 O5 / item 3; waits on O5
  - [ ] 在选定节点搭 KDC / Set up a KDC on the chosen nodes
  - [ ] 给相关服务开 Kerberos（Hadoop 另开 SASL 和 block token）/ Enable Kerberos (plus SASL and block tokens for Hadoop)
  - [ ] 重跑 C1、C5、U11、B32，说明认证打开后触发条件是否仍成立（例如是否需要已认证用户）/ Re-run C1, C5, U11, B32; report whether the trigger still holds with authentication on (e.g. needs an authenticated user)
  - [ ] 找生产事故或用户报告作旁证 / Find production incidents or user reports as supporting evidence
  - 进度 / Progress: —

- ⬜ **A8. 对 29 个"新"标签做盲复核 / Blind re-check of the 29 "new" labels** — API 或订阅都行 / API or subscription
  - phase 2 里 29 个 case 标为 JIRA 上没有的新问题。新 agent 在看不到原标签时重新查 JIRA 和邮件列表，与原标签比对，报告一致率并列出不一致的 case。回应"新颖性是作者自己判的"。
    29 phase-2 cases are labelled new (not in JIRA). Fresh agents, blind to the labels, search JIRA and the mailing lists again; compare, report the agreement rate, list disagreements. Answers "novelty was judged by the authors".
  - 进度 / Progress: —

- ⬜ **A9. 3–5 次独立重跑 / 3–5 independent re-runs** — 订阅（瓶颈是节点时间）/ subscription (bound by node time)
  - 一组代表性 case，新 agent 从头独立再跑 3–5 次（同一冻结设计），报告多少次给出同一判定、测量值的离散程度。把"一次运行"变成可重复结果。
    For representative cases, fresh agents re-run each 3–5 times from scratch (same frozen design); report how many give the same verdict and the spread of measured values. Turns single runs into repeatable results.
  - 进度 / Progress: —

- ⬜ **A10. 双标注和一致率 / Dual labelling with an agreement rate** — 整改项 9；API 或订阅都行 / item 9; API or subscription
  - [ ] 两个独立会话各自给每个 case 标机制类别、客户端类型、JIRA 匹配 / Two independent sessions each label mechanism class, client type and JIRA match
  - [ ] 算一致率（如 Cohen's κ），列出不一致的 case / Report agreement (e.g. Cohen's κ) and list disagreements
  - [ ] 每个 owner call 都记下严格的字面结果 / Every owner call records its strict literal outcome
  - 与 A8、O7 合起来是对 W6 的系统性回应。/ With A8 and O7, the systematic answer to W6.
  - 进度 / Progress: —

- ⬜ **A11. 根因去重和三个新列 / Root-cause dedup and three new columns** — 整改项 5–6 / items 5–6
  - [ ] 结果表按根因合并变体（回应 W4）；正文报去重数，附录保留变体明细 / Merge variants by root cause (W4); main text reports the deduplicated count, appendix keeps the variants
  - [ ] 新列：触发代价 / New column: trigger cost
  - [ ] 新列：所需最低权限 / New column: lowest privilege needed
  - [ ] 新列：默认堆下是否 OOM（依赖 A6）/ New column: OOM at the default heap (depends on A6)
  - 进度 / Progress: —

- ⬜ **A12. CodeQL 预处理消融的完整运行 / Full run of the CodeQL-preprocessing ablation** — 整改项 10；可走订阅，有 API 额度时可走 API / item 10; can run on the subscription, or on the API once O6 is done
  - [x] 消融设计冻结（`paper/ablation-codeql/DESIGN.md`；1de330cc0）/ Ablation design frozen (1de330cc0)
  - [x] 试点（`paper/ablation-codeql/pilot-2026-12-08.md`）/ Pilot run
  - [ ] 完整运行：约 95 个 agent、约 14.0M token，上限 17.5M（DESIGN D3）。走订阅时分两个用量窗口并避开 A1；走 API 时先提交一小批看余额，再放大 / Full run: ≈ 95 agents, ≈ 14.0 M tokens, cap 17.5 M (DESIGN D3). On the subscription: split over two usage windows, clear of A1; on the API: a small batch first, watch the balance, then scale up
  - [ ] 论文把 CodeQL 改写成"提供可枚举的搜索空间"，如实报告消融结果（试点显示子系统规模上"省 token"不一定成立）/ Paper reframes CodeQL as "an enumerable search space" and reports the ablation honestly (the pilot suggests "saves tokens" may not hold at subsystem scale)
  - 进度 / Progress:
    - 2026-12-08：试点完成。/ Pilot done.
    - 2026-12-08：改为不依赖 O6（pipeline review §6：不动冻结设计时可留在订阅上）。/ No longer waits on O6 (pipeline review §6: it can stay on the subscription when the frozen design is unchanged).

- ⏸ **A13. 消融之后修 CodeQL 的重定位盲区 / After the ablation, fix the CodeQL relocation blind spot** — 整改项 5、10；等 A12 / items 5 and 10; waits on A12
  - CodeQL 看不到重定位（shaded）的库调用，例如 Hadoop、HBase 里重定位的 Guava 缓存上限和 Netty；试点因此漏了 3 项。放在消融之后，以免改动冻结的消融设计。
    CodeQL cannot see relocated (shaded) library calls, e.g. relocated Guava cache limits and Netty in Hadoop and HBase; the pilot missed 3 items for this. Done after the ablation so its frozen design stays unchanged.
  - [ ] 修复 / Fix
  - [ ] 重跑 stage 1，报告新增候选数 / Re-run stage 1, report new candidates
  - [ ] 论文如实写出盲区和修复 / State the blind spot and the fix in the paper
  - [ ] 加按子系统直接读源码作为第二个发现来源 / Add direct per-subsystem source reading as a second discovery source
  - 进度 / Progress: —

- ⬜ **A14. 冻结数字和图 / Freeze the numbers and figures** — 从 2027-01-12 起 / from 2027-01-12
  - [ ] 所有数字只从 `paper/results.py` 生成（严格和宽松两套）/ Every number comes only from `paper/results.py` (strict and lenient)
  - [ ] 图由脚本生成并入库；数据变了就重新生成，不手改 / Figures produced by script and committed; regenerate on any data change, never edit by hand
  - [ ] 最后核对正文每个数字与表格、图一致 / Final check that every number in the text matches the tables and figures
  - 进度 / Progress: —

- ⏸ **A15. 粗判层 pilot / Coarse-judge layer pilot** — pipeline review 改动 4 + 5 前半（整改表第 13 项，W7）；必须走 API，等 O6 / review changes 4 + first half of 5 (remediation row 13, W7); API only, waits on O6
  - 在消融试点范围（165 个 unit）上，用 CodeQL 抽取检查所在方法和操作数声明的局部上下文，每个 unit 单次 API 调用输出结构化粗判（只排序不淘汰），顺带按"约束 × 方法"去重。约 $4。
    On the ablation pilot scope (165 units), extract each check's enclosing method and operand declarations with CodeQL; one API call per unit returns a structured coarse judgement (ranks, never drops), and units pointing at the same check are merged by "constraint × method". About $4.
  - [ ] 写上下文抽取查询和 prompt / Write the context-extraction query and the prompt
  - [ ] 在 pilot 范围上跑 / Run on the pilot scope
  - [ ] 看两件事：5 个可达检查是否都排在前面；送去深读的数量能从 24 降到多少 / Check: are all 5 reachable checks ranked near the top; how far the deep-read count drops from 24
  - 不改动冻结的消融设计（A12）；结果作为论文的改进方向或附加实验。/ Does not change the frozen ablation design (A12); reported as a pipeline improvement or an extra experiment.
  - 进度 / Progress: —
