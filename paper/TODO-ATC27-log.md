# TODO-ATC27 进度日志 / Progress log

*由 [`TODO-ATC27.md`](TODO-ATC27.md) 拆出（2026-12-09）：各项的带日期进度记录原样移到这里，主文件每项只留一行"最新"。*
*Split out of [`TODO-ATC27.md`](TODO-ATC27.md) on 2026-12-09: each item's dated progress entries moved here verbatim; the main file keeps one "Latest" line per item.*

- 每项一节，按编号排列；新记录追加在该节末尾，一条一个 bullet，带日期和 commit 或文件路径。没有小节的项，按编号顺序新建 `## <编号>` 一节。
  One section per item, in number order; append new entries at the end of the item's section, one bullet each, with the date and the commit or file path. For an item with no section yet, add `## <number>` in number order.
- 只追加，不改写旧记录。/ Append only; never rewrite earlier entries.

---

## O1

**周四（12-10）和导师定上报方式 / Thursday (12-10): decide the reporting approach with the advisor**

- 2026-12-10：和导师讨论后决定：投 ATC '27；这些结果按 OOM 问题处理，不当作安全漏洞；通过公开 JIRA 上报；JIRA 上显示的是用户 ID，用不含真名的账号不影响双盲；不等披露期。第一批名单交 A3 重新提议。参考：`paper/upstream-report/security-policies.md`（A4）。/ Decided with the advisor: submit to ATC '27; treat the results as OOM issues, not security vulnerabilities; report through public JIRA; JIRA shows the user ID, so an account without the real name keeps double-blind; no embargo. A3 re-proposes the first wave. Background: `paper/upstream-report/security-policies.md` (A4).
- 2026-12-10：owner 同意 AI 的建议，给渠道加一个例外：在项目自己的安全设置打开后、无凭证仍成立的 5 个 case 走 security@ 私下报告——Cassandra B9、B13（`PasswordAuthenticator` + `CassandraAuthorizer` 下未登录确认）、B19（按代码未认证可达），Hadoop C1（Kerberos 下无凭证 K-T2G 3/3）、B32（Kerberos + SASL 下无凭证，严格 5/6、宽松 5/5）。理由：ASF 和 HBase、Cassandra 的政策要求安全问题先私下报告，这几个在各项目威胁模型之内；公开 JIRA 等于公开未修复、无需认证的 DoS。私下报告同样有开发者回复，W3 证据不受影响。这 5 个按 ASF 流程，修复发布前不公开复现脚本；其余照旧（公开 JIRA、OOM 问题、无披露期）。依据 `paper/upstream-report/security-policies.md` §2。/ Owner accepted the AI's suggestion: exception to the channel — the 5 cases that hold with the project's own security settings on and no credentials (Cassandra B9, B13, B19; Hadoop C1, B32) go privately to security@ (ASF/HBase/Cassandra policies require private reporting; these are inside the threat models; developer replies still count for W3). Their reproductions stay private until a fix release; everything else unchanged.

---

## O3

**随时裁定 HBase stage 4 的 owner call / Rule on HBase stage-4 owner calls as they come**

- 2026-12-08：裁定 42–46、50（见上面"两条规则"）。/ Ruled on 42–46 and 50 (see the two rules above).
- 2026-12-08 23:10：待裁定——54 的三项（客户端堆不足、尚无读数时的第二次冻结；unpooled 分配器 + NMT 仪器；priority-100 updateConfiguration），AI 建议全部接受（后两项在冻结前，严格与宽松数相同）。/ Waiting: order 54's three calls (second freeze after a client-heap defect with no reading; unpooled allocator + NMT instrument; priority-100 updateConfiguration); the AI suggests accepting all three (the last two were before the freeze, so strict = lenient).
- 2026-12-09：规则改变——HBase Phase 1 的 owner call 不再逐个裁定，按严格 + 宽松两套数报告；本项只剩审看"读数后改了 band 或判定映射"的例外（见上面"贯穿全程的规则"）。/ Rule change: HBase phase-1 owner calls are no longer ruled one by one but reported as strict + lenient; this item now covers only reviewing the "band or verdict mapping changed after readings" exceptions (see the rules above).
- 2026-12-08 23:25：已裁定——54 的三项和 56 的 A6（RegionServer 堆 2→8 GiB，读数后改，集群层全部重跑）全部接受；严格读见各结果文件的"Owner ruling"一节。/ Ruled: order 54's three calls and order 56's A6 (RS heap 2→8 GiB after first readings, whole cluster tier re-run) all accepted; strict readings in each results file's "Owner ruling" section.
- 2026-12-09 例外（读数后改设计）/ Exception (design changed after readings): **58** `hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize` — A14 在集群层 attempt a 读数（冻结脚本判 Refuted）后，把冻结的平坦性规则（D'(S) ≥ ½ D'(5000)）限到 S = 20、200；该规则在 S = 1000 与设计自己的预测（0.499×）矛盾，差 0.09 %；band 未改，集群层整层重跑（attempt b，冻结脚本也判 Confirmed）。严格：弱真阳性；宽松：真阳性。/ A14, after cluster attempt a read Refuted under the frozen script, limited the frozen flatness rule (D'(S) ≥ ½ D'(5000)) to S = 20, 200; at S = 1000 the rule contradicted the design's own prediction (0.499×) and missed by 0.09 %; bands unchanged, the whole cluster tier re-ran (attempt b, Confirmed under the frozen script too). Strict: weak true positive; lenient: true positive.

---

## O4

**批准 HBase phase 2 第一波 / Approve HBase phase 2, wave 1**

- 2026-12-08：去掉对 A1 的依赖（整理排程）。/ Dependency on A1 removed (schedule review).
- 2026-12-09：批准 triage 前 10 名 + OC-460（stage-4 o56 的线索）为第 11 名；最多 6 个同时跑、每节点一个、按排名补位；stage 4 不再开新 case，节点给 phase 2；由新开的专用会话执行。o48、o50、o51 的线索也加进候选（OC-461–463）。计划：`experiments/OOM-exp/hbase/wave1-plan.md`。/ Approved the triage top 10 + OC-460 (stage-4 o56 lead) as rank 11; up to 6 at once, one per node, refilled in rank order; stage 4 starts no new cases and its nodes go to phase 2; run by a new dedicated session. The o48, o50, o51 leads were added as candidates too (OC-461–463). Plan: `experiments/OOM-exp/hbase/wave1-plan.md`.

