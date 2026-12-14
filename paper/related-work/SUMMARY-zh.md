# 相关工作：覆盖了哪些、与我们有多接近、我们如何防御

*2026-12-14 由 AI 应 owner 要求撰写（TODO O8），当天从中英双语版拆分而来。英文版：[`SUMMARY-en.md`](SUMMARY-en.md)。
来源：[`README.md`](README.md)（第 1–4 轮检索，完整表格和链接），以及 atc27-paper `10608b5` 中的论文正文（§8 Related
Work，加 §2 的一句）。这不是论文正文。若本文件与 README 不一致，以 README 为准；README 和两份总结一起改。*

---

## 0. 阅读说明

- **相似度**：与我们课题的接近程度（同样的系统、同样的缺陷类别、同样的方法）。
- **威胁**：审稿人提出该工作时，会在多大程度上削弱我们的某个论点。**高**：可能抢先占据某项贡献；**中**：必须正面
  比较；**低**：引用并一句话区分即可。"（修复）"表示威胁针对修复方案（TODO A18、§5），而不是针对实证研究本身。
- **阅读**：F = 读过全文；S = 只读了摘要或片段；D = 文档、JIRA 或安全公告；X = 全文摘录。
- **防御位置**：§8 ¶1–¶4 指 §8 的四段（¶1 存在却失效的限制；¶2 没有限制保护的内存；¶3 LLM agent；¶4 过载控制与内存
  记账）。"仅 README"表示论据只在我们的笔记里，尚未写进论文。

**我们要守住的论点**（PAPER-PLAN §6.0：发现是核心，流水线是辅助）：

1. **C-study**：Cassandra、HDFS/YARN、HBase 中有文档说明的容量限制，在出厂默认配置下并不能约束内存；三类机制（汇聚、
   绕过、无保护累积；以及无保护配置和组合）。
2. **C-verify**：每个报告的缺陷都按 V1–V7 协议用实际运行确认（冻结的用量 U 对容量 K 的预测、≥3 次失败运行、匹配对照、
   干预、出厂默认堆大小）。
3. **C-pipeline**：基于 CodeQL 预处理源码的 LLM agent 流水线发现了这些缺陷（辅助贡献，不作为卖点）。
4. **C-fix**：修复模式，以及可能的节点级内存记账器（TODO A18）。

---

## 1. 总览表

| # | 工作 | 发表处 | 相似度 | 威胁 | 冲击的论点 | 阅读 | 防御位置 |
|---|---|---|---|---|---|---|---|
| 1 | SmartConf | ASPLOS '18 | 高 | **高** | C-study | F | §8 ¶1 |
| 2 | ScaleLens | IEEE TSE '26 | 高 | **中高** | C-study（累积） | F | §8 ¶2 |
| 3 | DR.D | USENIX Sec '25 | 高 | **中高** | C-study（累积） | F | §8 ¶2 |
| 4 | cDep | ESEC/FSE '20 | 中 | 中 | C-study（汇聚） | F | §8 ¶1 |
| 5 | CBS | SoCC '14 | 中 | 中 | C-study（缺口铺垫） | F | §8 ¶1 |
| 6 | Yuan et al. | OSDI '14 | 中 | 低中 | C-study（缺口铺垫） | F | §8 ¶1 |
| 7 | Xu et al. OOM 研究（+JSS '17） | ISSRE '15 | 中 | 中 | C-study | F | §8 ¶2 |
| 8 | SPEX；Yin et al. | SOSP '13；SOSP '11 | 低中 | 低 | C-study（问题框架） | S | §8 ¶1 |
| 9 | Too many knobs | ESEC/FSE '15 | 低 | 支持我们 | — | F | §2 |
| 10 | Atropos | SOSP '25 | 中 | 中高 | C-study、C-fix | F | §8 ¶4 |
| 11 | gigiprofiler | OSDI '26 | 低中 | 低 | C-pipeline | F | 未引用 |
| 12 | Anthropic Red Team；Big Sleep；AIxCC | 2024–26 | 中 | 中（若以流水线为卖点则高） | C-pipeline | S/D | §8 ¶3 |
| 13 | KNighter | SOSP '25 | 中 | 低中 | C-pipeline | F | §8 ¶3 |
| 14 | AnyPoC | arXiv '26 | 中 | 中 | C-pipeline、C-verify | F | §8 ¶3 |
| 15 | IRIS（+ CodeQL Java 查询集） | ICLR '25 | 中 | 低（若声称 LLM + CodeQL 是新的则中） | C-pipeline | F | §8 ¶3 |
| 16 | FaultLine | arXiv '25 | 低中 | 低（支持 V1–V7） | C-verify | F | §8 ¶3 |
| 17 | PoC-Gym | arXiv '26 | 低中 | 低中（支持 V1–V7） | C-verify | F | §8 ¶3 |
| 18 | Code-Augur | 2026 | 低中 | 低中 | C-verify | S | 仅 README |
| 19 | ITask | SOSP '15 | 中 | **高（修复）** | C-fix | F | §8 ¶4 |
| 20 | 工业界字节记账（ES、KIP-72、Cassandra 4.0、HBase、CockroachDB、Presto） | 文档 | 中 | **高（修复）** | C-fix；"计数≠字节" | D | §8 ¶4 |
| 21 | JRes；KaffeOS/MVM/JSR-284；Resource Containers | OOPSLA '98；OSDI '00/'99 | 低中 | **高（修复）**（JRes） | C-fix | X/S | §8 ¶4 |
| 22 | JDK 直接内存预算；Netty 无 Cleaner 绕过 | 已发布代码 | 中 | 高（修复）/ 支持我们 | C-fix；绕过的例子 | 读源码 | §8 ¶4（JDK）；仅 README（Netty） |
| 23 | 拒绝/杀掉最大持有者（Trino、OpenSearch、Spark、CockroachDB） | 文档 | 低中 | 中高（修复） | C-fix | D | 仅 README |
| 24 | Retro | NSDI '15 | 中 | 中 | C-fix | F | §8 ¶4 |
| 25 | SafeLoad | PVLDB '25 | 低 | 低 | C-fix | F | §8 ¶4 |
| 26 | LeakHunter | USENIX Sec '26 | 中 | 中 | C-study、C-pipeline | S | **未引用** |
| 27 | HotFuzz | NDSS '20；TOPS '22 | 中 | 中 | C-study | S | **未引用** |
| 28 | MPChecker；Crix；LRSan/PeX | CCS '22；Sec '19；CCS '18 | 中 | 中 | C-study（绕过） | S | **未引用** |
| 29 | VulCloud | ChinaXiv '25 | 中 | 低 | C-study | F | 有意不引用 |
| 30 | 工业实践：2019 年 HTTP/2 公告、Rapid Reset、JEP 290、Thrift CVE-2020-13949 | 安全公告 | 中 | 低中（支持我们） | C-study（绕过） | D | §7 TODO |
| 31 | 亚稳态故障；灰色故障 | OSDI '22；HotOS '17 | 低 | 低中 | 讨论部分 | S | 仅 README |
| — | 其余约 60 项（见下文 §3） | — | 低 | 低 | — | 多为 S | 仅 README |

