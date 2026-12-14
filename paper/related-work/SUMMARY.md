# Related work: bilingual summary of what is covered, how close it is, and how we defend

*Written 2026-12-14 by the AI at the owner's request (TODO O8). Source: [`README.md`](README.md) (rounds 1–4, the
full tables and links) and the paper text in atc27-paper as of `10608b5` (§8 Related Work, plus one sentence in §2).
Not paper text. When this file and the README disagree, the README wins; update both.*

*2026-12-14 由 AI 应 owner 要求撰写（TODO O8）。来源：[`README.md`](README.md)（第 1–4 轮检索，完整表格和链接），以及
atc27-paper `10608b5` 中的论文正文（§8 Related Work，加 §2 的一句）。这不是论文正文。若本文件与 README 不一致，以
README 为准，两边一起改。*

---

## 0. How to read this file / 阅读说明

- **Similarity / 相似度**: how close the work is to our topic (same systems, same defect class, same method).
  与我们课题的接近程度（同样的系统、同样的缺陷类别、同样的方法）。
- **Threat / 威胁**: how much the work weakens one of our claims if a reviewer raises it. **High**: could pre-empt a
  contribution. **Medium**: forces a direct comparison. **Low**: cite and distinguish in a phrase. "(fix)" means the
  threat is to the fix proposal (TODO A18, §5), not to the study.
  审稿人提出该工作时，会在多大程度上削弱我们的某个论点。**高**：可能抢先占据某项贡献；**中**：必须正面比较；
  **低**：引用并一句话区分即可。"(fix)" 表示威胁针对修复方案（TODO A18、§5），而不是针对实证研究本身。
- **Read / 阅读**: F = full text read; S = abstract or snippet only; D = docs, JIRA or advisories; X = full-text
  extract. F = 读过全文；S = 只读了摘要或片段；D = 文档、JIRA 或安全公告；X = 全文摘录。
- **Defended in / 防御位置**: §8 ¶1–¶4 = the four paragraphs of §8 (¶1 limits that exist but fail, ¶2 memory that no
  limit guards, ¶3 LLM agents, ¶4 overload control and accounting). "README only" = the argument exists in our notes
  but not yet in the paper. §8 ¶1–¶4 指 §8 的四段（¶1 存在却失效的限制；¶2 没有限制保护的内存；¶3 LLM agent；¶4 过载
  控制与内存记账）。"README only" 表示论据只在笔记里，尚未写进论文。

**Our claims being defended / 我们要守住的论点** (PAPER-PLAN §6.0: the findings are the core, the pipeline supports):

1. **C-study**: documented capacity limits in Cassandra, HDFS/YARN and HBase do not bound memory under shipped
   defaults; three mechanisms (convergence, bypass, unprotected accumulation; plus unprotected configuration and
   combinations). 有文档说明的容量限制在默认配置下并不能约束内存；三类机制（汇聚、绕过、无保护累积；以及无保护配置
   和组合）。
2. **C-verify**: every reported defect is confirmed by runs under protocol V1–V7 (frozen prediction of usage U vs.
   capacity K, ≥3 failing runs, matched controls, an intervention, the shipped default heap). 每个报告的缺陷都按 V1–V7
   协议用实际运行确认（冻结的 U 对 K 预测、≥3 次失败运行、匹配对照、干预、默认堆大小）。
3. **C-pipeline**: an LLM-agent pipeline over CodeQL-preprocessed source found them (supporting, not the headline).
   基于 CodeQL 预处理源码的 LLM agent 流水线发现了这些缺陷（辅助贡献，不作为卖点）。
4. **C-fix**: fix patterns and, possibly, a node-wide memory accountant (TODO A18). 修复模式，以及可能的节点级内存
   记账器（TODO A18）。

---

## 1. Overview table / 总览表