---

## O5

**批准 Kerberos 环境搭建 / Approve the Kerberos setup**

- 2026-12-08：批准，按推荐方案：KDC 用 Hadoop 自带的 `MiniKdc`（普通用户进程，不装 krb5 包、不改 `/etc`），单节点，范围 C1 → B32 → C5（U11 不跑：它的 Kerberos 组只能确认"任意 principal"）。节点 `pc26`：原定 `pc75`，但开工时 A1 刚占用它；`pc26` 空闲、没有其他实验在用。/ Approved as recommended: KDC = Hadoop's own `MiniKdc` (an ordinary user process; no krb5 packages, no `/etc` changes), one node, scope C1 → B32 → C5 (U11 dropped: its Kerberos arm could only confirm "any principal"). Node `pc26`: `pc75` was planned, but A1 had just taken it; `pc26` was idle and used by no other experiment.

---

## O8

**写相关工作 / Write the related work**

- 2026-12-10：AI 做了一轮论文检索（网页、SciSpace、OpenAlex），写成 `paper/related-work/README.md`：按五组列候选（LLM agent 找 bug 并执行验证；LLM + 静态分析；资源、配置与分布式系统；OOM 与资源耗尽；基准），每篇一行，标出和我们的区别、威胁程度、事实来源（摘要或 AI 记忆，未读全文）；必须比较的 8 篇短名单；6 条定位建议（owner 决定）；待办：读最接近的 5 篇全文、补第二轮检索（经典分布式 bug 研究等）。owner 下一步：选比较对象和定位。/ One search round written up in `paper/related-work/README.md`: candidates in five groups, one line each with the difference from us, threat level and source of the facts (snippets or AI memory, no full texts); an 8-paper must-compare shortlist; 6 positioning suggestions for the owner; open: read the 5 closest papers in full, a second search round. Next for the owner: choose the comparison set and positioning.
- 2026-12-10：第二轮（AI）：gigiprofiler、ScaleLens、AnyPoC、IRIS、KNighter 各由一个新 agent 读全文，按页码核对后改写各行。更正：KNighter 是 30 个 CVE（不是 16）；AnyPoC 的判据是 LLM 按报告选定的二值信号，不是固定的崩溃/sanitizer；IRIS 只引 v3/ICLR 数字；ScaleLens 已被 IEEE TSE 接收，其"334 个已确认"是作者人工检查的代码片段，开发者确认 27 个中 5 个；gigiprofiler 只做 C/C++ 上已复现的性能诊断，威胁降为低。补三组检索（经典分布式 bug 研究；过载/准入控制与内存记账；Java 缺失检查与资源耗尽检测），新增 F、G、H 三组。新的高威胁项：SmartConf（ASPLOS '18，HBase 按条数的 RPC 队列上限在旧默认和修补后的默认下都 OOM）、DR.D（USENIX Security '25，Java Web 容器中客户端驱动的 OOM，只读了摘要）；修复方案（A18）方面：ITask（SOSP '15）以及 Elasticsearch 父断路器、Kafka KIP-72、Cassandra 原生协议字节限额，节点级按字节准入已有先例。Atropos 升为中高。未找到把"文档化的上限不约束内存"作为缺陷类别的工作。定位建议改为 8 条（新增：正面回应 SmartConf 和 ScaleLens；修复方案的声明收窄）。待办：读 DR.D、VulCloud、Retro、SafeLoad 全文，核对 SmartConf 图 6 的堆设置和 Xu et al. JSS 的年份。文件：`paper/related-work/README.md`。/ Round 2 (AI): the 5 closest papers read in full by fresh agents and their rows rewritten with page-checked facts. Corrections: KNighter 30 CVEs (not 16); AnyPoC's oracle is a binary signal an LLM picks per report; IRIS cited by v3/ICLR numbers only; ScaleLens accepted to IEEE TSE, its "334 confirmed" are author-inspected fragments, 5 of 27 reports developer-confirmed; gigiprofiler is C/C++ performance diagnosis, threat lowered to low. Three more search topics added as groups F, G, H. New high-threat rows: SmartConf (HBase count-based RPC queue limit OOMs at old and patched default), DR.D (client-driven OOM in Java web containers, abstract only); for the fix (A18), ITask and production byte accountants (Elasticsearch parent breaker, Kafka KIP-72, Cassandra native-protocol byte limits). Atropos raised to medium-high. No work found that treats "a documented limit that does not bound memory" as a defect class. Positioning suggestions now 8 (new: meet SmartConf and ScaleLens head-on; scope the fix claim narrowly). Open: read DR.D, VulCloud, Retro, SafeLoad; check SmartConf Fig. 6 heap settings and the JSS year of Xu et al.
- 2026-12-10：第三轮（AI）：DR.D、VulCloud、Retro、SafeLoad 各由一个新 agent 读全文。DR.D 由高降为中高：和我们的"无保护累积"重叠，但它的模型认为有容量检查就不会耗尽内存，验证时堆设为 2 GB、处理器手工开启，只考虑恶意客户端；VulCloud 降为低（安全研究，ChinaXiv 标为会议拒稿，OOM 只有 4 例，其 Memory 类是内存破坏）；Retro 不统计内存（只限速 CPU、磁盘、网络、锁、线程池、队列，§7 把内存列为局限），不抢先字节记账器；SafeLoad 是 C++ OLAP 引擎上的 ML 预测加改道，低。另核对：SmartConf 的 HB3813 OOM 是对 495 MB 内存约束、旧 HBase、JVM 1.7；Xu et al. JSS 是 2017 年。owner 在会话中同意定位建议第 3 条（正面回应 SmartConf 和 ScaleLens）和第 4 条（收窄修复方案的说法），尚未写入 PAPER-PLAN §6。文件：`paper/related-work/README.md`。/ Round 3 (AI): DR.D, VulCloud, Retro, SafeLoad read in full by fresh agents. DR.D lowered from high to medium-high (overlaps our accumulation class, but its model assumes a capacity check prevents exhaustion; validated at a 2 GB heap with hand-enabled handlers; malicious clients only); VulCloud lowered to low (security study, conference-rejected preprint, 4 OOM cases, its Memory category is corruption); Retro does not track memory (rate control only; memory a stated limitation), so it does not pre-empt a byte accountant; SafeLoad is ML prediction and rerouting in a C++ OLAP engine, low. Also checked: SmartConf's HB3813 OOM is against a 495 MB constraint on old HBase / JVM 1.7; Xu et al. JSS is 2017. Owner agreed in chat to positioning points 3 (meet SmartConf and ScaleLens head-on) and 4 (scope the fix claim narrowly); not yet in PAPER-PLAN §6.