统计：`refs.bib` 中 32 条，全部已在论文中引用；README 共列约 120 项工作。

---

## 2. 主要工作逐篇说明

### 第 1 组：缺陷类别本身（冲击 C-study）

#### 1. SmartConf — Wang, Li, Hoffmann, Lu 等，ASPLOS '18 · 相似度高 · **威胁高** · F

- **工作内容**：研究 Cassandra、HBase、HDFS、MapReduce 中 80 个补丁和 54 个用户帖子里的"性能敏感配置"：约一半用于守住
  OOM 之类的硬限制，近一半补丁是修改不合适的默认值。案例 HB3813：HBase 的 `ipc.server.max.queue.size`（按个数计）在旧
  默认值 1000 时 OOM，补丁改为 100 后仍然 OOM。随后提出一个控制论运行时，在运行中自动调整这类配置。
- **相似之处**：在我们研究的同一批系统里，已经给出过"按个数计的限制在默认值下挡不住 OOM"的实例，是与我们核心发现最
  接近的先例。
- **我们如何防御（§8 ¶1）**：(1) 它把问题看作"吞吐与内存的调参权衡"，靠控制器解决；我们把限制当作"执行机制"来研究，
  发现限制按文字被执行，客户端却仍能耗尽内存。(2) 它只有一个例子；我们覆盖三个系统、三类机制，并逐个用运行确认。(3)
  调参救不了"绕过"（计的量不是实际占用的内存）和"汇聚"（各自成立的限制从不求和）。(4) 它的实验是旧版 HBase、495 MB
  预算，因此"预算太小"的质疑（W1）同样适用于它。
- **残留风险**：审稿人可能说"SmartConf 已经发现过这一点"。我们的回答依赖于三类机制的分类和跨系统证据，所以正文应以
  "汇聚"和"绕过"开篇，而不是以"计数不等于字节"开篇。

#### 2. ScaleLens — Zhu, Ayinmode, Stuardo, Gunawi, Rubio-González，IEEE TSE 2026 · 相似度高 · **威胁中高** · F