| # | Work / 工作 | Venue | Similarity 相似度 | Threat 威胁 | Claim hit 冲击的论点 | Read | Defended in 防御位置 |
|---|---|---|---|---|---|---|---|
| 1 | SmartConf | ASPLOS '18 | high 高 | **high 高** | C-study | F | §8 ¶1 |
| 2 | ScaleLens | IEEE TSE '26 | high 高 | **medium–high 中高** | C-study (accumulation) | F | §8 ¶2 |
| 3 | DR.D | USENIX Sec '25 | high 高 | **medium–high 中高** | C-study (accumulation) | F | §8 ¶2 |
| 4 | cDep | ESEC/FSE '20 | medium 中 | medium 中 | C-study (convergence) | F | §8 ¶1 |
| 5 | CBS | SoCC '14 | medium 中 | medium 中 | C-study (gap) | F | §8 ¶1 |
| 6 | Yuan et al. | OSDI '14 | medium 中 | low–medium 低中 | C-study (gap) | F | §8 ¶1 |
| 7 | Xu et al. OOM study (+JSS '17) | ISSRE '15 | medium 中 | medium 中 | C-study | F | §8 ¶2 |
| 8 | SPEX; Yin et al. | SOSP '13; SOSP '11 | low–medium 低中 | low 低 | C-study (framing) | S | §8 ¶1 |
| 9 | Too many knobs | ESEC/FSE '15 | low 低 | supporting 支持 | — | F | §2 |
| 10 | Atropos | SOSP '25 | medium 中 | medium–high 中高 | C-study, C-fix | F | §8 ¶4 |
| 11 | gigiprofiler | OSDI '26 | low–medium 低中 | low 低 | C-pipeline | F | not cited 未引用 |
| 12 | Anthropic Red Team; Big Sleep; AIxCC | 2024–26 | medium 中 | medium 中 (high for a pipeline headline) | C-pipeline | S/D | §8 ¶3 |
| 13 | KNighter | SOSP '25 | medium 中 | low–medium 低中 | C-pipeline | F | §8 ¶3 |
| 14 | AnyPoC | arXiv '26 | medium 中 | medium 中 | C-pipeline, C-verify | F | §8 ¶3 |
| 15 | IRIS (+ CodeQL Java suite) | ICLR '25 | medium 中 | low (medium if we claimed LLM+CodeQL) | C-pipeline | F | §8 ¶3 |
| 16 | FaultLine | arXiv '25 | low–medium 低中 | low 低 (supports V1–V7) | C-verify | F | §8 ¶3 |
| 17 | PoC-Gym | arXiv '26 | low–medium 低中 | low–medium (supports V1–V7) | C-verify | **S** | §8 ¶3 |
| 18 | Code-Augur | 2026 | low–medium 低中 | low–medium 低中 | C-verify | S | README only |
| 19 | ITask | SOSP '15 | medium 中 | **high (fix)** | C-fix | F | §8 ¶4 |
| 20 | Production byte accountants (ES, KIP-72, Cassandra 4.0, HBase, CockroachDB, Presto) | docs | medium 中 | **high (fix)** | C-fix; "count ≠ bytes" | D | §8 ¶4 |
| 21 | JRes; KaffeOS/MVM/JSR-284; Resource Containers | OOPSLA '98; OSDI '00/'99 | low–medium 低中 | **high (fix)** (JRes) | C-fix | X/S | §8 ¶4 |
| 22 | JDK direct-memory budget; Netty no-cleaner bypass | shipped code | medium 中 | high (fix) / supporting | C-fix; bypass example | source | §8 ¶4 (JDK); README only (Netty) |
| 23 | Refuse/kill the largest holder (Trino, OpenSearch, Spark, CockroachDB) | docs | low–medium | medium–high (fix) | C-fix | D | README only |
| 24 | Retro | NSDI '15 | medium 中 | medium 中 | C-fix | F | §8 ¶4 |
| 25 | SafeLoad | PVLDB '25 | low 低 | low 低 | C-fix | F | §8 ¶4 |
| 26 | LeakHunter | USENIX Sec '26 | medium 中 | medium 中 | C-study, C-pipeline | S | **not cited 未引用** |
| 27 | HotFuzz | NDSS '20; TOPS '22 | medium 中 | medium 中 | C-study | S | **not cited 未引用** |
| 28 | MPChecker; Crix; LRSan/PeX | CCS '22; Sec '19; CCS '18 | medium 中 | medium 中 | C-study (bypass) | S | **not cited 未引用** |
| 29 | VulCloud | ChinaXiv '25 | medium 中 | low 低 | C-study | F | not cited (by choice) |
| 30 | Industry: HTTP/2 2019, Rapid Reset, JEP 290, Thrift CVE-2020-13949 | advisories | medium 中 | low–medium 低中 (supporting) | C-study (bypass) | D | §7 TODO |
| 31 | Metastable failures; gray failure | OSDI '22; HotOS '17 | low 低 | low–medium 低中 | discussion | S | README only |
| — | ~60 further works (§3 below) | — | low 低 | low 低 | — | mostly S | README only |

Count: 32 entries are in `refs.bib` and all are cited in the paper; the README lists about 120 works in total.
统计：`refs.bib` 中 32 条，全部已在论文中引用；README 共列约 120 项工作。

---

## 2. The main works, one by one / 主要工作逐篇说明

### Group 1. The defect class itself / 缺陷类别本身（冲击 C-study）

#### 1. SmartConf — Wang, Li, Hoffmann, Lu et al., ASPLOS '18 · similarity high 相似度高 · **threat high 威胁高** · F

- **What it does / 工作内容**
  - 中：研究 Cassandra、HBase、HDFS、MapReduce 中 80 个补丁和 54 个用户帖子里的"性能敏感配置"：约一半用于守住 OOM
    之类的硬限制，近一半补丁是修改不合适的默认值。案例 HB3813：HBase 的 `ipc.server.max.queue.size`（按个数计）在旧
    默认值 1000 时 OOM，补丁改为 100 后仍然 OOM。随后提出一个控制论运行时，在运行中自动调整这类配置。
  - EN: Studies 80 patches and 54 user posts on performance-sensitive configurations in Cassandra, HBase, HDFS and
    MapReduce: about half guard hard limits such as OOM, and almost half of the patches fix bad defaults. In case
    HB3813, HBase's count-based `ipc.server.max.queue.size` OOMs at its old default of 1000 and again at the patched
    100. It then builds a control-theoretic runtime that tunes such settings.
- **Overlap / 相似之处**
  - 中：在我们研究的同一批系统里，已经给出过"按个数计的限制在默认值下挡不住 OOM"的实例，这是与我们核心发现最接近的
    先例。
  - EN: In our own systems, it already shows that a count-based limit at its shipped default does not prevent OOM: the
    closest precedent for our core finding.
- **How we defend / 我们如何防御** (§8 ¶1, opening paragraph)
  - 中：(1) 它把问题看作"吞吐与内存的调参权衡"，靠控制器解决；我们把限制当作"执行机制"来研究，发现限制按文字被执行，
    客户端却仍能耗尽内存。(2) 它只有一个例子；我们覆盖三个系统、三类机制，并逐个用运行确认。(3) 调参救不了"绕过"
    （计的量不是占用的内存）和"汇聚"（各自成立的限制从不求和）。(4) 它的实验是旧版 HBase、495 MB 预算，因此"预算太小"
    的质疑（W1）同样适用于它。
  - EN: (1) It frames the problem as a throughput-versus-memory tuning trade-off fixed by a controller; we study the
    limit as an enforcement mechanism and find limits that are enforced as written yet still let a client exhaust
    memory. (2) It has one example; we cover three systems and three mechanisms, each confirmed by runs. (3) Retuning
    cannot fix bypass (the charged quantity is not the memory held) or convergence (limits that each hold are never
    summed). (4) Its run used an old HBase with a 495 MB budget, so the "budget too small" objection (W1) applies to it
    too.
- **Residual risk / 残留风险**
  - 中：审稿人可能说"SmartConf 已经发现过这一点"。我们的回答依赖于三类机制的分类和跨系统证据，所以正文应以"汇聚"和
    "绕过"开篇，而不是以"计数不等于字节"开篇。
  - EN: A reviewer may say "SmartConf already found this". Our answer rests on the taxonomy and the cross-system
    evidence, so the paper should lead with convergence and bypass, not with "a count is not bytes".

#### 2. ScaleLens — Zhu, Ayinmode, Stuardo, Gunawi, Rubio-González, IEEE TSE 2026 · similarity high · **threat medium–high 中高** · F

- **What it does / 工作内容**
  - 中：人工研究 10 个 Java 系统 JIRA 中的 444 个"可扩展性故障"（包括 Cassandra 67、HDFS 105、HBase 36、YARN 20），
    分为 4 类根因、11 种反模式。其中 "unbound" 类 103 个，"persistent" 子类 44 个是内存增长直到 OOM 或 GC。工具通过
    字节码插桩和手写的放大负载找出迭代次数随规模增长的循环，再用 CodeQL 切片匹配反模式。在 Cassandra 4.1、HDFS 3.4、
    Ignite 2.16 上标出 334 个代码片段（作者人工检查），报告 27 个，开发者确认 5 个。
  - EN: A manual study of 444 scalability faults from JIRA in 10 Java systems (Cassandra 67, HDFS 105, HBase 36, YARN
    20): 4 root-cause categories and 11 anti-patterns. Its "unbound" category has 103 faults; 44 "persistent" ones are
    memory growth to OOM or GC thrashing. The tool instruments bytecode under hand-written scaling workloads to find
    loops whose iteration count grows with scale, and uses CodeQL slicing to match anti-patterns. It flags 334
    fragments in Cassandra 4.1, HDFS 3.4 and Ignite 2.16 (inspected by the authors); of 27 reports, developers confirmed
    5.
- **Overlap / 相似之处**
  - 中：同样的系统、同样用 CodeQL；"unbound-persistent" 与我们的"无保护累积"重叠（例如 CASSANDRA-15013 响应队列）。
  - EN: Same systems, also uses CodeQL; its "unbound-persistent" faults overlap our unprotected accumulation (e.g. the
    CASSANDRA-15013 response queue).
- **How we defend / 我们如何防御** (§8 ¶2)
  - 中：ScaleLens 以"随规模变化"定义故障；度量的是迭代次数而不是内存；不管是否存在限制，只要容器在增长就标出来；靠人工
    检查验证；并自称与规模无关的设计缺陷"正交"（p. 11）。我们的缺陷在固定规模、默认配置下出现，并通过度量实际占用内存的
    运行确认。另外，"汇聚"和"绕过"两类完全不在它的范围内。
  - EN: ScaleLens defines its faults by scale dependence, measures iteration counts rather than memory, flags any growing
    container whether or not a limit exists, verifies by inspection, and calls scale-independent design flaws
    "orthogonal" (p. 11). Our defects occur at fixed scale under shipped defaults and are confirmed by runs that measure
    the memory held. Convergence and bypass lie entirely outside its scope.
- **Residual risk / 残留风险**
  - 中：我们的"无保护累积"案例里，若有某个随客户端数量或数据量增长，审稿人可能认为它属于 ScaleLens 的范围。投稿前需再查
    ScaleLens 是否出了新版本（README §4 待办）。
  - EN: If one of our accumulation cases grows with client count or data size, a reviewer may place it inside
    ScaleLens's scope. Recheck ScaleLens for a newer version before submission (README §4).

#### 3. DR.D — Lian, Zhang, Zhao, Cao, Liu, Sun, Zhang, Yang, USENIX Security '25 · similarity high · **threat medium–high 中高** · F

- **What it does / 工作内容**
  - 中：用静态污点分析（Soot）加随机森林分类器找出 Java Web 容器（Tomcat、Jetty、Undertow、Resin）中被长期保存在
    长生命周期集合里的请求数据，再按取值空间、大小检查和生命周期静态评估可利用性。145 个候选，28 个经验证，得到 25 个
    零日漏洞、17 个 CVE；其中 14 个有单次请求大小上限（4–200 KB），但上限挡不住总量。演示 OOM 时把堆设为 2 GB，处理器
    需手动启用。
  - EN: Static taint analysis (Soot) plus a random-forest classifier finds request data that Java web containers
    (Tomcat, Jetty, Undertow, Resin) retain in long-lived collections, then rates exploitability statically. 145
    candidates, 28 verified: 25 zero-days and 17 CVEs; in 14 of them a per-request cap (4–200 KB) does not bound the
    retained total. OOM is shown with the heap set to 2 GB and handlers enabled by hand.
- **Overlap / 相似之处**
  - 中：同样的威胁形态：客户端把 Java 服务器的堆打满；"单次请求有上限、但次数无上限"正是我们的无保护累积。
  - EN: Same threat shape: a client drives a Java server's heap to OOM; "per-request cap, unbounded count" is our
    unprotected accumulation.
- **How we defend / 我们如何防御** (§8 ¶2)
  - 中：(1) 它研究 Web 容器，不是分布式数据系统；(2) 只考虑恶意客户端；(3) 在 2 GB 堆、手动启用处理器的条件下演示，不是
    默认配置，也没有对照和干预；(4) 最关键的是，它的模型假设"当数据保存操作有容量限制时，攻击者无法耗尽 Web 容器的内存"
    （p. 9），而我们的"汇聚"和"绕过"恰恰反驳了这个假设。
  - EN: (1) Web containers, not distributed data systems; (2) malicious clients only; (3) shown at a 2 GB heap with
    hand-enabled handlers, not shipped defaults, without controls or interventions; (4) above all, its model assumes
    that "when capacity limits are in place … attackers cannot exhaust" memory (p. 9), the assumption our convergence
    and bypass families contradict.
- **Residual risk / 残留风险**
  - 中：在"无保护累积"上它确实先行一步。若正文以粗心（合法）客户端的案例为主、把恶意输入案例分组放置（README §3 第 6 点，
    owner 决定），能进一步拉开距离。
  - EN: On accumulation it does come first. Leading with careless (legal-workload) clients and grouping malicious
    cases (README §3 point 6, owner's call) widens the gap.

#### 4. cDep — Chen, Wang, Legunsen, Li, Xu, ESEC/FSE '20 · similarity medium · threat medium 中 · F

- **What it does / 工作内容**
  - 中：人工研究 16 个 Hadoop 生态和 OpenStack 系统文档中写明的 521 个配置依赖，521 个里有 517 个只涉及两个参数。
    工具 cDep 对 Java 字节码做静态污点"着色"，在 8 个系统上找到 723 个真实依赖（448 个新的）。论文明确把针对内存、CPU、
    端口的资源约束排除在外（§4.5.2）。
  - EN: A manual study of 521 configuration dependencies stated in the documentation of 16 Hadoop-stack and OpenStack
    systems (517 involve only one other parameter). The cDep tool colours Java bytecode with static taint and finds
    723 true dependencies (448 new) in 8 systems. It explicitly excludes resource constraints against memory, CPU and
    ports (§4.5.2).
- **Overlap / 相似之处**
  - 中：审稿人可能问"汇聚是不是一种多参数配置依赖？"
  - EN: A reviewer may ask whether convergence is just a multi-parameter configuration dependency.
- **How we defend / 我们如何防御** (§8 ¶1)
  - 中：cDep 只找文档或代码里"写明"的依赖，几乎全是两两之间的，而且内存约束不在范围内；"汇聚"超出的那个总和在任何地方
    都没写，而堆大小本身也不是一个配置参数。
  - EN: cDep only finds dependencies that documentation or code states, almost all pairwise, and leaves memory
    constraints out of scope; the sum that convergence exceeds is stated nowhere, and the heap is not a parameter.

#### 5. CBS ("What Bugs Live in the Cloud?") — Gunawi et al., SoCC '14 · similarity medium · threat medium 中 · F

- **What it does / 工作内容**
  - 中：审阅 6 个云系统（Hadoop MapReduce、HDFS、HBase、Cassandra、ZooKeeper、Flume）的 21,399 个 issue，其中 3,655
    个重要；空间和负载问题各占 4%。提到大查询导致服务器 OOM，并建议系统"知道自己的极限并拒绝请求"。
  - EN: Reviews 21,399 issues (3,655 vital) in six cloud systems including ours; space and load issues are 4 % each.
    Mentions large user queries that exhaust server memory and advises systems to "know their limits and reject
    requests".
- **Overlap / 相似之处**: 中：我们系统的经典 bug 研究，已经以轶事形式提到客户端导致的 OOM。EN: The canonical bug
  study of our systems; mentions client-caused server OOM as an anecdote.
- **How we defend / 我们如何防御** (§8 ¶1)
  - 中：把它用作"缺口"的铺垫：CBS 建议"知道自己的极限"，而我们表明这些极限已经存在、有文档、却仍然失效，并说明原因。
  - EN: Used to set up the gap: CBS advises systems to know their limits; we show that the limits exist, are
    documented, and still fail, and why.

#### 6. Yuan et al. ("Simple Testing Can Prevent Most Critical Failures") — OSDI '14 · similarity medium · threat low–medium 低中 · F

- **What it does / 工作内容**: 中：198 个用户报告的故障（Cassandra、HBase、HDFS、MapReduce、Redis），资源泄漏或
  耗尽只有 5 个，且都不是灾难性的。EN: 198 user-reported failures in Cassandra, HBase, HDFS, MapReduce and Redis;
  resource leaks or exhaustion are 5 of 198, none catastrophic.
- **Overlap / 相似之处**: 中：同样的系统；结论与我们相反（资源耗尽罕见且无害）。EN: Same systems; its conclusion
  (exhaustion is rare and benign) is the opposite of ours.
- **How we defend / 我们如何防御** (§8 ¶1)
  - 中：同样用作"缺口"：以往研究把资源耗尽看作罕见且良性；我们的缺陷由客户端可达，并能杀死守护进程。
  - EN: Also sets up the gap: earlier studies saw exhaustion as rare and benign; ours are client-reachable defects
    that kill daemons.

#### 7. Xu et al., OOM study — ISSRE '15 (and JSS 2017 with Mprof) · similarity medium · threat medium 中 · F

- **What it does / 工作内容**
  - 中：从论坛收集 Hadoop/Spark 应用的 276 个 OOM 案例，分析了 123 个根因：12% 来自框架缓存的数据（"很难配置正确的
    内存配额"），37% 来自意外大的运行时数据，64% 来自用户代码（原因可重叠）。JSS 版本研究 56 个 MapReduce OOM，Mprof
    诊断出 28 个中的 23 个。
  - EN: 276 OOM cases in Hadoop/Spark applications from forums, 123 root-caused: 12 % from data buffered by the
    framework ("hard to configure the right memory quota"), 37 % from unexpectedly large runtime data, 64 % from user
    code (causes overlap). The JSS version studies 56 MapReduce OOMs; Mprof diagnoses 23 of 28.
- **Overlap / 相似之处**: 中：Hadoop 生态中唯一专门研究 OOM 的工作。EN: The only OOM-specific study in this
  ecosystem.
- **How we defend / 我们如何防御** (§8 ¶2)
  - 中：它研究的是作业（job/应用）的 OOM，来源是配置、数据倾斜或用户代码；我们研究的是客户端能打爆的守护进程（daemon）。
  - EN: It concerns jobs (applications) that OOM from configuration, skew or user code; ours concerns daemons that a
    client can drive out of memory.

#### 8. SPEX (SOSP '13) and Yin et al. (SOSP '11) · similarity low–medium · threat low 低 · S

- **What they do / 工作内容**: 中：SPEX 从源码推断配置约束（3,800 条约束、743 个错误配置漏洞）；Yin 等是经典的配置
  错误实证研究。EN: SPEX infers configuration constraints from source (3,800 constraints, 743 misconfiguration
  vulnerabilities); Yin et al. is the classic study of configuration errors.
- **How we defend / 我们如何防御** (§8 ¶1)
  - 中：两者都从"一个错误的设置"出发；我们的缺陷不需要任何错误设置，默认配置下就会发生（"不要怪用户——默认值本身就约束
    不住内存"）。
  - EN: Both start from a wrong setting; our defects need none and occur under shipped defaults ("do not blame users:
    even the defaults do not bound memory").

#### 9. "Hey, You Have Given Me Too Many Knobs!" — Xu et al., ESEC/FSE '15 · supporting 支持 · F

- **What it does / 工作内容**: 中：分析一家商业存储系统成千上万客户的真实配置，以及 Apache、MySQL 的配置文件：大多数
  用户只改了 6.1–16.7% 的参数，23–33% 的参数从没人改；17.5–53.3% 的配置错误来自保留了不合适的默认值。EN: Real
  settings from thousands of customers of a commercial storage system plus Apache and MySQL files: most users change
  only 6.1–16.7 % of parameters, 23–33 % are never changed; 17.5–53.3 % of configuration errors come from keeping a
  default.
- **How we use it / 我们如何使用** (§2)
  - 中：作为"部署通常运行默认值"的依据，支撑我们按系统出厂状态来研究。局限：没有 Hadoop 的配置数据，也没有按内存参数
    细分。
  - EN: Evidence that deployments run shipped defaults, which justifies studying each system as it ships. Limits: no
    Hadoop settings data, no breakdown for memory parameters.

#### 10. Atropos — Hu, Zhang, …, Kasikci, Huang, SOSP '25 · similarity medium · threat medium–high 中高 · F

- **What it does / 工作内容**: 中：按请求追踪应用资源（锁、队列、内存池和缓存）的 get/free/wait，过载时取消罪魁请求；
  6 个应用（MySQL、PostgreSQL、Apache、Elasticsearch、Solr、etcd），16 个真实案例，其中一个是 Elasticsearch 嵌套聚合
  耗尽堆。EN: Traces application resources (locks, queues, memory pools, caches) per request and cancels the
  culprit request under overload; 6 applications, 16 real cases, one an Elasticsearch nested aggregation that exhausts
  the heap.
- **How we defend / 我们如何防御** (§8 ¶4)
  - 中：它的目标是延迟 SLO，而不是不崩溃；内存按资源池计，而不是节点级字节；它假设所追踪的资源是有界的，而我们问的正是
    这些界限是否成立。不涉及我们的三个系统。
  - EN: It targets latency objectives, not crash-freedom; it counts memory per pool, not node-wide bytes; it assumes
    the traced resources are bounded, and we ask whether the bounds hold. None of our systems.

#### 11. gigiprofiler — Hu, Huang, Zheng, Liu, Xie, Kasikci, OSDI '26 · similarity low–medium · threat low 低 · F

- **What it does / 工作内容**: 中：用 LLM 加 LLVM 污点检查识别应用自定义资源（缓冲池、缓存、日志、队列、线程池）并
  插桩，诊断已复现的性能问题（C/C++：MySQL、MariaDB、PostgreSQL、Apache、llama.cpp）。EN: An LLM plus LLVM taint
  checks identify and instrument application-defined resources (buffer pools, caches, logs, queues, thread pools) to
  diagnose already-reproduced slowdowns in C/C++ systems.
- **How we defend / 我们如何防御** (README only; dropped from §8 as low)
  - 中：方法相似（LLM + 静态分析找应用级缓冲区），但它诊断已出现的性能症状，把资源池当作固定容量，不问配置的限制能否
    约束内存；没有 OOM、配置、JVM 或分布式数据系统。
  - EN: Similar method (LLM + static analysis to find application buffers), but it diagnoses an already-reproduced
    performance symptom, treats pools as fixed-capacity, and never asks whether a configured limit bounds memory; no
    OOM, configuration, JVM or distributed data systems.

### Group 2. LLM agents and verification / LLM agent 与验证（冲击 C-pipeline、C-verify）

#### 12. Anthropic Frontier Red Team (2026), Google Big Sleep (2024), DARPA AIxCC (2025) · similarity medium · threat medium 中 · S/D

- **What they do / 工作内容**: 中：Red Team 报告用 Claude 找到 500 多个经验证的高危漏洞（25 个开源项目）；Big Sleep
  找到一个可利用的 SQLite 栈缓冲区下溢；AIxCC 决赛中找到 63 个植入漏洞中的 54 个，外加 18 个真实零日漏洞（其中 12 个在
  Java 中）。EN: The Red Team reports more than 500 validated high-severity vulnerabilities found with Claude in 25
  open-source projects; Big Sleep found an exploitable SQLite stack-buffer underflow; AIxCC finals found 54 of 63
  planted vulnerabilities plus 18 real zero-days (12 in Java).
- **Threat / 威胁**: 中：如果论文以"AI agent 发现了 N 个新 bug"为卖点，威胁很高。EN: High if the paper headlined
  "an AI agent found N new bugs".
- **How we defend / 我们如何防御** (§8 ¶3)
  - 中：正文直接承认"AI agent 找到很多新 bug 本身已不算成果"，并声明"我们的贡献是发现本身和验证协议，而不是使用了
    agent"。这与 PAPER-PLAN §6.0 一致。
  - EN: §8 concedes it openly ("that an AI agent finds many new bugs is no longer a result by itself") and states
    "our contribution here is the findings and the verification protocol, not the use of an agent", in line with
    PAPER-PLAN §6.0.

#### 13. KNighter — Yang, Zhao, Xie, Li, Zhang, SOSP '25 · similarity medium · threat low–medium 低中 · F

- **What it does / 工作内容**: 中：LLM（o3-mini）把一个 Linux 修复补丁变成 Clang 静态分析检查器，在整个内核中扫描；
  92 个新 bug，77 个确认，57 个修复，30 个 CVE。EN: An LLM (o3-mini) turns one Linux bug-fix patch into a Clang Static
  Analyzer checker and scans the whole kernel: 92 new bugs, 77 confirmed, 57 fixed, 30 CVEs.
- **How we defend / 我们如何防御** (§8 ¶3)
  - 中：它需要一个同模式的既有修复，并且只做静态验证；只针对 C/Linux，没有资源耗尽或限制检查类。我们的缺陷是 Java 中的
    语义性执行缺口，没有先前同模式的补丁，并通过运行验证。
  - EN: It needs an earlier fix of the same pattern and validates statically; C/Linux only, no resource-exhaustion or
    limit-check class. Our defects are semantic enforcement gaps in Java with no earlier patch of the same pattern,
    verified by runs.
- **Residual risk / 残留风险**: 中：审稿人会拿它的"77 个确认、30 个 CVE"来比较我们的确认数；这取决于 O1/O2（上游报告）。
  EN: Reviewers will compare our confirmed count with its 77 and 30 CVEs; this depends on O1/O2 (upstream reports).

#### 14. AnyPoC — Zhao, Yang, Wang, Yang, Zhang, Zhang (UIUC), arXiv 2026 · similarity medium · threat medium 中 · F

- **What it does / 工作内容**: 中：分析器 + PoC 生成器 + 独立证据检查器（在新的工作区里、不带生成器上下文地重跑 PoC），
  由 LLM 为每份报告挑选一个二元信号（如 sanitizer 崩溃）。12 个 C/C++/Rust/JS 系统，约 2,700 份候选报告，121 个新 bug，
  108 个确认，92 个修复。EN: An analyzer, a PoC generator and an independent evidence checker that re-runs the PoC in a
  fresh workspace without the generator's context; an LLM picks a binary signal per report (e.g. a sanitizer crash).
  12 C/C++/Rust/JS systems, ~2,700 candidate reports, 121 new bugs, 108 confirmed, 92 fixed.
- **Overlap / 相似之处**: 中：与我们"LLM 报告 → 执行验证"的流程形状最接近。EN: The closest pipeline shape to ours
  (LLM report, then execution).
- **How we defend / 我们如何防御** (§8 ¶3)
  - 中：它的判定是 LLM 选的二元信号、在一台主机上只判一次；而 OOM 的判定随堆大小变化，一次"有效/无效"的运行无法定论。
    我们要求至少 3 次失败运行、匹配对照、以及能消除失败的干预。它也没有 OOM 或容量类 bug、没有 Java、没有多守护进程集群。
  - EN: Its verdict is a binary signal chosen by an LLM and judged once on one host; an OOM verdict changes with the
    heap size, so one valid-or-invalid run does not settle it. We require at least three failing runs, matched
    controls, and an intervention that removes the failure. It has no OOM or capacity bugs, no Java and no
    multi-daemon cluster.

#### 15. IRIS — Li, Dutta, Naik, ICLR '25 (and the CodeQL Java suite) · similarity medium · threat low (medium if we claimed LLM + CodeQL) · F

- **What it does / 工作内容**: 中：CodeQL 列出候选 API，LLM 标注特定 CWE 的污点源和汇，生成自定义 CodeQL 查询，再由 LLM
  过滤误报。CWE-Bench-Java 120 个 CVE（路径遍历、命令注入、XSS、代码注入）：CodeQL 检出 27 个，IRIS + GPT-4 检出 55 个；
  不执行任何代码。EN: CodeQL lists candidate APIs, an LLM labels CWE-specific taint sources and sinks, which become a
  custom CodeQL query; a second LLM pass filters false positives. On 120 Java CVEs (path traversal, command injection,
  XSS, code injection), CodeQL detects 27 and IRIS + GPT-4 55; nothing is executed.
- **Overlap / 相似之处**: 中：机制上最接近我们的 stage 1–2（LLM + CodeQL 处理整个 Java 仓库）。EN: Mechanically the
  closest to our stages 1–2 (LLM + CodeQL over whole Java repositories).
- **How we defend / 我们如何防御** (§8 ¶3)
  - 中：我们明确不声称"LLM + CodeQL"这一组合是新的；容量缺陷不是污点流，而 CodeQL 的 Java 查询集中根本没有
    "uncontrolled-allocation" 查询（C/C++、Go、Rust 有）。
  - EN: We explicitly do not claim the combination; capacity defects are not taint flows, and CodeQL's Java suite has
    no uncontrolled-allocation query (C/C++, Go and Rust have one).

#### 16. FaultLine — Nitin, Ray, Zilouchian Moghaddam, arXiv 2025 · similarity low–medium · threat low (supporting) · F

- **What it does / 工作内容**: 中：三阶段 agent（数据流推理、分支条件推理、生成 PoV 测试并在 Docker 中反馈），复现
  100 个**已知** CVE（70 个 Java），成功 16 个。成功标准是在漏洞版本上一次非零退出，不检查修复版本是否通过。EN: A
  three-stage agent (data-flow reasoning, branch-condition reasoning, a PoV test with Docker feedback) reproduces
  **known** CVEs: 16 of 100 (70 in Java). Success is one non-zero exit on the vulnerable commit; it does not check that
  the test passes on the fixed version.
- **How we use it / 我们如何使用** (§8 ¶3)
  - 中：作为反例支撑 V1–V7："一次以错误退出的运行"就被接受；而我们要求多次运行、对照和干预。
  - EN: A contrast that supports V1–V7: it accepts one run that exits with an error; we require repeated runs,
    controls and an intervention.

#### 17. PoC-Gym — Gezgin, Das, Kim, Huang, Stojkovic, Wang, arXiv 2026 · similarity low–medium · threat low–medium (supporting) · **S (abstract only 仅摘要)**

- **What it does / 工作内容**: 中：针对 20 个 Java CVE 生成 PoC；116 个通过运行时验证的候选中，只有 65 个通过事后与真实
  漏洞位置的比对；认为打印标记、生成文件或副作用不能证明漏洞被触发。EN: LLM PoC generation for 20 Java CVEs: of 116
  candidates that pass runtime validation, only 65 pass post-hoc validation against the ground-truth locations; argues
  that printed markers, generated files or side effects do not prove the vulnerability was triggered.
- **How we use it / 我们如何使用** (§8 ¶3)
  - 中：独立证据：运行"成功"的信号不足以证明缺陷被触发，支持我们的匹配对照与干预。**注意：只读过摘要，但已在正文引用，
    投稿前应读全文（README §4 待办）。**
  - EN: Independent evidence that a run's success signal is not enough, supporting matched controls and interventions.
    **Note: cited in §8 from the abstract only; read it in full before submission (README §4).**

#### 18. Code-Augur — Luo, Zafar, Wolff et al., 2026 · similarity low–medium · threat low–medium · S

- **What it does / 工作内容**: 中：agent 把安全假设写成源码中的断言，再用引导式模糊测试在运行时证伪；22 个新漏洞。EN:
  The agent states its security assumptions as in-source assertions and falsifies them at runtime by guided fuzzing;
  22 new vulnerabilities.
- **How we defend / 我们如何防御** (README only)
  - 中：精神上最接近"冻结预测、由运行证伪"，但它的预测是 C 程序的输入假设，我们的是数量（用量 U 对容量 K），在多守护进程
    集群上检查。目前正文未引用；如审稿人提到，可用这一句回应。
  - EN: Closest in spirit to frozen predictions falsified by runs, but its predictions are input assumptions in C;
    ours are quantities (usage U against capacity K) checked on a multi-daemon cluster. Not cited yet; this sentence
    is the answer if a reviewer raises it.

### Group 3. Overload control and memory accounting / 过载控制与内存记账（冲击 C-fix）

The common defense for this group (§8 ¶4, last sentences) / 本组的共同防御（§8 ¶4 末尾）:

- 中：正文明确承认"节点级、按字节的准入控制并不新"，并把我们的贡献限定为"关于在哪里计费的证据"：在这三个系统里，
  现有的字节限制是局部的、按子系统的、从不求和的或默认关闭的，而内存在它们都看不到的持有点上累积。§5 把这些证据转化为
  修复模式。这与 owner 2026-12-10 同意的第 4 点（收窄修复方案的说法）一致。
- EN: §8 states that "node-wide, byte-based admission is therefore not new" and limits our contribution to "evidence
  about where charging must happen": in our three systems the byte limits that exist are partial, per subsystem,
  never summed, or off by default, and memory accumulates at holders none of them sees; §5 turns this into fix
  patterns. This follows point 4 the owner agreed on 2026-12-10 (scope the fix claim narrowly).

#### 19. ITask — Fang, Nguyen, Xu, Demsky, Lu, SOSP '15 · similarity medium · **threat high (fix)** · F

- **What it does / 工作内容**: 中：运行时监控器在出现"长时间无效 GC"信号时中断任务，直到堆使用降到阈值以下，被中断的
  输入序列化或落盘；Hadoop 和 Hyracks 上，13 个 StackOverflow 上的 OOM 得以避免。EN: A runtime monitor interrupts tasks
  when "long useless GC" signals memory pressure, until heap use falls under a threshold, spilling interrupted inputs;
  on Hadoop and Hyracks, 13 StackOverflow OOMs are survived.
- **How we defend / 我们如何防御** (§8 ¶4): 中：它是面向可重启批处理任务的被动式（GC 触发）调节器，不是请求路径上的
  准入检查。EN: A reactive (GC-triggered) governor for restartable batch tasks, not an admission check on request
  paths.

#### 20. Production byte accountants / 工业界的字节记账 · similarity medium · **threat high (fix)** · D

- **What they do / 工作内容**
  - 中：Elasticsearch 父断路器对子断路器求和、按字节拒绝（但文档承认断路器"不跟踪所有内存使用"）；Kafka KIP-72 按字节
    限制排队请求，理由正是"计数只能间接约束内存"，且默认关闭；Cassandra 4.0 按节点和按客户端 IP 限制原生协议的在途字节
    （按线上字节数计）；HBase 有节点级排队调用字节上限（1 GiB，读完整个请求后才检查）；CockroachDB、Presto 有分层的
    字节监控器。
  - EN: Elasticsearch's parent breaker sums its child breakers and rejects by bytes (its docs say breakers "do not
    track all memory usage"); Kafka KIP-72 bounds queued request bytes precisely because a count bounds memory only
    indirectly, and it is off by default; Cassandra 4.0 limits native-protocol bytes in flight per node and per client
    IP (wire size); HBase has a node-wide queued-call byte limit (1 GiB, checked after the whole request is read);
    CockroachDB and Presto have hierarchical byte monitors.
- **Threat / 威胁**: 中：KIP-72 已经提出过"计数不等于字节"的论点，所以这不能作为我们的新颖点。EN: KIP-72 already makes
  the "a count is not bytes" argument, so it cannot be our novelty.
- **How we defend / 我们如何防御** (§8 ¶4): 中：正文逐一引用并承认，再用上面的共同防御收窄。EN: §8 cites each and
  concedes, then narrows with the common defense above.

#### 21. JRes (OOPSLA '98); KaffeOS (OSDI '00), MVM/JSR-121/JSR-284; Resource Containers (OSDI '99) · **threat high (fix)** (JRes) · X/S

- **What they do / 工作内容**: 中：JRes 通过字节码改写，在分配时把每个分配点计入分配线程，在 GC 时返还，带每线程上限和
  回调；KaffeOS 每进程堆、分配时扣减；Resource Containers 把服务器资源计到所服务的活动上，而不是进程上。EN: JRes rewrites
  bytecode to charge every allocation to the allocating thread at allocation time and credit it on GC, with
  per-thread limits and callbacks; KaffeOS debits per-process heaps at allocation; Resource Containers charge server
  resources to the activity served rather than the process.
- **Threat / 威胁**: 中：JRes 是 A18 方向 1（分配时计费、GC 回收时返还）最接近的先例。EN: JRes is the closest prior
  mechanism for A18 direction 1 (charge at allocation, release through GC).
- **How we defend / 我们如何防御** (§8 ¶4): 中：作为先前设计引用；JRes 按线程、每次分配都插桩（3–6% 开销），没有跨子系统的
  节点级预算，也不从缺陷分析推导计费位置；这些设计从未进入 HotSpot，因此仍需应用层记账。EN: Cited as prior designs.
  JRes is per thread, instruments every allocation (3–6 % overhead), has no node-wide budget across subsystems and does
  not derive where to charge from a bug analysis; none shipped in HotSpot, which is why application-level accounting is
  still needed.

#### 22. JDK direct-memory budget; Netty no-cleaner buffers · threat high (fix) / supporting · source read

- **What they do / 工作内容**: 中：JDK 的 `Bits.reserveMemory` 在分配直接缓冲区前按字节扣减 `MaxDirectMemorySize`，
  靠 Cleaner 释放，满了就 GC 再重试——正是方向 1 的机制。Netty 在 `io.netty.maxDirectMemory=-1` 时绕过 `Bits`，只计入
  Netty 自己的计数器；Cassandra 5.0.9 和 HBase 2.6.7 在 JDK 11+ 上就运行在这种模式。EN: The JDK's `Bits.reserveMemory`
  charges `MaxDirectMemorySize` before allocating a direct buffer, releases through a Cleaner, and GCs and retries
  when full: the mechanism of direction 1. Netty with `io.netty.maxDirectMemory=-1` bypasses `Bits` and charges only
  its own counter; Cassandra 5.0.9 and HBase 2.6.7 run in this mode on JDK 11+.
- **How we defend / use / 防御与使用**: 中：JDK 预算在 §8 ¶4 中作为先例承认；Netty 的绕过尚未写进正文，可作为"绕过"类在
  库层面的例子（README）。EN: The JDK budget is conceded as a precedent in §8 ¶4; the Netty bypass is not yet in the
  paper and can serve as a library-level example of our bypass class (README).

#### 23. Refuse or kill the largest holder (Trino, OpenSearch, Spark, CockroachDB) · threat medium–high (fix) · D

- 中：Trino 杀掉占内存最多的查询，OpenSearch 按已分配字节取消任务，Spark 让最大消费者落盘，CockroachDB 每连接一个字节
  监控器并从节点池中取额度。A18 方向 4 因此只作为"标准做法"引用，不作为贡献（README）。
- EN: Trino kills the query using the most memory, OpenSearch cancels tasks by bytes allocated, Spark spills the
  largest consumer, CockroachDB keeps one byte monitor per connection under a node pool. A18 direction 4 is therefore
  cited as standard practice, not claimed (README).

#### 24. Retro — Mace, Bodík, Fonseca, Musuvathi, NSDI '15 · similarity medium · threat medium 中 · F

- **What it does / 工作内容**: 中：在 HDFS、YARN、MapReduce、HBase、ZooKeeper 中传播每个工作流的 ID，统计 CPU、磁盘、
  网络、线程池、锁和 RPC 队列的使用，由集中策略设置每个工作流的令牌桶**速率**。内存不在其中（§7 明说）。EN: Propagates
  per-workflow IDs through HDFS, YARN, MapReduce, HBase and ZooKeeper, attributes CPU, disk, network, thread-pool, lock
  and RPC-queue use, and sets per-workflow token-bucket **rates** from central policies. Memory is not tracked (its §7
  says so).
- **How we defend / 我们如何防御** (§8 ¶4): 中：它在我们的系统里做速率控制，但不管内存；速率限制约束不了已经被接纳并保留
  的字节。字节记账器可定位为它推迟处理的"内存侧补充"。EN: It rate-limits workflows inside our systems but leaves memory
  out; a rate does not bound bytes already admitted and retained. A byte accountant is the memory-side complement it
  defers.

#### 25. SafeLoad — Wu, Li, Wang, …, Li, Chen, PVLDB '25 · similarity low · threat low 低 · F

- **What it does / 工作内容**: 中：阿里巴巴 AnalyticDB（C++ OLAP）中，用规则 + XGBoost + FAISS 在执行前预测 SQL 查询是否
  会 OOM，并改路由到 serverless 集群；1.5 亿条生产查询。EN: In Alibaba AnalyticDB (C++ OLAP), rules + XGBoost + FAISS
  predict before execution whether a SQL query will OOM and reroute it to a serverless cluster; 150 M production
  queries.
- **How we use it / 我们如何使用** (§8 ¶4): 中：它表明"用预测峰值与空闲内存比较来准入"不可靠，所以记账器必须计实际分配，
  而不是预测峰值。EN: It finds that admitting by comparing a predicted peak with free memory is unreliable, so an
  accountant must charge actual allocations, not predicted peaks.

### Group 4. Medium-threat works not yet in the paper / 中等威胁但尚未在正文中引用

#### 26. LeakHunter — Zhan, He, Ming, Peng, Fu, USENIX Security '26 · threat medium 中 · S

- 中：LLM + 静态分析检测 Java 中的资源泄漏型 DoS，67 个泄漏、15 个确认。区别：针对非堆句柄（文件描述符、套接字），不是
  堆 OOM，也不涉及失效的限制。**未引用；**审稿人可能把它当作"LLM 找 Java 资源耗尽 DoS"的先例。
- EN: LLM + static detection of resource-leak DoS in Java; 67 leaks, 15 confirmed. Difference: non-heap handles (file
  descriptors, sockets), not heap OOM, and no failing limits. **Not cited;** a reviewer may see it as prior "LLM finds
  Java resource-exhaustion DoS".

#### 27. HotFuzz — Blair, Mambretti, …, Egele, NDSS '20; TOPS '22 · threat medium 中 · S

- 中：对 Java 方法做微模糊测试，找算法复杂度型 DoS，TOPS 版加入空间（内存）DoS。区别：库方法级，不是通过协议可达的整个
  守护进程，也不在集群上运行。**未引用。**
- EN: Micro-fuzzing of Java methods for algorithmic-complexity DoS; the TOPS version adds spatial (memory) DoS.
  Difference: library-method level, not whole daemons reachable through the protocol, not run on clusters. **Not
  cited.**

#### 28. MPChecker (CCS '22); Crix (USENIX Security '19); LRSan (CCS '18), PeX (Sec '19) · threat medium 中 · S

- 中：缺失检查检测的谱系。MPChecker 在 Java 分布式系统中找缺失的权限检查；Crix 通过对比同类代码推断缺失检查；LRSan
  找缺少的重复检查。与我们的"绕过"相关（某条路径跳过了另一条路径做的检查）。区别：它们针对权限或内核安全检查，并依赖
  代码中的"多数做法"；我们以文档写明的限制为基准，衡量的是内存。**未引用；**建议在"绕过"处加一句。
- EN: The missing-check lineage. MPChecker finds missing permission checks in Java distributed systems; Crix infers
  missing checks by comparing peer code; LRSan finds lacking re-checks. Related to our bypass (one path skips a check
  another path applies). Difference: they target permission or kernel security checks and rely on code consensus; we
  measure memory against a documented limit. **Not cited;** one phrase at bypass is suggested.

#### 29. VulCloud — Lu, Li, ChinaXiv 2025 · threat low 低 · F

- 中：16 个分布式云系统中 243 个安全漏洞的研究；47 个导致 DoS，但只有 4 个是 OOM，且未细分；没有工具、没有新 bug；
  未经同行评审。故意不引用。
- EN: A study of 243 security vulnerabilities in 16 distributed cloud systems; 47 cause DoS but only 4 are OOM, with no
  breakdown; no tool, no new bugs; not peer-reviewed. Deliberately not cited.

#### 30. Industry practice: HTTP/2 2019 advisories, Rapid Reset (CVE-2023-44487), JEP 290, Thrift CVE-2020-13949 · supporting / low–medium · D

- 中：工业界"限制计错了量"的实例：2019 年 HTTP/2 公告中 8 个里有 6 个耗尽内存（流控窗口和流数限制不约束回复队列）；
  Rapid Reset 中"攻击者从不超过并发流数限制"，却让每个连接的在途工作无界；JEP 290 的字节限制默认关闭；Thrift 在分配前
  信任客户端给的大小。它们支持我们的发现具有普遍性，但也说明"绕过"这一现象在单个协议中早已为人所知。
- EN: Industry cases of limits that count the wrong quantity: six of the eight 2019 HTTP/2 advisories exhaust memory
  (flow-control windows and stream limits do not cap reply queues); in Rapid Reset "the attacker never exceeds the
  limit on concurrent open streams" yet in-flight work per connection is unbounded; JEP 290's byte limits are off by
  default; Thrift trusted a client-supplied size before allocating. They support generality, but also show that bypass
  in a single protocol is already known.
- **How we defend / 我们如何防御** (§7 TODO): 中：在 §7 讨论中作为普遍性证据；我们的贡献是在三个系统中系统性地给出分类和
  原因，而不是单个协议的个案。EN: Used in §7 as evidence of generality; our contribution is a systematic taxonomy with
  causes across three systems, not one protocol's incident.

#### 31. Metastable failures (OSDI '22); gray failure (HotOS '17) · threat low–medium · S

- 中：部分案例在触发停止后守护进程仍处于卡死状态（如 Hadoop U2 堆被钉住、U6 RPC 服务失效），可在讨论中联系；正文未引用。
- EN: Some of our cases leave the daemon wedged after the trigger stops (e.g. Hadoop U2, U6); a possible link in the
  discussion; not cited.

---

## 3. The remaining low-threat works, grouped / 其余低威胁工作（分组）

All are "cite in a phrase or not at all"; details and links in the README. 都属于"一句话引用或不引用"；细节和链接见
README。

| Group 组 | Works 工作 | What they do / 内容 | Why low / 为何威胁低 |
|---|---|---|---|
| A. Agents | RepoAudit, Revelio, FuzzingBrain V2, SAILOR, AgentFlow, Agora, WASABI, agentic fuzzing / concolic, CVE-Genie, PAGENT, DrillAgent, Cve2PoC, Libro, Mu et al. | 中：agent 找内存安全漏洞、复现已知 CVE、测试共识协议、重试 bug。EN: agents for memory-safety bugs, known-CVE reproduction, consensus testing, retry bugs | 中：C 内存安全或已知缺陷；没有资源限制。EN: C memory safety or known defects; no resource limits |
| B. LLM + static | LLift, OpenAnt, Argus, VulnLLM-R, LLMDFA | 中：LLM 辅助的静态分析。EN: LLM-assisted static analysis | 中：与 IRIS 同族，已在 IRIS 处处理。EN: same family as IRIS, handled there |
| C. Config / resources | pBox, ScaleCheck, config evolution (ICSE '21), "How do fixes become bugs" (cited in §4 TODO), ctest, Violet, PCheck, Ciri, ConfLogger, LogConfigLocalizer, SlsDetector, GenKubeSec, "Rethinking misconfigurations" | 中：性能隔离、规模相关 bug、配置测试与验证、LLM 配置检查。EN: performance isolation, scale bugs, configuration testing and validation, LLM configuration checks | 中：验证用户配置或关注性能；我们不改配置。EN: they validate user settings or target performance; we never change settings |
| D. OOM / exhaustion | Xu et al. JSS, worst-case fuzzers (Badger, Kelinci, Zest/JQF, PerfFuzz, Singularity, WISE, SPF-WCA, SlowFuzz), MemLock, Evil Pickles / ODDFuzz / JDD, Ghanavati et al., leak and bloat detectors, PerfBlower, AgentDoS | 中：最坏输入生成、内存消耗引导的模糊测试、反序列化炸弹、泄漏研究。EN: worst-case inputs, memory-guided fuzzing, deserialization bombs, leak studies | 中：小程序或库级、泄漏（丢失引用）而非被保留的活对象。MemLock 只在人为降低内存上限时崩溃——正是我们坚持默认堆的理由。EN: small programs or libraries; leaks are lost references, ours are live retained data. MemLock crashes only under an artificially lowered limit: the reason we insist on the shipped heap |
| E. Benchmarks | DistDebug-Bench, DDBench, CloudRaid, Mallory, Legolas | 中：已知 bug 的诊断基准、分布式系统模糊测试和故障注入。EN: diagnosis benchmarks for known bugs, distributed-system fuzzing and fault injection | 中：诊断已知 bug 或共识/部分失效 bug，非内存。EN: known-bug diagnosis or consensus/partial-failure bugs, not memory |
| F. Bug studies | COS, TaxPerf, OmegaGen, eBugs, Limplock, TaxDC, network partitions, crash recovery, upgrade failures, timeouts, fail-slow, cross-system, vicious cycles, Azure incidents, CrashTuner | 中：其他故障类别的实证研究。EN: empirical studies of other failure classes | 中：正交类别；可一句话定位。EN: orthogonal classes; one placing sentence |
| G. Overload | SEDA, Breakwater, Protego, DAGOR, TopFull, Rajomon, Pisces, Libra, Cake, 2DFQ, Facade, Yak, Broom | 中：基于延迟/吞吐的过载控制、多租户公平、大数据 JVM 的 GC 优化。EN: latency/throughput overload control, multi-tenant fairness, GC for big-data JVMs | 中：假设自己设的限制成立，不建模内存。EN: assume the limits they set hold; memory not modelled |

---

## 4. Overall assessment by claim / 按论点的总体判断

| Claim 论点 | Main threats 主要威胁 | Threat 威胁 | Status 状态 |
|---|---|---|---|
| Convergence and bypass are a defect class 汇聚与绕过是一类缺陷 | SmartConf (one example), cDep, Rapid Reset (one protocol), MPChecker/Crix (missing checks) | low–medium 低中 | Defended in §8 ¶1; MPChecker/Crix not yet cited. 已在 §8 ¶1 防御；MPChecker/Crix 未引用 |
| Unprotected accumulation 无保护累积 | ScaleLens, DR.D | medium–high 中高 | Defended in §8 ¶2 (scale, heap, malicious-only, DR.D's assumption). 已在 §8 ¶2 防御 |
| "First to show a count is not bytes" "首次指出计数≠字节" | SmartConf, KIP-72, ES breakers | medium 中 | Not claimed: §8 concedes KIP-72. 不作此声称：§8 已承认 KIP-72 |
| No prior work treats a failing documented limit as a defect class 无前人把失效的文档限制当作缺陷类 | none found in 4 rounds | — | Stated in §8 ¶1 ("we are not aware of"). Recheck ScaleLens before submission. 已写入；投稿前复查 ScaleLens |
| AI pipeline as contribution AI 流水线作为贡献 | Red Team, Big Sleep, AIxCC, KNighter, AnyPoC, IRIS | high 高 | Conceded in §8 ¶3; the pipeline is not the headline. 已在 §8 ¶3 让步 |
| V1–V7 verification protocol V1–V7 验证协议 | AnyPoC, Code-Augur | low 低 | Defended and supported (FaultLine, PoC-Gym) in §8 ¶3. 已防御，且有 FaultLine、PoC-Gym 佐证 |
| Fix / node-wide accountant 修复/节点级记账器 | ES parent breaker, ITask, JRes, JDK `Bits`, Resource Containers, KIP-72, Cassandra limits, Trino/OpenSearch | high 高 | §8 ¶4 concedes and narrows to "where to charge". 已让步并收窄为"在哪里计费" |
| Confirmed / fixed counts 确认数与修复数 | KNighter 77, AnyPoC 108, ScaleLens 5/27 | medium 中 | Depends on upstream reports (O1/O2). 取决于上游报告（O1/O2） |
| Shipped defaults are what runs 默认配置才是实际运行的 | — (supported by Too many knobs) | — | §2 cites knobs15. §2 已引用 |

**Bottom line / 结论**
- 中：真正有威胁的不是"有人做过同样的事"，而是"有人做过相邻的事，审稿人可能看不出差别"：SmartConf（一例）、
  ScaleLens 和 DR.D（累积）、以及修复方案上的工业界先例。前三者已在 §8 中逐一正面回应；修复方案的说法已经收窄。四轮
  检索都没有找到把"有文档的限制却约束不住内存"作为一类缺陷来研究的工作。
- EN: The real threat is not that someone did the same thing, but that someone did an adjacent thing a reviewer may
  not tell apart: SmartConf (one example), ScaleLens and DR.D (accumulation), and the industry precedents for the
  fix. The first three are met head-on in §8, and the fix claim is already narrowed. Four search rounds found no work
  that studies "a documented limit that does not bound memory" as a defect class.

## 5. Gaps still open / 尚未补上的缺口

1. 中：PoC-Gym 只读过摘要却已在正文引用——读全文核对那句话。EN: PoC-Gym is cited from its abstract only: read it in
   full and check the sentence.
2. 中：投稿前复查 ScaleLens 是否有新版本（是否扩展到了"限制失效"）。EN: Recheck ScaleLens for a newer version before
   submission (in case it extends to failing limits).
3. 中：MPChecker/Crix（缺失检查谱系）、LeakHunter、HotFuzz 未在正文中出现；§8 现为 939 词（预算约 1 页），是否各加
   一句由 owner 决定。EN: MPChecker/Crix (missing checks), LeakHunter and HotFuzz are not in the paper; §8 is 939 words
   against a one-page budget; whether to add a phrase each is the owner's call.
4. 中：§7 的普遍性讨论（Rapid Reset、HTTP/2、JEP 290）仍是 TODO。EN: The §7 generality paragraph (Rapid Reset,
   HTTP/2, JEP 290) is still a TODO.
5. 中：README §3 的第 6 点（正文以粗心客户端案例为主，用于与 DR.D 拉开距离）和第 7 点（"为什么不直接问编码 agent"
   的对照实验）仍待 owner 决定。EN: README §3 point 6 (lead with careless-client cases, to separate us from DR.D) and
   point 7 (an unguided-agent baseline for "why not ask a coding agent directly?") still await the owner.
6. 中：O8 第二子项：owner 最终确定比较集合与定位。EN: O8 second sub-item: the owner finalizes the comparison set and
   the positioning.