---

## O12

**2027-01-05 决定 HBase 在论文里的定位 / On 2027-01-05, decide HBase's role in the paper**

- 2026-12-09：owner 提前决定（与 AI 讨论时）：HBase 写进主结果（Phase 2 wave 1 已有真阳性，"到 01-05 仍无真阳性"的前提不再成立）；Hadoop 缺失的 token 数用 HBase 的数据估算，只需数量级，允许误差。/ Decided early by the owner (in a session with the AI): HBase goes into the main results (phase 2 wave 1 has true positives, so the "none by 01-05" premise no longer applies); Hadoop's missing token figure is estimated from HBase's data, order of magnitude only, error allowed.
- 2026-12-09：owner 改定：论文不提 token 数，包括 Hadoop 的估算和 HBase 的实测。原因：Hadoop 只能估算、误差 2–3 倍；A16 又发现 HBase 日志里的"token"是最终上下文大小而非消耗，估算的依据不成立。HBase 仍写进主结果。PAPER-PLAN §3、§4 已改。/ Revised by the owner: the paper does not mention token counts, neither Hadoop's estimate nor HBase's measurement. Reason: Hadoop only had a 2–3× estimate, and A16 found the HBase log's "tokens" were final context size, not consumption, so the estimate had no basis. HBase stays in the main results. PAPER-PLAN §3, §4 updated.

---

## O13

**不报 token 之后，论文怎么报流水线成本 / With no token counts, how the paper reports pipeline cost**

- 2026-12-09：O12 改定（论文不报 token）后新增。两个待定问题：是否用天数和改动行数代替；CodeQL 消融（A12）不用 token 时怎么报成本。owner 之后决定。/ Added after O12's revision (no tokens in the paper). Two open questions: report days and lines changed instead; how the CodeQL ablation (A12) reports cost without tokens. The owner decides later.

---

## A1