- **工作内容**：人工研究 10 个 Java 系统 JIRA 中的 444 个"可扩展性故障"（Cassandra 67、HDFS 105、HBase 36、YARN 20），
  分为 4 类根因、11 种反模式。其中 "unbound" 类 103 个，"persistent" 子类 44 个是内存增长直到 OOM 或 GC 抖动。工具通过
  字节码插桩和手写的放大负载，找出迭代次数随规模增长的循环，再用 CodeQL 切片匹配反模式。在 Cassandra 4.1、HDFS 3.4、
  Ignite 2.16 上标出 334 个代码片段（作者人工检查），报告 27 个，开发者确认 5 个。
- **相似之处**：同样的系统、同样用 CodeQL；"unbound-persistent" 与我们的"无保护累积"重叠（例如 CASSANDRA-15013 的响应
  队列）。
- **我们如何防御（§8 ¶2）**：ScaleLens 以"随规模变化"定义故障；度量的是迭代次数而不是内存；不管是否存在限制，只要容器
  在增长就标出来；靠人工检查验证；并自称与规模无关的设计缺陷与它"正交"（p. 11）。我们的缺陷在固定规模、默认配置下
  出现，并通过度量实际占用内存的运行确认。"汇聚"和"绕过"两类完全不在它的范围内。
- **残留风险**：我们的"无保护累积"案例里，若有某个随客户端数量或数据量增长，审稿人可能认为它属于 ScaleLens 的范围。
  投稿前需再查 ScaleLens 是否出了新版本（README §4 待办）。

#### 3. DR.D — Lian, Zhang, Zhao, Cao, Liu, Sun, Zhang, Yang，USENIX Security '25 · 相似度高 · **威胁中高** · F

- **工作内容**：用静态污点分析（Soot）加随机森林分类器，找出 Java Web 容器（Tomcat、Jetty、Undertow、Resin）中被长期
  保存在长生命周期集合里的请求数据，再静态评估可利用性。145 个候选，28 个经验证，得到 25 个零日漏洞、17 个 CVE；其中 14
  个有单次请求大小上限（4–200 KB），但上限挡不住保留的总量。演示 OOM 时把堆设为 2 GB，处理器需手动启用。
- **相似之处**：同样的威胁形态：客户端把 Java 服务器的堆打满；"单次请求有上限、但次数无上限"正是我们的无保护累积。
- **我们如何防御（§8 ¶2）**：(1) 它研究 Web 容器，不是分布式数据系统；(2) 只考虑恶意客户端；(3) 在 2 GB 堆、手动启用
  处理器的条件下演示，不是默认配置，也没有对照和干预；(4) 最关键的是，它的模型假设"当数据保存操作有容量限制时，攻击者
  无法耗尽 Web 容器的内存"（p. 9），而我们的"汇聚"和"绕过"恰恰推翻了这个假设。
- **残留风险**：在"无保护累积"上它确实先行一步。若正文以粗心（合法负载）客户端的案例为主、把恶意输入案例分组放置
  （README §3 第 6 点，owner 决定），能进一步拉开距离。

#### 4. cDep — Chen, Wang, Legunsen, Li, Xu，ESEC/FSE '20 · 相似度中 · 威胁中 · F

- **工作内容**：人工研究 16 个 Hadoop 生态和 OpenStack 系统文档中写明的 521 个配置依赖（其中 517 个只涉及另一个参数）。
  工具 cDep 对 Java 字节码做静态污点"着色"，在 8 个系统上找到 723 个真实依赖（448 个是新的）。论文明确把针对内存、CPU、
  端口的资源约束排除在外（§4.5.2）。
- **相似之处**：审稿人可能问"汇聚是不是一种多参数配置依赖？"
- **我们如何防御（§8 ¶1）**：cDep 只找文档或代码里"写明"的依赖，几乎全是两两之间的，而且内存约束不在其范围内；"汇聚"
  超出的那个总和在任何地方都没写，而堆大小本身也不是一个配置参数。

#### 5. CBS（"What Bugs Live in the Cloud?"）— Gunawi 等，SoCC '14 · 相似度中 · 威胁中 · F

- **工作内容**：审阅 6 个云系统（Hadoop MapReduce、HDFS、HBase、Cassandra、ZooKeeper、Flume）的 21,399 个 issue，其中
  3,655 个重要；空间和负载问题各占 4%。提到大查询导致服务器 OOM，并建议系统"知道自己的极限并拒绝请求"。
- **相似之处**：我们这些系统的经典 bug 研究，已经以轶事形式提到客户端导致的服务器 OOM。
- **我们如何防御（§8 ¶1）**：用作"缺口"的铺垫：CBS 建议"知道自己的极限"，而我们表明这些极限已经存在、有文档、却仍然
  失效，并说明原因。

#### 6. Yuan et al.（"Simple Testing Can Prevent Most Critical Failures"）— OSDI '14 · 相似度中 · 威胁低中 · F

- **工作内容**：198 个用户报告的故障（Cassandra、HBase、HDFS、MapReduce、Redis），资源泄漏或耗尽只有 5 个，且都不是
  灾难性的。
- **相似之处**：同样的系统；结论与我们相反（资源耗尽罕见且无害）。
- **我们如何防御（§8 ¶1）**：同样用作"缺口"铺垫：以往研究把资源耗尽看作罕见且良性；我们的缺陷由客户端可达，并能杀死
  守护进程。

#### 7. Xu et al. OOM 研究 — ISSRE '15（以及 JSS 2017 和 Mprof） · 相似度中 · 威胁中 · F

- **工作内容**：从论坛收集 Hadoop/Spark 应用的 276 个 OOM 案例，分析了 123 个根因：12% 来自框架缓存的数据（"很难配置
  正确的内存配额"），37% 来自意外大的运行时数据，64% 来自用户代码（原因可重叠）。JSS 版本研究 56 个 MapReduce OOM，
  Mprof 诊断出 28 个中的 23 个。
- **相似之处**：Hadoop 生态中唯一专门研究 OOM 的工作。
- **我们如何防御（§8 ¶2）**：它研究的是作业（应用）因配置、数据倾斜或用户代码导致的 OOM；我们研究的是客户端能打爆的
  守护进程。

#### 8. SPEX（SOSP '13）与 Yin et al.（SOSP '11） · 相似度低中 · 威胁低 · S

- **工作内容**：SPEX 从源码推断配置约束（3,800 条约束、743 个错误配置漏洞）；Yin 等是经典的配置错误实证研究。
- **我们如何防御（§8 ¶1）**：两者都从"一个错误的设置"出发；我们的缺陷不需要任何错误设置，默认配置下就会发生（"不要怪
  用户——连默认值本身都约束不住内存"）。

#### 9. "Hey, You Have Given Me Too Many Knobs!" — Xu 等，ESEC/FSE '15 · 支持我们 · F

- **工作内容**：分析一家商业存储系统数千客户的真实配置，以及 Apache、MySQL 的配置文件：大多数用户只改了 6.1–16.7% 的
  参数，23–33% 的参数从没人改；17.5–53.3% 的配置错误来自保留了不合适的默认值。
- **我们如何使用（§2）**：作为"部署通常运行默认值"的依据，支撑我们按系统出厂状态来研究。局限：没有 Hadoop 的配置数据，
  也没有按内存参数细分。

#### 10. Atropos — Hu, Zhang, …, Kasikci, Huang，SOSP '25 · 相似度中 · 威胁中高 · F

- **工作内容**：按请求追踪应用资源（锁、队列、内存池和缓存），过载时取消罪魁请求；6 个应用（MySQL、PostgreSQL、Apache、
  Elasticsearch、Solr、etcd），16 个真实案例，其中一个是 Elasticsearch 嵌套聚合耗尽堆。
- **我们如何防御（§8 ¶4）**：它的目标是延迟 SLO，而不是不崩溃；内存按资源池计，而不是节点级字节；它假设所追踪的资源是
  有界的，而我们问的正是这些界限是否成立。不涉及我们的三个系统。

#### 11. gigiprofiler — Hu, Huang, Zheng, Liu, Xie, Kasikci，OSDI '26 · 相似度低中 · 威胁低 · F

- **工作内容**：用 LLM 加 LLVM 污点检查识别并插桩应用自定义资源（缓冲池、缓存、日志、队列、线程池），诊断已复现的
  性能问题（C/C++：MySQL、MariaDB、PostgreSQL、Apache、llama.cpp）。
- **我们如何防御（仅 README；威胁低，未写进 §8）**：方法相似（LLM + 静态分析找应用级缓冲区），但它诊断的是已经出现的
  性能症状，把资源池当作固定容量，从不问配置的限制能否约束内存；没有 OOM、配置、JVM 或分布式数据系统。

### 第 2 组：LLM agent 与验证（冲击 C-pipeline、C-verify）

#### 12. Anthropic Frontier Red Team（2026）、Google Big Sleep（2024）、DARPA AIxCC（2025） · 相似度中 · 威胁中 · S/D

- **工作内容**：Red Team 报告用 Claude 在 25 个开源项目中找到 500 多个经验证的高危漏洞；Big Sleep 找到一个可利用的
  SQLite 栈缓冲区下溢；AIxCC 决赛找到 63 个植入漏洞中的 54 个，外加 18 个真实零日漏洞（其中 12 个在 Java 中）。
- **威胁**：如果论文以"AI agent 发现了 N 个新 bug"为卖点，威胁很高。
- **我们如何防御（§8 ¶3）**：正文直接承认"AI agent 找到很多新 bug 本身已不算成果"，并声明"我们在这方面的贡献是发现本身
  和验证协议，而不是使用了 agent"，与 PAPER-PLAN §6.0 一致。

#### 13. KNighter — Yang, Zhao, Xie, Li, Zhang，SOSP '25 · 相似度中 · 威胁低中 · F