**完成 HBase stage 4（42–112），含 42/45 的 attempt 2 / Finish HBase stage 4 (orders 42–112), including attempt 2 of 42 and 45**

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
- 2026-12-09 23:36：owner 同意重新开始（"开始吧"）：A5、A7 已完成，节点空闲。第三轮会话（协调者在 node0）：worker 提示词去掉 pc63、加入严格/宽松三个 filing 字段（旧版存为 `PROMPT-s4.before-2026-12-09-session3.txt`）；节点 pc75、pc99、pc72、pc82，上限 4 个 worker（pc89、pc91 给 A17，pc85 留给 A18）。顺序：wave-1 候选的来源 76（OC-288）、82（OC-314、309）、101（OC-411）先跑（其余 wave-1 来源 48、49、52、56、60 已跑，64 已跑），然后 66 起按顺序。/ Owner go ("start"): A5 and A7 done, nodes idle. Third session (coordinator on node0): worker prompt without pc63 and with the three strict/lenient filing keys (old prompt kept); nodes pc75, pc99, pc72, pc82, at most 4 workers (pc89, pc91 to A17, pc85 kept for A18). Order: wave-1 sources 76 (OC-288), 82 (OC-314, 309), 101 (OC-411) first (the other wave-1 sources 48, 49, 52, 56, 60, 64 already ran), then from 66 in order.
- 2026-12-10 00:20：101（OC-411 来源）入库：真阳性，严格 = 宽松，带旁路（指定列的 Get 和并行 seek 只在 `next()` 处被拦）；82（OC-314、309 来源）入库：真阳性，严格 = 宽松（发现：每个被拒的 action 带约 750 B 堆栈，响应随批量增长而非随 L）。已跑 67/112。pc72 接 67、pc99 接 68。/ 101 (source of OC-411) filed: TP, strict = lenient, with a bypass (explicit-column Gets and parallel seek stopped only at next()); 82 (source of OC-314, 309) filed: TP, strict = lenient (finding: each refused action carries a ≈ 750 B stack trace, response grows with the batch, not L). 67/112 run. pc72 takes 67, pc99 takes 68.
- 2026-12-10：76（OC-288 来源）入库：真阳性，严格 = 宽松（发现：上限只按单个 cell，每个追加版本在 flush 前都留在 memstore 和 WAL，1.5 MB 的 cell 占 113 MB）。wave-1 来源全部跑完（子项勾掉）。已跑 68/112；pc75 接 69。/ 76 (source of OC-288) filed: TP, strict = lenient (finding: the cap is per cell; every appended version stays in memstore and WAL until flush, 113 MB for one 1.5 MB cell). All wave-1 sources run (sub-item ticked). 68/112 run; pc75 takes 69.
- 2026-12-10：66 入库：宽松 TP、严格弱 TP（集群层带 C0 用启动后读的堆上限预测池大小 343 ± 1，服务器日志是 353；按服务器建池时记录的全局 memstore 上限判，五个 P 全对；不算"读数后改设计"）。filing 脚本按旧规则加了 retry 第 12 行，因 Phase 1 冻结已删去，worker 提示词改为 retry = null。发现：同样的 2 GiB 启动五次，全局 memstore 大小各不相同（762.6–785.8 MiB）。pc82 上有 HBase phase 2 B3 会话留下的两个轮询循环（约 23 小时，只 sleep），未动，告知 owner。已跑 69/112；pc82 接 70。/ 66 filed: lenient TP, strict weak TP (cluster band C0 predicted pool size 343 ± 1 from a heap max read after start-up, the server logged 353; judged on the logged global memstore limit it holds at all five P; not a 'design changed after readings' case). The filing script added retry row 12 under the old rule; removed (phase 1 frozen), worker prompt now sets retry = null. Finding: five identical 2 GiB boots gave five global memstore sizes (762.6–785.8 MiB). Two polling loops left on pc82 by the HBase phase-2 B3 session (≈ 23 h, sleep only) were not touched; reported to the owner. 69/112 run; pc82 takes 70.
- 2026-12-10：68 入库：真阳性，严格 = 宽松（发现：堆调节器调低上限时被移出池的 chunk 泄漏，之后调高不再回填；一次降/升后保留的堆超过之前的峰值需求，上游候选，只在非默认调节器开启时）。pc99 接 71。/ 68 filed: TP, strict = lenient (finding: a tuner decrease leaks the chunks it removes from the pool and a later raise does not refill it; after one down/up cycle the kept heap exceeded the earlier peak demand, upstream candidate, non-default tuner only). pc99 takes 71. 已跑 70/112。/ 70/112 run.
- 2026-12-10：67 入库：真阳性，严格 = 宽松（发现：调低上限后池的 created 计数停在旧值）。pc72 接 72。/ 67 filed: TP, strict = lenient (finding: after a tune-down the pool's created count stays at the old value). pc72 takes 72. 已跑 71/112。/ 71/112 run.
- 2026-12-10：69 入库：真阴性（不限制），严格 = 宽松（发现：堆调节器调低池上限时被裁掉的 chunk 仍存活，调用中的 chunk 也泄漏；池的 chunk 计数只增不减；每个池的统计线程从不关闭）。pc75 接 73。/ 69 filed: TN (does not cap), strict = lenient (findings: chunks trimmed by a tuner decrease stay live, in-use chunks leak too; the pool's chunk count never decreases; each pool's stats executor is never shut down). pc75 takes 73. 已跑 72/112。/ 72/112 run.

---

## A2

**measure-lib：真实守护进程检查，并接入 worker 提示词 / measure-lib: real-daemon checks, then wire it into the worker prompt**

- 2026-12-08：完成（fd84803f6）。/ Done (fd84803f6).

---

## A3

**起草第一批 8 份上报 / Draft the first wave of 8 reports**

- 2026-12-10：O1 已定（公开 JIRA、按 OOM 问题报告），解除等待；第一批名单按此重新提议。/ O1 decided (public JIRA, OOM issues); unblocked; the first wave is re-proposed on that basis.
- 2026-12-10：O1 加例外后，草稿分两类：B9、B13、B19、C1、B32 写成 security@ 私下报告（可附复现脚本；B13、B19 在报告里引用已有 issue，不在公开 issue 下补复现）；其余写成公开 JIRA 的 OOM 问题（不附无凭证 case 的利用代码）。/ After the O1 exception, drafts come in two kinds: B9, B13, B19, C1, B32 as private security@ reports (reproduction attached; B13 and B19 cite their existing issues instead of commenting on them publicly); the rest as public-JIRA OOM issues.

---

## A3

**起草第一批 8 份上报 / Draft the first wave of 8 reports**

- 2026-12-09：每份一个新 agent，只读该 case 的文件（`drafts/BRIEF.md`）；全部源码行在固定版本核对。私下 security@：Cassandra B9、B13、B19，Hadoop B32、C1；公开 JIRA：Cassandra 伪造节点（B31、B30、U18 合一份）、Hadoop C5、U11。正文已扫描姓名、主机、路径和内部标签，无。改正两处：B19 开认证一组有 1/1 实测（不是"代码推断"）；C1 的 HADOOP-9441 仍开放，已发布的是 HADOOP-9676 的单帧上限。共性待定问题在 `drafts/README.md`。owner 确认仓库为私有后入库。/ One fresh agent per report (`drafts/BRIEF.md`); source lines checked at the pinned tag. Private: B9, B13, B19, B32, C1; public JIRA: forged peer (B31+B30+U18), C5, U11. Bodies scanned for identity leaks: none. Fixed: B19 auth-on arm run 1/1; C1's shipped fix is HADOOP-9676. Shared questions in `drafts/README.md`. Committed after the owner confirmed the repository is private.
- 2026-12-09：结果按 OOM 问题而非安全漏洞上报后，公开 JIRA 部分的目的变为争取开发者确认"是新的、值得修的 bug"（W3），选法改为：`new`、普通登录或任意用户名即可单独触发、有文档声称限制这块内存却没限制住。9 个替换候选（HBase B1、B3；Hadoop U2、U4；Cassandra U17、R13、B12、B28、R20）每个一个新 agent 按七项核对并起草一页版公开 JIRA（`drafts/BRIEF-public-1b.md`），正文扫描无身份泄露。建议公开第一波：HBase B1、B3，Hadoop U4，加原有 C5；U11 和伪造节点那份移到第二波；Cassandra 登录类 case 需先在出厂 31,744 MiB 堆下补跑才够格。顺带发现两条未核查线索（HBase SASL 前帧上限、Cassandra `system_traces` 可读）。owner 在 O2 决定。/ With OOM-issue framing, the public part now aims at developer confirmation (W3); 9 replacement candidates vetted on seven criteria and drafted as one-pagers (`drafts/BRIEF-public-1b.md`); proposed public first wave: HBase B1, B3, Hadoop U4, plus C5; U11 and the forged-peer report to wave 2; Cassandra login-role cases need a run at the shipped 31,744 MiB heap first. Two unchecked leads noted. Owner decides in O2.

- 2026-12-10：第二批核对（owner 同意）：已在出厂默认堆下 OOM 的 6 个——Cassandra B16、U2，Hadoop S1、U31、C7，HBase U5，各起草一页版（U2 为 security@，建议与 B9 合并）。建议第一波更新为：security@ B13、B9+U2、C1、B32（B19 在出厂堆下 A17 补跑不 OOM，待 owner 定）；公开 JIRA HBase B1、B3，Hadoop C5、U4、S1（含 B30）、U31，Cassandra B16（R20 补跑通过则加入）。见 `drafts/README.md` 末节。/ Second batch vetted (cases already OOM at the shipped heap): B16, U2, S1, U31, C7, HBase U5; proposed first wave updated (see `drafts/README.md`); B19 does not OOM at the shipped heap (A17), owner to decide.
---

## A4

**读各项目的安全政策页 / Read each project's security-policy page**

- 2026-12-08：`paper/upstream-report/README.md` §4 已写 ASF 的通用规则（私下报给项目或 ASF 安全团队），各项目页面还没逐个读。/ `paper/upstream-report/README.md` §4 has the general ASF rule (report privately to the project or ASF security team); the per-project pages are not read yet.
- 2026-12-09：三个项目的安全政策读完（ASF、Hadoop、HBase、Cassandra 页面），写成 `paper/upstream-report/security-policies.md`：报告地址、是否私下、威胁模型、DoS 与不安全配置是否在范围内、时间线，以及对第一批 8 份的影响。要点：HBase 的 Security Model 和 Cassandra 的 security-model.adoc 都把"需要关闭认证/不安全配置"的报告排除在外；Cassandra 的伪造 internode 对端在 mTLS 下不成立；ASF 和三个项目都没有承诺回复时间或披露期。/ Security policies read (ASF, Hadoop, HBase, Cassandra) and summarised in `paper/upstream-report/security-policies.md`: addresses, private reporting, threat models, whether DoS and insecure configurations are in scope, timelines, and the effect on the first wave of 8. Key points: the HBase Security Model and Cassandra security-model.adoc exclude reports that need authentication off or an insecure configuration; the Cassandra forged internode peer does not hold under mutual TLS; neither the ASF nor the three projects promise a response time or embargo length.

---

## A5

**HBase phase 2 第一波 / HBase phase 2, wave 1**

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

---

## A6

**W1：用出厂默认堆重跑 / W1: re-run at the shipped default heap**

- 2026-12-08：并入 A11（排程整理）。/ Merged into A11 (schedule review).

---

## A7

**W2：开安全认证重跑 C1、C5、U11（B32 只补有 KDC 的一组）/ W2: re-run C1, C5 and U11 with security on (B32: only the arm with a KDC)**

- 2026-12-08：范围缩小（B32 已部分覆盖）。/ Scope narrowed (B32 partly covered already).
- 2026-12-09：`pc26` 上的 Kerberos kit（MiniKdc；Kerberos、授权、块令牌、SASL 传输保护、HTTPS；冒烟 5/5；`experiments/OOM-exp/hadoop/kerberos/`）。设计和分析脚本都在计数运行前冻结。**C1** 确认：无凭证、SASL 认证字节，K-T2G 3/3（k = 15，NameNode 退出），K-NONE 1/1 被拒。**B32**：SASL 第一步无凭证 OOM，严格 5/6（未确认），owner call 1（一次攻击者 OOM 没有栈，冻结脚本判 False）若接受则宽松 5/5 确认；DataNode 6/6 退出。**C5** 确认"任意用户名"：普通 principal alice K-ANY 3/3（k = 116），无凭证 K-NOCRED 1/1 在分配前被拒。见各 `stage3b-client-trigger/<case>.md` 的 "Kerberos arm" 节。/ Kerberos kit on `pc26` (MiniKdc; Kerberos, authorization, block tokens, SASL data-transfer protection, HTTPS; smoke 5/5; `experiments/OOM-exp/hadoop/kerberos/`). Designs and analysis scripts frozen before the counted runs. **C1** confirmed: no credential, SASL auth byte, K-T2G 3/3 (k = 15, NameNode exits), K-NONE 1/1 refused. **B32**: SASL step-1 OOM with no credential, strict 5/6 (not confirmed); owner call 1 (one attacker OOM printed without a stack, read as False by the frozen script) would make it 5/5 confirmed (lenient); DataNode exited 6/6. **C5** confirmed "any user name": ordinary principal alice K-ANY 3/3 (k = 116), no-credential K-NOCRED 1/1 refused before the allocation. See the "Kerberos arm" section of each `stage3b-client-trigger/<case>.md`.
- 2026-12-09：owner 接受 B32 的 owner call 1：宽松 5/5 确认，严格仍为 5/6（两套都报告）；`_INDEX.md` 的 C1、C5、B32 3-b 格写入 Kerberos 结果；`pc26` 上的运行数据（25 GB）和 Hadoop 编译结果（7 GB）按 owner 要求删除。/ Owner accepted B32 owner call 1: lenient 5/5 confirmed, strict stays 5/6 (both reported); the C1, C5 and B32 stage-3-b cells of `_INDEX.md` carry the Kerberos results; `pc26` run data (25 GB) and Hadoop build (7 GB) deleted at the owner's request.
- 2026-12-09：旁证检索完成（C1、C5、B32、U11 各一个新 agent，只读，查询只含技术词）。判定标准见 `experiments/OOM-exp/hadoop/stage3-jira-check/README.md` 末节（T1 计入；T1? 列出不计；T2 类别级单列不计，owner 交 AI 决定）。**C1** 有 T1 旁证，但都在单帧上限（HADOOP-9676）之前、都是单个超大声明长度，无 Kerberos 集群的报告；**C5、B32、U11** 在 T1 都没有旁证。B32：外来流量确实会打到 DataNode 传输端口（含一个 Kerberos + SASL 集群），但都在 `vintPrefixed` 之前的版本号或 SASL magic 检查处被拒，触发需要手工构造的报文头。U11：大诊断信息在生产中常见，但表现为 ZooKeeper 状态存储失败而非 RM 堆。见 `stage3-jira-check/<case>-incidents.md`。 / Corroboration search done (one fresh agent each for C1, C5, B32, U11; read only, queries with technical terms only). Criteria in the last section of `experiments/OOM-exp/hadoop/stage3-jira-check/README.md` (T1 counted; T1? listed, not counted; T2 class-level, listed separately and not counted, decided by the AI at the owner's request). **C1** has T1 corroboration, all from before the per-frame cap (HADOOP-9676) and each a single huge declared length, none from a Kerberos cluster; **C5, B32, U11** are not corroborated at T1. B32: foreign traffic does reach the DataNode transfer port (one cluster with Kerberos + SASL), but it is refused at the version or SASL magic check before `vintPrefixed`, so the trigger needs a hand-crafted header. U11: large diagnostics are common in production but surfaced as ZooKeeper state-store failures, not RM heap. See `stage3-jira-check/<case>-incidents.md`.

---

## A8

**对 29 个"新"标签做盲复核 / Blind re-check of the 29 "new" labels**

- 2026-12-08：并入 A10（排程整理）。/ Merged into A10 (schedule review).

---

## A9

**独立 agent 重跑（缩小版）/ Independent-agent re-runs (reduced)**

- 2026-12-08：从"每个 3–5 次"缩为上面的规模（排程整理）。/ Reduced from "3–5 times each" to the scale above (schedule review).

---

## A10

**双标注和一致率 / Dual labelling with an agreement rate**

- 2026-12-08：并入 A8；删去与现行规则重复的子项（排程整理）。/ A8 merged in; the sub-item that repeated a standing rule removed (schedule review).

---

## A11

**根因去重和三个新列 / Root-cause dedup and three new columns**

- 2026-12-08：并入 A6；补跑部分有节点优先权（排程整理）。/ A6 merged in; its runs have node priority (schedule review).
- 2026-12-09：（1）根因去重扩到 HBase：`paper/upstream-report/candidates.py` 读三个系统，新增 HBase 权限级别（无授权 / 表读写 / 建表）和 `known-wontfix / by design` 的处理；HBase 10 个 case 逐对核对后不合并（证据写在 `ROOT` 注释里）；修复无分组行前缀冲突（HBase 与 Hadoop 都用 "H-"）。（2）默认堆一列初稿：`paper/a11-columns/default-heap.py` 生成 `default-heap-draft.md`，84 行中 34 行标 "check"。（3）发现：Cassandra 5.0.9 `cassandra-env.sh` 在 G1（出厂 `jvm11-server.options:63`）下的堆上限是 31,744 MiB，15,872 MiB 只在 CMS 下；`experiments/measure-lib/systems.json` 的值有误，许多 Cassandra "默认堆"读数实际跑在 15,872 MiB，待 owner 决定如何处理。/ (1) Dedup extended to HBase in `candidates.py` (HBase privilege tiers, wontfix action; no HBase merges, evidence in `ROOT` comments; fixed the "H-" prefix clash). (2) Default-heap column drafted (`paper/a11-columns/`), 34 of 84 rows marked "check". (3) Found: Cassandra 5.0.9 caps the heap at 31,744 MiB under G1 (shipped), 15,872 MiB only under CMS; `systems.json` is wrong and many Cassandra "default-heap" readings ran at 15,872 MiB; owner to decide.
- 2026-12-09：待 owner 决定（已加为 A11 子项）：`candidates.py` 按括号里最低的权限级别排序，忽略其中的前提——B11 记为"无授权"（只在 RS 堆 ≲ 5 GiB 或全局 memstore 阻塞写入时成立），S8 记为"表写权限"（只在已有 region × family 布局时成立，否则需建表权限）。问题：这类有前提的级别是否提高一级。/ Pending owner decision (added as an A11 sub-item): `candidates.py` ranks by the lowest privilege in the bracket and ignores its conditions: B11 as no grant (only at RS heap ≲ 5 GiB or with writes blocked by the global memstore), S8 as table writer (only given an existing region × family layout, else table creator). Question: rank such conditional levels one tier higher?
- 2026-12-10：owner 与导师决定按 OOM 问题而非安全漏洞处理后，"出厂默认 vs 安全配置"不再是论文定位问题；但为回应 W2（真实部署是否会发生）保留一列"开认证后是否仍成立"，已加为子项。HBase 的 Kerberos 补跑降为可选（PAPER-PLAN §5）。/ With the results treated as OOM issues rather than vulnerabilities, "default vs secure config" is no longer a framing question; a "still holds with authentication on" column is kept to answer W2 (would it happen in real deployments), added as a sub-item. The HBase Kerberos runs become optional (PAPER-PLAN §5).

- 2026-12-10：owner 同意（上报会话的建议）：默认堆按机器内存规格报告——出厂堆随内存变化，每个 case 报"出厂配置下仍 OOM 的最大内存规格"，配合触发代价列；"只有 GC 停顿"单独一类；未在默认堆跑过的 case 按换算归组，不全部补跑。起因：替换候选核对显示 Cassandra 登录类 case 多只在 2–16 GiB 手设堆下证明过 OOM（`paper/upstream-report/drafts/README.md`）。/ Owner agreed: report the default heap by machine size (largest RAM at which shipped defaults still OOM), with the trigger-cost column; GC-stall-only a separate class; unrun cases grouped by the mapping. Prompted by the replacement-candidate vetting (Cassandra login-role cases shown only at hand-set 2–16 GiB heaps).
- 2026-12-10：owner 定：有前提的权限级别提高一级。`candidates.py` 新增 RAISED（HBase B11：无授权只在 RS 堆 ≲ 5 GiB 或全局 memstore 阻塞写入时成立；S8：表写权限只在已有布局时成立），排序按高一级计，标签注明"conditional"；第一波建议名单不受影响。/ Owner: conditional privilege levels ranked one tier higher; `candidates.py` RAISED (HBase B11, S8), label marked conditional; the first-wave proposal is unaffected.
---

## A12

**CodeQL 预处理消融的完整运行 / Full run of the CodeQL-preprocessing ablation**

- 2026-12-08：试点完成。/ Pilot done.
- 2026-12-08：改为不依赖 O6（pipeline review §6：不动冻结设计时可留在订阅上）。/ No longer waits on O6 (pipeline review §6: it can stay on the subscription when the frozen design is unchanged).

---

## A13

**CodeQL 重定位盲区：截稿前量化并写明，修复推迟 / CodeQL relocation blind spot: quantify and state it before the deadline, fix later**

- 2026-12-08：修复和第二发现来源推迟到截稿后（排程整理）。/ Fix and second discovery source deferred past the deadline (schedule review).

---

## A15

**粗判层 pilot / Coarse-judge layer pilot**

- 2026-12-08：推迟到截稿后（排程整理：截稿前 6 周不开发新的流水线层）。/ Deferred past the deadline (schedule review: no new pipeline layer six weeks before the deadline).
- 2026-12-09：owner 提议改进 stage 2：看入口附近的代码，并把分档改为预测成功概率的多个挡位，stage 3 不变；目标是减少送进 stage 3 的假候选。AI 纠正前提（现在的 stage 2 只读一行文字、不读源码，花费集中在 stage 3），赞同方向。方案：不替换 (a)，在 A12 加 (a2)；按召回率随 stage-3 agent 数的曲线比较；先做回顾性检验。AI 补充：stage-4 样本正负失衡且都来自 A 档，建议加 S-nfs3 的 165 个单元（全档、已有参考集 R）做排序检验，不需要 stage 3。全文 `paper/ablation-codeql/stage2-redesign-2026-12-09.md`；是否提前、是否加 (a2) 待 owner 决定。/ Owner proposed improving stage 2 (code around the entry, probability tiers, stage 3 unchanged) to cut false candidates sent to stage 3. AI corrected the premise (stage 2 reads row text only; cost is in stage 3) and agreed with the direction: keep (a), add (a2) to A12, compare recall against stage-3 agents, retrospective check first. AI added: the stage-4 sample is lopsided and all band A; add S-nfs3's 165 units (all bands, R known) as a ranking test with no stage 3. Full text in `ablation-codeql/stage2-redesign-2026-12-09.md`; owner to decide.

---

## A16

**HBase 可移植性日志记到 Phase 2 结束 / Keep the HBase portability log through phase 2**

- 2026-12-08：日志已覆盖 stage 1–5；stage 4 和 Phase 2 继续记。/ The log covers stages 1–5; stage 4 and phase 2 continue.
- 2026-12-09：O12 决定 Hadoop token 数按 HBase 各 stage 的单位用量（stage 3 每个 case 文件、stage 4 每个 case、stage 5 每次阅读）乘以 Hadoop 的工作量估算数量级。发现：HBase Phase 2 wave 1（11 个 case）的 token 用量还没有记入 `portability-log.md`，需要补记，否则 Phase 2 的可移植性数据缺失。/ O12: Hadoop's token figure is estimated from HBase's per-unit usage (stage 3 per case file, stage 4 per case, stage 5 per read) times Hadoop's workload. Found: HBase phase-2 wave-1 tokens (11 cases) are not in `portability-log.md` yet; they need recording, or the phase-2 portability data is missing.
- 2026-12-09：Hadoop token 估算写入 `experiments/capacity-enforcement-exp/hadoop/token-estimate.md`：HBase 各 stage 单位用量（中位数和范围）× Hadoop 的实际工作量（从数据文件计数）；Phase 1 两倍误差内，Phase 2 三倍误差内（HBase Phase 2 无实测，用最接近的 Phase 1 阶段推算，较弱）；文件末尾有论文可用的一段话。/ Hadoop token estimate in `hadoop/token-estimate.md`: HBase per-unit usage (median and range) × Hadoop's counted workload; phase 1 within 2×, phase 2 within 3× (no HBase phase-2 measurement, bracketed from the nearest phase-1 stages, weaker); ends with a paragraph for the paper.

- 2026-12-09：补记 HBase Phase 2 wave 1 的 token（A16 的缺口）：会话节点上保存了 2026-12-06 以后所有会话及其子 agent 的记录，新脚本 `experiments/capacity-enforcement-exp/hbase/transcript-tokens.py` 从中逐条累加用量，结果写入 `experiments/OOM-exp/hbase/token-usage.md`（按 stage 和按 agent，44 个 agent + 协调会话），`hbase/portability-log.md` 加一行。发现：Agent 工具报告的 `totalTokens`（portability log 一直记的"token"）等于 agent 最后一次调用的上下文大小，不是消耗量（两个 agent 核对完全相等）；实际消耗（不含缓存读取或含缓存读取）大一到两个数量级。因此 `hadoop/token-estimate.md` 的倍率不代表成本，已在文件开头加警告；HBase Phase 1 可用同一脚本重新实测，Hadoop 不行（早于 12-06，无记录）。/ Recorded HBase phase-2 wave-1 tokens (A16's gap): the session node keeps every session's and sub-agent's transcript since 2026-12-06; the new `transcript-tokens.py` sums the usage, results in `OOM-exp/hbase/token-usage.md` (by stage and by agent), one row added to `hbase/portability-log.md`. Found: the Agent tool's `totalTokens` (the "tokens" the portability log has always recorded) equals the agent's last-call context size, not consumption (checked equal on two agents); actual consumption is one to two orders of magnitude larger. So the rates in `hadoop/token-estimate.md` do not represent cost (warning added at its top); HBase phase 1 can be re-measured with the same script, Hadoop cannot (before 12-06, no transcripts).
- 2026-12-09：O12 改定后不再重测 HBase Phase 1 的 token；`hadoop/token-estimate.md` 标为不用于论文；portability log 继续记改动和用时。/ After O12's revision HBase phase-1 tokens are not re-measured; `hadoop/token-estimate.md` marked as not used in the paper; the portability log keeps recording changes and time.

---

## A17

**改正 Cassandra 出厂默认堆并补跑关键 case / Correct Cassandra's shipped default heap and re-run key cases**

- 2026-12-09：A11 默认堆初稿（`paper/a11-columns/default-heap-draft.md`）发现 `systems.json` 的 Cassandra 默认堆（15,872 MiB）有误；对照 `cassandra-src`（cassandra-5.0.9）核实：`cassandra-env.sh:53-56` 在未用 CMS 时上限为 31,744 MiB，`jvm11-server.options:63` 出厂启用 G1。owner 决定：改正配置、如实标注已有读数、只补跑关键 case；三项都做，但暂不开始。/ A11's default-heap draft found the Cassandra default heap in `systems.json` (15,872 MiB) wrong; checked against `cassandra-src` (cassandra-5.0.9): `cassandra-env.sh:53-56` caps at 31,744 MiB without CMS and `jvm11-server.options:63` ships G1. Owner decision: correct the config, label existing readings, re-run only key cases; all three, not started yet.
- 2026-12-09 23:40：开始（owner "开始吧"）。（1）`experiments/measure-lib/systems.json` 的 Cassandra 默认堆改为 31,744 MiB（G1）/ 15,872 MiB direct，FLOWCHART 改动日志一行。（2）`paper/a11-columns/default-heap.py` 新增"Default run at"列：默认堆读数只在 15,872 MiB 的行标"15,872 MiB only: below the shipped default"（共 10 行，类别不变），重新生成 `default-heap-draft.md`。（3）关键 case 补跑：B19、B13（第一批上报）、R22、U15、B23、B25（OOM 只在 15,872 MiB 读到）；B9、B29（15,872 MiB 下不 OOM，堆更大不会更早 OOM）、B21、U13（mixed）不跑；每个 case 一个新 agent，D-T ×3 + D-C ×1，设计冻结；B19 在 pc89、B13 在 pc91 先跑。说明 `experiments/OOM-exp/cassandra/default-heap/README.md`。/ Started. (1) systems.json corrected (31,744 MiB heap under G1, 15,872 MiB direct), FLOWCHART change-log line. (2) default-heap.py adds a "Default run at" column: rows whose only default run is 15,872 MiB are labelled below the shipped default (10 rows, category unchanged); draft regenerated. (3) Key re-runs: B19, B13 (first-wave reports), R22, U15, B23, B25 (OOM read only at 15,872 MiB); not B9, B29 (survive at 15,872 MiB), B21, U13 (mixed); one fresh agent per case, D-T ×3 + D-C ×1, frozen design; B19 on pc89 and B13 on pc91 first. Plan in the README.
- 2026-12-09：B19 在 31,744 MiB（出厂 G1）下 D-T 0/3、D-C 0/1，类别"不 OOM"：单帧最多请求 2³¹−3 B，1.9 GiB 数组在大堆里放得下，只在 2 GiB 级堆上 OOM；README 里"15,872 MiB 下 OOM"来自 stage 2 的诊断臂 `S_vm`（VM 上限错误），不是 T2。影响 B19 的上报措辞（A3/O2）。下一个：R22（pc89）。/ B19 at 31,744 MiB (shipped G1): D-T 0/3, D-C 0/1, no – survives: one frame asks at most 2³¹−3 B, so the 1.9 GiB array fits and the OOM is 2 GiB-class only; the README's '15,872 MiB OOM' came from stage 2's diagnostic S_vm arm (VM-limit error), not T2. Affects the wording of the B19 report (A3/O2). Next: R22 (pc89).
- 2026-12-10：B13 在 31,744 MiB 堆 / 15,872 MiB direct 下 D-T 3/3 直接内存 OOM（285 s，首个错误与 stage 2 相同），D-C 0/1，类别"是"；终点是 direct，direct 上限两种堆下相同，所以结果不变。下一个：U15（pc91）。/ B13 at 31,744 MiB heap / 15,872 MiB direct: D-T 3/3 direct OOM at 285 s (same first error as stage 2), D-C 0/1, category yes; the endpoint is direct memory, whose limit is the same at both heaps. Next: U15 (pc91).
- 2026-12-10：R22 在 31,744 MiB 下 D-T 3/3 堆 OOM（W+507–524 s，与 15,872 MiB 时差不多快，排队的 blob 多一倍），D-C 0/1，类别"是"。下一个：B23（pc89）。/ R22 at 31,744 MiB: D-T 3/3 heap OOM at W+507–524 s (about as fast as at 15,872 MiB, twice the queued blobs), D-C 0/1, category yes. Next: B23 (pc89).
- 2026-12-10：owner 同意把 R20、U17 加进补跑清单（第 7、8 个，上报候选；R20 优先），`f79122232`；已通知运行 A17 的会话。/ Owner agreed to add R20 and U17 to the re-run list (orders 7, 8; report candidates; R20 first), `f79122232`; the A17 session was notified.
- 2026-12-10：U15 在 31,744 MiB 下 D-T 3/3 堆 OOM（W+658–681 s，与 stage 2 同一链条：两次 flush 失败、32 个 MutationStage 线程全部停住、约 22,200 个排队的 1 MiB 写占堆 74 %），D-C 0/1，类别"是"；commit log 到 8,256 MiB（超过 8 GiB 上限），触发的 flush 只落在系统表上，停滞不解除。一个 owner call 仅为记录（DT-1 后改了只复制文件的 `excerpt.sh`，读数和判定不变）。下一个：B25（pc91）。/ U15 at 31,744 MiB: D-T 3/3 heap OOM at W+658–681 s (same chain as stage 2), D-C 0/1, category yes; the commit log reached 8,256 MiB, the flushes it set off hit only system tables. One owner call for the record only (excerpt.sh, a file-copy script, fixed after DT-1; no reading changed). Next: B25 (pc91).

---

## A18

**通用修复：修复模式分析 + 原型 / Generic solution: fix-pattern analysis + a prototype**

- 2026-12-10：导师会后 owner 提出"能否找到 generic solution"；AI 给出三个方案（A 只做修复模式分析；B 修复模式 + 原型；C 完整通用机制，截稿前做不完），推荐 A。owner 选 **B**，在新会话中开始。理由（AI 的分析）：ATC 的 CFP 看重"提出并实现方案、展示实用性"，纯实证研究易被评为"只是找 bug"；风险是开销与通用性质疑、与写作抢时间。/ After the advisor meeting the owner asked whether a generic solution can be found; the AI offered three options (A fix patterns only; B fix patterns + a prototype; C a fully general mechanism, not feasible before the deadline) and recommended A. The owner chose **B**, to start in a new session. Reasoning (the AI's): ATC's CFP values "propose and implement a solution, demonstrate practicality", and a pure empirical study risks "just bug finding"; risks are overhead and generality questions and the time taken from writing.

---

## A19

**HBase 认证前 SASL 帧上限线索：Kerberos 下实测 / HBase pre-SASL frame lead: a run under Kerberos**

- 2026-12-10：替换候选核对（HBase B3）中发现；代码和 JIRA 核查：SASL 完成前的帧解码器上限 `Integer.MAX_VALUE`、未完成帧留在池化 direct 内存、无连接数和空闲超时上限，master/branch-2 未变，JIRA 无匹配；结论"值得在 Kerberos 下实测"（`experiments/OOM-exp/hbase/leads/sasl-preauth-frame.md`，`e4b74313d`）。owner 批准在 pc85 实测；本项新建。/ Found while vetting HBase B3; code and JIRA check: pre-SASL frame decoder capped at `Integer.MAX_VALUE`, partial frames in pooled direct memory, no connection cap or idle timeout, unchanged upstream, no JIRA match; worth a run under Kerberos. Owner approved a run on pc85; item created.
- 2026-12-10：stage 1 完成（新 agent）：pc85 上 MiniKdc + 单节点安全 HBase 2.6.7 kit（`experiments/OOM-exp/hbase/kerberos/`，冒烟全部通过：无凭证原始连接到达 SASL 解码器，SIMPLE 被拒，无授权用户被 AccessController 拒）；case U12（OC-63，OC-64/178/222 同一持有者）设计冻结，预测：2 GiB 堆一帧打死 RS（堆路径），4/4 GiB 和出厂预算下 direct 内存被占满、其他用户请求失败（direct 路径）；三个 owner 问题记在 case 文件 §2.9。/ Stage 1 done: kit on pc85 (smoke all pass); U12 design frozen (heap path at 2 GiB; direct path at 4/4 GiB and the shipped budget); three owner questions in §2.9.