- **工作内容**：LLM（o3-mini）把一个 Linux 修复补丁变成 Clang 静态分析检查器，扫描整个内核：92 个新 bug，77 个确认，57
  个修复，30 个 CVE。
- **我们如何防御（§8 ¶3）**：它需要一个同模式的既有修复，并且只做静态验证；只针对 C/Linux，没有资源耗尽或限制检查类。
  我们的缺陷是 Java 中的语义性执行缺口，没有先前同模式的补丁，并通过运行验证。
- **残留风险**：审稿人会拿它的"77 个确认、30 个 CVE"比较我们的确认数；这取决于 O1/O2（上游报告）。

#### 14. AnyPoC — Zhao, Yang, Wang, Yang, Zhang, Zhang（UIUC），arXiv 2026 · 相似度中 · 威胁中 · F

- **工作内容**：分析器 + PoC 生成器 + 独立证据检查器（在新的工作区里、不带生成器上下文地重跑 PoC），由 LLM 为每份报告
  挑选一个二元信号（如 sanitizer 崩溃）。12 个 C/C++/Rust/JS 系统，约 2,700 份候选报告，121 个新 bug，108 个确认，92 个
  修复。
- **相似之处**：与我们"LLM 报告 → 执行验证"的流程形状最接近。
- **我们如何防御（§8 ¶3）**：它的判定是 LLM 选的二元信号、在一台主机上只判一次；而 OOM 的判定随堆大小变化，一次"有效/
  无效"的运行无法定论。我们要求至少 3 次失败运行、匹配对照、以及能消除失败的干预。它也没有 OOM 或容量类 bug、没有
  Java、没有多守护进程集群。

#### 15. IRIS — Li, Dutta, Naik，ICLR '25（以及 CodeQL 的 Java 查询集） · 相似度中 · 威胁低（若声称 LLM + CodeQL 是新的则中） · F

- **工作内容**：CodeQL 列出候选 API，LLM 标注特定 CWE 的污点源和汇，生成自定义 CodeQL 查询，再由第二轮 LLM 过滤误报。
  在 120 个 Java CVE（路径遍历、命令注入、XSS、代码注入）上：CodeQL 检出 27 个，IRIS + GPT-4 检出 55 个；不执行任何代码。
- **相似之处**：机制上最接近我们的 stage 1–2（LLM + CodeQL 处理整个 Java 仓库）。
- **我们如何防御（§8 ¶3）**：我们明确不声称"LLM + CodeQL"这一组合是新的；容量缺陷不是污点流，而 CodeQL 的 Java 查询集中
  根本没有 "uncontrolled-allocation" 查询（C/C++、Go、Rust 有）。

#### 16. FaultLine — Nitin, Ray, Zilouchian Moghaddam，arXiv 2025 · 相似度低中 · 威胁低（支持我们） · F

- **工作内容**：三阶段 agent（数据流推理、分支条件推理、生成 PoV 测试并在 Docker 中反馈），复现**已知** CVE：100 个中
  成功 16 个（70 个是 Java）。成功标准是在漏洞版本上一次非零退出，不检查修复版本上测试是否通过。
- **我们如何使用（§8 ¶3）**：作为对比支撑 V1–V7：它接受"一次以错误退出的运行"；我们要求多次运行、对照和干预。

#### 17. PoC-Gym — Gezgin, Das, Kim, Huang, Stojkovic, Wang，arXiv 2026 · 相似度低中 · 威胁低中（支持我们） · F（2026-12-14 读完）

- **工作内容**：agent 为 20 个 Java CVE（注入和路径遍历类）写 PoC。它自己的检查要求正常退出、打印 `[VULN]` 标记并到达
  sink。338 次运行中有 116 次通过这个检查，但只有 65 次真正到达漏洞方法：44% 没有到达。认为打印标记、生成文件或副作用
  都不能证明漏洞被触发。每种配置只跑一次，没有对照，也不在修复版本上运行。
- **我们如何使用（§8 ¶3）**：独立证据：运行"成功"的信号不足以证明缺陷被触发，支持我们的匹配对照与干预。2026-12-14 已读全文，
  §8 的句子已更正（atc27-paper `5040cc9`）：原句说它的 PoC 通过的是 FaultLine 那样的检查，但它的检查要求正常退出。

#### 18. Code-Augur — Luo, Zafar, Wolff 等，2026 · 相似度低中 · 威胁低中 · S

- **工作内容**：agent 把安全假设写成源码中的断言，再用引导式模糊测试在运行时证伪；22 个新漏洞。
- **我们如何防御（仅 README）**：精神上最接近"冻结预测、由运行证伪"，但它的预测是 C 程序的输入假设，我们的是数量（用量
  U 对容量 K），在多守护进程集群上检查。目前正文未引用；如审稿人提到，用这一句回应。

### 第 3 组：过载控制与内存记账（冲击 C-fix）

本组的共同防御（§8 ¶4 末尾）：正文明确承认"节点级、按字节的准入控制并不新"，并把我们的贡献限定为"关于应在哪里计费的
证据"：在这三个系统里，现有的字节限制是局部的、按子系统的、从不求和的或默认关闭的，而内存在它们都看不到的持有点上累积；
§5 把这些证据转化为修复模式。这与 owner 2026-12-10 同意的第 4 点（收窄修复方案的说法）一致。

#### 19. ITask — Fang, Nguyen, Xu, Demsky, Lu，SOSP '15 · 相似度中 · **威胁高（修复）** · F

- **工作内容**：运行时监控器在出现"长时间无效 GC"信号时中断任务，直到堆使用降到阈值以下，被中断的输入序列化或落盘；在
  Hadoop 和 Hyracks 上，13 个 StackOverflow 上的 OOM 案例得以避免。
- **我们如何防御（§8 ¶4）**：它是面向可重启批处理任务的被动式（GC 触发）调节器，不是请求路径上的准入检查。

#### 20. 工业界的字节记账 · 相似度中 · **威胁高（修复）** · D

- **工作内容**：Elasticsearch 父断路器对子断路器求和、按字节拒绝（但其文档承认断路器"不跟踪所有内存使用"）；Kafka
  KIP-72 按字节限制排队请求，理由正是"计数只能间接约束内存"，且默认关闭；Cassandra 4.0 按节点和按客户端 IP 限制原生协议
  的在途字节（按线上字节数计）；HBase 有节点级排队调用字节上限（1 GiB，读完整个请求后才检查）；CockroachDB、Presto 有
  分层的字节监控器。
- **威胁**：KIP-72 已经提出过"计数不等于字节"的论点，所以这不能作为我们的新颖点。
- **我们如何防御（§8 ¶4）**：正文逐一引用并承认，再用上面的共同防御收窄。

#### 21. JRes（OOPSLA '98）；KaffeOS（OSDI '00）、MVM/JSR-121/JSR-284；Resource Containers（OSDI '99） · **威胁高（修复）**（JRes） · X/S

- **工作内容**：JRes 通过字节码改写，在分配时把每次分配计入分配线程，在 GC 时返还，带每线程上限和回调；KaffeOS 每进程
  一个堆、分配时扣减；Resource Containers 把服务器资源计到所服务的活动上，而不是进程上。
- **威胁**：JRes 是 A18 方向 1（分配时计费、GC 回收时返还）最接近的先例。
- **我们如何防御（§8 ¶4）**：作为先前设计引用。JRes 按线程计、每次分配都插桩（3–6% 开销），没有跨子系统的节点级预算，
  也不从缺陷分析推导计费位置；这些设计都没进入 HotSpot，因此仍需应用层记账。

#### 22. JDK 直接内存预算；Netty 无 Cleaner 的直接缓冲区 · 威胁高（修复）/ 支持我们 · 读源码

- **工作内容**：JDK 的 `Bits.reserveMemory` 在分配直接缓冲区前按字节扣减 `MaxDirectMemorySize`，靠 Cleaner 释放，满了就
  GC 再重试——正是方向 1 的机制。Netty 在 `io.netty.maxDirectMemory=-1` 时绕过 `Bits`，只计入 Netty 自己的计数器；
  Cassandra 5.0.9 和 HBase 2.6.7 在 JDK 11+ 上就运行在这种模式。
- **防御与使用**：JDK 预算在 §8 ¶4 中作为先例承认；Netty 的绕过尚未写进正文，可作为"绕过"类在库层面的例子（README）。

#### 23. 拒绝或杀掉最大持有者（Trino、OpenSearch、Spark、CockroachDB） · 威胁中高（修复） · D

- Trino 杀掉占内存最多的查询，OpenSearch 按已分配字节取消任务，Spark 让最大的消费者落盘，CockroachDB 每个连接一个字节
  监控器、从节点级池中取额度。因此 A18 方向 4 只作为"标准做法"引用，不作为贡献（README）。

#### 24. Retro — Mace, Bodík, Fonseca, Musuvathi，NSDI '15 · 相似度中 · 威胁中 · F

- **工作内容**：在 HDFS、YARN、MapReduce、HBase、ZooKeeper 中传播每个工作流的 ID，统计 CPU、磁盘、网络、线程池、锁和
  RPC 队列的使用，由集中策略设置每个工作流的令牌桶**速率**。内存不在其中（它的 §7 明说）。
- **我们如何防御（§8 ¶4）**：它在我们的系统里做速率控制，但不管内存；速率限制约束不了已经被接纳并保留的字节。字节记账器
  可定位为它推迟处理的"内存侧补充"。

#### 25. SafeLoad — Wu, Li, Wang, …, Li, Chen，PVLDB '25 · 相似度低 · 威胁低 · F

- **工作内容**：在阿里巴巴 AnalyticDB（C++ OLAP）中，用规则 + XGBoost + FAISS 在执行前预测 SQL 查询是否会 OOM，并改路由
  到 serverless 集群；1.5 亿条生产查询。
- **我们如何使用（§8 ¶4）**：它表明"用预测峰值与空闲内存比较来准入"不可靠，所以记账器必须计实际分配，而不是预测峰值。

### 第 4 组：中等威胁但尚未在正文中引用的工作

#### 26. LeakHunter — Zhan, He, Ming, Peng, Fu，USENIX Security '26 · 威胁中 · S

- 用 LLM + 静态分析检测 Java 中的资源泄漏型 DoS，67 个泄漏、15 个确认。区别：针对非堆句柄（文件描述符、套接字），不是
  堆 OOM，也不涉及失效的限制。**未引用；**审稿人可能把它当作"LLM 找 Java 资源耗尽 DoS"的先例。

#### 27. HotFuzz — Blair, Mambretti, …, Egele，NDSS '20；TOPS '22 · 威胁中 · S

- 对 Java 方法做微模糊测试，找算法复杂度型 DoS，TOPS 版加入空间（内存）DoS。区别：库方法级，而不是通过协议可达的整个
  守护进程，也不在集群上运行。**未引用。**

#### 28. MPChecker（CCS '22）；Crix（USENIX Security '19）；LRSan（CCS '18）、PeX（Sec '19） · 威胁中 · S

- 缺失检查检测这一脉络。MPChecker 在 Java 分布式系统中找缺失的权限检查；Crix 通过对比同类代码推断缺失检查；LRSan 找
  缺少的重复检查。与我们的"绕过"相关（某条路径跳过了另一条路径做的检查）。区别：它们针对权限或内核安全检查，并依赖代码
  中的"多数做法"；我们以文档写明的限制为基准，衡量的是内存。**未引用；**建议在"绕过"处加一句。

#### 29. VulCloud — Lu, Li，ChinaXiv 2025 · 威胁低 · F

- 研究 16 个分布式云系统中的 243 个安全漏洞；47 个导致 DoS，但只有 4 个是 OOM，且未细分；没有工具、没有新 bug；未经
  同行评审。有意不引用。

#### 30. 工业实践：2019 年 HTTP/2 公告、Rapid Reset（CVE-2023-44487）、JEP 290、Thrift CVE-2020-13949 · 支持我们 / 低中 · D

- 工业界"限制计错了量"的实例：2019 年 HTTP/2 的 8 个公告中有 6 个耗尽内存（流控窗口和流数限制不约束回复队列）；Rapid
  Reset 中"攻击者从不超过并发流数限制"，每个连接的在途工作却无界；JEP 290 的字节限制默认关闭；Thrift 在分配前信任客户端
  给的大小。它们支持我们发现的普遍性，但也说明"绕过"在单个协议中早已为人所知。
- **我们如何防御（§7 TODO）**：在 §7 讨论中作为普遍性证据；我们的贡献是在三个系统中系统性地给出分类和原因，而不是单个
  协议的个案。

#### 31. 亚稳态故障（OSDI '22）；灰色故障（HotOS '17） · 威胁低中 · S

- 我们的部分案例在触发停止后守护进程仍处于卡死状态（如 Hadoop U2：堆在 NameNode 整个生命周期内被钉住；U6：之后 RPC
  服务失效），可在讨论中联系；正文未引用。

---

## 3. 其余低威胁工作（分组）

都属于"一句话引用或不引用"；细节和链接见 README。

| 组 | 工作 | 内容 | 为何威胁低 |
|---|---|---|---|
| A. Agent | RepoAudit、Revelio、FuzzingBrain V2、SAILOR、AgentFlow、Agora、WASABI、agent 化模糊测试/混合执行、CVE-Genie、PAGENT、DrillAgent、Cve2PoC、Libro、Mu et al. | agent 找内存安全漏洞、复现已知 CVE、测试共识协议、重试 bug | C 语言内存安全或已知缺陷；不涉及资源限制 |
| B. LLM + 静态分析 | LLift、OpenAnt、Argus、VulnLLM-R、LLMDFA | LLM 辅助的静态分析 | 与 IRIS 同族，已在 IRIS 处处理 |
| C. 配置与资源 | pBox、ScaleCheck、配置演化（ICSE '21）、"How do fixes become bugs"（在 §4 的 TODO 中引用）、ctest、Violet、PCheck、Ciri、ConfLogger、LogConfigLocalizer、SlsDetector、GenKubeSec、"Rethinking misconfigurations" | 性能隔离、规模相关 bug、配置测试与验证、LLM 配置检查 | 它们验证用户配置或关注性能；我们从不改配置 |
| D. OOM 与资源耗尽 | Xu et al. JSS、最坏输入生成（Badger、Kelinci、Zest/JQF、PerfFuzz、Singularity、WISE、SPF-WCA、SlowFuzz）、MemLock、Evil Pickles / ODDFuzz / JDD、Ghanavati et al.、泄漏与膨胀检测器、PerfBlower、AgentDoS | 最坏输入、内存消耗引导的模糊测试、反序列化炸弹、泄漏研究 | 小程序或库级；泄漏是丢失的引用，而我们的是仍存活、被保留的数据。MemLock 只在人为降低内存上限时崩溃——正是我们坚持用默认堆的理由 |
| E. 基准 | DistDebug-Bench、DDBench、CloudRaid、Mallory、Legolas | 已知 bug 的诊断基准、分布式系统模糊测试和故障注入 | 诊断已知 bug，或共识/部分失效 bug，不涉及内存 |
| F. Bug 研究 | COS、TaxPerf、OmegaGen、eBugs、Limplock、TaxDC、网络分区、崩溃恢复、升级失败、超时、fail-slow、跨系统故障、恶性循环、Azure 事故、CrashTuner | 其他故障类别的实证研究 | 正交的类别；一句话定位即可 |
| G. 过载控制 | SEDA、Breakwater、Protego、DAGOR、TopFull、Rajomon、Pisces、Libra、Cake、2DFQ、Facade、Yak、Broom | 基于延迟/吞吐的过载控制、多租户公平、大数据 JVM 的 GC 优化 | 假设自己设的限制成立；不建模内存 |

---

## 4. 按论点的总体判断

| 论点 | 主要威胁 | 威胁 | 状态 |
|---|---|---|---|
| 汇聚与绕过是一类缺陷 | SmartConf（一例）、cDep、Rapid Reset（单个协议）、MPChecker/Crix（缺失检查） | 低中 | 已在 §8 ¶1 防御；MPChecker/Crix 尚未引用 |
| 无保护累积 | ScaleLens、DR.D | 中高 | 已在 §8 ¶2 防御（规模、堆大小、只考虑恶意客户端、DR.D 的假设） |
| "首次指出计数≠字节" | SmartConf、KIP-72、ES 断路器 | 中 | 不作此声称：§8 已承认 KIP-72 |
| 没有前人把"失效的文档限制"当作一类缺陷 | 四轮检索均未发现 | — | 已写入 §8 ¶1（"we are not aware of"）；投稿前复查 ScaleLens |
| AI 流水线作为贡献 | Red Team、Big Sleep、AIxCC、KNighter、AnyPoC、IRIS | 高 | 已在 §8 ¶3 让步；流水线不作卖点 |
| V1–V7 验证协议 | AnyPoC、Code-Augur | 低 | 已在 §8 ¶3 防御，且有 FaultLine、PoC-Gym 佐证 |
| 修复方案 / 节点级记账器 | ES 父断路器、ITask、JRes、JDK `Bits`、Resource Containers、KIP-72、Cassandra 限制、Trino/OpenSearch | 高 | §8 ¶4 已让步，并收窄为"在哪里计费" |
| 确认数与修复数 | KNighter 77、AnyPoC 108、ScaleLens 5/27 | 中 | 取决于上游报告（O1/O2） |
| 实际运行的是出厂默认配置 | —（Too many knobs 支持我们） | — | §2 已引用 knobs15 |

**结论。** 真正的威胁不是"有人做过同样的事"，而是"有人做过相邻的事，审稿人可能分不清"：SmartConf（一例）、ScaleLens
和 DR.D（累积），以及修复方案方面的工业界先例。前三者已在 §8 中逐一正面回应；修复方案的说法已经收窄。四轮检索都没有找到
把"有文档的限制却约束不住内存"作为一类缺陷来研究的工作。

## 5. 尚未补上的缺口

1. ~~PoC-Gym 只读过摘要却已引用~~：已读全文，§8 的句子已更正（2026-12-14，`5040cc9`）。
2. 投稿前复查 ScaleLens 是否有新版本（是否扩展到了"限制失效"）。
3. MPChecker/Crix（缺失检查）、LeakHunter、HotFuzz 未在正文中出现；§8 现为 939 词（预算约一页），是否各加一句由 owner
   决定。
4. §7 的普遍性讨论（Rapid Reset、HTTP/2、JEP 290）仍是 TODO。
5. README §3 第 6 点（正文以粗心客户端的案例为主，用于与 DR.D 拉开距离）和第 7 点（针对"为什么不直接让编码 agent 去找"
   的对照实验）仍待 owner 决定。
6. O8 第二子项：owner 最终确定比较集合与定位。
