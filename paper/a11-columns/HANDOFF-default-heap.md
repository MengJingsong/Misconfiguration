# 交接：出厂默认堆（A11，回应 W1）/ Handoff: the shipped default heap (A11, answers W1)

*2026-12-12 写，供新会话接手；同日改过一次：补跑对象改为按"论文哪句话缺论据"来选（owner 同意这个标准），原来按"谁能触发"分的三档作废。*
*owner 当天同意：先写第一批案例的设计，并把 A11 的默认堆列加进数字宏。*
*Written 2026-12-12 for a new session. Task item: [`../TODO-ATC27.md`](../TODO-ATC27.md) A11（子项"默认堆补跑"）。*

新会话开头可以直接说：**"按 `paper/a11-columns/HANDOFF-default-heap.md` 做 A11 的默认堆部分，从第 1 步开始。"**

## 为什么 / Why

论文摘要说"出厂默认设置管不住内存"，但大多数运行用的是 512 MiB–2 GiB 的堆，出厂默认堆在 125 GiB 节点上是约 30 GiB
（Cassandra 31,744 MiB；Hadoop、HBase 为 JVM 默认 ¼ RAM = 30.0 GiB；`experiments/measure-lib/systems.json`）。审稿人会说
"你把堆调小了，这本身就不是默认"。这是 2026-12-12 评估论文初稿时排在第一位的风险。

## 选择标准（owner 2026-12-12 同意）/ The selection rule

**补跑按论文的哪句话缺论据来选，不按案例的属性（谁能触发、哪个系统、容易不容易跑）来选。** 做法：先写出论文要说的那
句话，再问它现在靠哪些读数站住，缺哪个就跑哪个；不支撑任何一句话的运行不做。这条标准也适用于截稿前其他所有加跑
（记在 [`../PAPER-PLAN.md`](../PAPER-PLAN.md) §6.1）。

论文里有两种主张，对默认堆的要求不同：

| 主张 | 在论文哪里 | 论据 | 要不要默认堆读数 |
|---|---|---|---|
| **机制**：上限没有管住它声称管住的内存 | 表 1 的 85 个、§4.1、§4.2 | 独立测得的占用 *U* 超过上限的承诺值 *C*（V3），与堆大小无关 | 不要。但摘要和 §3 要写明预算范围（512 MiB 到出厂堆） |
| **严重性**：出厂配置下节点真的会死 | 摘要第一句、图 1、§2 的例子、§4 点名的例子、Finding 5 | 出厂堆下的运行 | 要 |

逐句对照（数来自下面两张表，草稿未核对，所以是暂定的）：

| 论文的话 | 现在的论据 | 缺什么 |
|---|---|---|
| "五类机制在三个系统的出厂堆下都出现"（Finding 1，主打答案"上限存在但失效"） | 每个"机制 × 系统"格子至少 1 个确认，**除了 Cassandra convergence（10 个：0 确认、1 混合、9 没跑）和 Cassandra combo（2 个都没跑）** | **A 批** |
| "N 个无需凭据的缺陷在出厂堆下 OOM"（摘要） | 19 个里 15 确认 | Cassandra B31（A 批） |
| 图 1 三栏、§2 的例子都是出厂堆下成立的真实案例 | (a) Hadoop C1、(b) HBase B3 已确认 | (c) Cassandra R14（A 批） |
| §4 每类机制点名的 1–2 个例子 | — | 不用跑：例子从已确认的 28 个里挑 |
| "客户端可单独触发的 60 个里 M 个在出厂堆下 OOM"（Finding 5 的分布） | 60 个里 27 确认，22 个没读数（全在 Cassandra） | B 批；跑不完就报"已测 N 个中 M 个"，写明未测的都在 Cassandra |
| 需要外部条件的 bypass、unprotected accumulation | — | 不支撑任何一句具体的话，不跑 |

## 现在有什么 / What exists

- [`default-heap-draft.md`](default-heap-draft.md)：85 个真阳性每个一行，"默认堆下是否 OOM"。由 [`default-heap.py`](default-heap.py)
  按关键词从案例文件里提取，**40 行标了 "check"，owner 还没有人工核对**。
- [`vm-limit-cases.md`](vm-limit-cases.md)：VM limit 的四个案例（owner 2026-12-10 裁定不算堆 OOM）。
- `experiments/OOM-exp/cassandra/default-heap/`：A17 在 31,744 MiB 下重跑的 10 个 Cassandra 案例（设计、harness、结果表）。
  **新补跑照这个目录的做法**（每个案例 `DESIGN.md` → `DESIGN.FROZEN.md` → 三次运行加对照 → `RESULTS.md`，README 的结果表加一行）。

**注意**：`default-heap.py` 带任何参数运行（包括 `--help`）都会重写 `default-heap-draft.md`。只想看内容就直接读草稿文件。

## 2026-12-12 的读数 / Readings as of 2026-12-12

从草稿（`351eec15d`）和 `paper/results.py` 的 3-b 列交叉得到，脚本是临时写的，**还没有进 `gen-numbers.py`**（第 2 步）。
"无凭据"用的是 `gen-numbers.py` 的 `NOCRED` 集合。

| 默认堆下 | 全部 85 | 客户端单独触发、无凭据（19） | 客户端单独触发、需凭据（41） | 其余（25） |
|---|---|---|---|---|
| OOM | 28 | 15 | 12 | 1 |
| 不 OOM（存活 4、只有 GC 停顿 4、VM limit 2） | 10 | 2 | 4 | 4 |
| 混合或边界低于默认堆 | 12 | 1 | 4 | 7 |
| 没跑过 | 35 | 1 | 21 | 13 |

- 无凭据、OOM 的 15 个：Cassandra U2、B13、U18、B30；Hadoop C1、C5、U11、B32；HBase B1、B3、U5、B6、C7、S8、U12
  （其中 Cassandra 四个和 Hadoop C5 在草稿里标了 "check"）。不 OOM：Cassandra B9、B19。混合：HBase B11。没跑：Cassandra B31。
- A17 的教训：10 个在小堆下 OOM 的 Cassandra 案例搬到 31,744 MiB 后，6 个仍 OOM、3 个变成只有 GC 停顿、1 个存活。
  所以**小堆的结果不能外推到默认堆**。

按机制和系统拆开（同一来源，同样是暂定数；"混合"含"边界低于默认堆"）：

| 默认堆下 | OOM | 不 OOM | 混合 | 没跑 |
|---|---|---|---|---|
| **上限存在但失效（55）** | 16 | 5 | 10 | 24 |
| 　convergence（14） | 4（Hadoop 3、HBase 1） | 0 | 1 | 9（全在 Cassandra） |
| 　bypass（37） | 10 | 5 | 9 | 13 |
| 　combo（4） | 2（Hadoop 1、HBase 1） | 0 | 0 | 2（全在 Cassandra） |
| **没有有效上限（30）** | 12 | 5 | 2 | 11 |
| 　unprotected accumulation（24） | 10 | 4 | 2 | 8 |
| 　unprotected configuration（6） | 2 | 1 | 0 | 3 |

已测的 50 个里有 22 个在默认堆下不是干净的 OOM。这个数要如实写进 Finding 5，它是"按机器内存报告"的理由。
草稿里有的"混合"是关键词提取的误判（例如 HBase B11 的案例文件写着出厂 30.0 GiB 下 3/3），owner 核对时会变。

## 要做的事 / Steps

1. **A 批：论点有洞的地方，先跑。每个案例先写设计，冻结后再跑。**

   | 顺序 | Case | 机制 | 3-b | 案例目录（`experiments/OOM-exp/cassandra/cases/` 下） | 它支撑哪句话；已知情况 |
   |---|---|---|---|---|---|
   | 1 | B31 | bypass | 单独 · 无凭据 | `MessagingService.messageHandlers--per-forged-peer-handlers-never-removed` | 摘要的"无凭据 19 个"。stage 2 的设计里已有可选的 `T-def` 组（约 154 万个伪造 peer，最长约 2.5 小时），当时没跑 |
   | 2 | R14 | unprotected accumulation | 单独 · data role | `in_select_cartesian_product--select-IN-ck-product-growth-step` | 图 1 (c)（`atc27-paper` `figures/mechanisms.tex`，画的是 8 GiB 堆）。不 OOM 就换案例，告诉 owner |
   | 3 | B27 | convergence | 单独 · data role | `native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves` | Cassandra convergence 这一格 |
   | 4 | C2 | convergence | 单独 · data role | `coordinator_read_size_fail_threshold-concurrent-reads` | 同上 |
   | 5 | C9 | convergence | 单独 · DDL role | `compressed_read_ahead_buffer_size--range-read-scanner-per-sstable` | 同上（direct memory 终点） |
   | 6 | C8 | convergence | 单独 · DDL role | `segment_write_buffer_size--fixed-1GiB-index-build-small-heap` | 同上。目录名写的是"小堆"：先读案例文件，可能按它自己的算术就归"不 OOM"，不用跑 |
   | 7 | C1 | convergence | 外部条件 · data role | `internode_application_receive_queue_capacity-multiplicity` | 同上（direct memory 终点，最大失败预算 640 MiB） |
   | 8 | C5 | convergence | 外部条件 · data role | `hints_compression-compressionBuffer--per-destination-writers` | 同上 |
   | 9 | C7 | convergence | 外部条件 · DDL role | `repair_session_space--coordinator-merkle-tree-backlog` | 同上 |
   | 10 | R18 | convergence | 不可由客户端触发 | `index_summary_capacity--parked-load-and-merge-overlap-2560` | 同上；排最后 |
   | 11 | S1 | combo | 外部条件 · data role | `internode_receive_queue+hint_slabs+DOB+networking_pool--direct-combo` | Cassandra combo 这一格 |

   - **不用跑、直接归"不 OOM"的两个**（先读案例文件确认）：R1-V（convergence，2 GiB 已存活）、S2（combo，8 GiB 已存活）。
     另有 C10（convergence）草稿标"混合"：31 GiB 下到 120 个并发都没失败，已有读数，不用跑。
   - 这一批里"需要外部条件"的也要跑：这里要证明的是机制在出厂堆下存在，不是谁能触发。
   - **每个案例先做一步纸面检查**：按案例文件自己的算术，上限之和（或被占用的量）在 31,744 MiB 堆 / 15,872 MiB direct 下
     是否有一个与堆无关的上界挡住（线程数、超时、固定大小的缓冲）。挡得住就归"不 OOM（按案例自己的上界）"，写明依据，
     不花节点时间。这个方向的推断可靠；反方向（"小堆 OOM 所以大堆也 OOM"）不可靠，必须跑。
   - 做法同 A17（`experiments/OOM-exp/cassandra/default-heap/README.md` 的 "How"）：每个案例一个没参与过该案例 stage 2 的
     新 agent；与已验证的测试组相比只改预算（不设 `MAX_HEAP_SIZE`，让 `cassandra-env.sh` 自己解析）；设计里**在第一次运行
     之前**写明负载如何随堆放大、对照组、终止条件，以及"只有 GC 停顿"如何判定（owner 2026-12-10：单独一类，不算 OOM）；
     D-T ×3、D-C ×1；运行数据放节点的 `/mydata/...`，不留进程；subagent 不改仓库文件。
   - 节点：A17 用的 pc89、pc91、pc34 已释放；先看哪个节点上有 Cassandra 构建，和 Kerberos 补跑（A7、A19）错开。
2. **把 A11 的默认堆列加进数字宏**（`paper/draft/gen-numbers.py`，规则是"算出来，不抄"）：四类结果 × 机制类别、× 两个
   家族、× 三个可达性组。从 `default-heap-draft.md` 读，或者让 `default-heap.py` 另外输出一个机器可读的文件（比解析
   Markdown 表好）。宏名按现有约定（`\<Sys><Field>`）。把输入路径加进 `overleaf-sync.sh` 的 `INPUTS`。**owner 核对 "check"
   行之前，宏的说明里写明"草稿、未核对"。** 注意 `results.py` 的 `case_id` 把 Cassandra B19 读成 T2，按案例文件路径匹配。
3. **B 批：让 Finding 5 的分布完整。A 批出结果后由 owner 决定跑不跑。** 客户端可单独触发、没读数、不在 A 批里的 15 个
   Cassandra 案例：B10、B12、B17、B20、B28、C6、R13、C4、R12、U12、U8、U9、U14、U4、U7。
   其中 B28（12 GiB、1000 个任务的上限处存活）和 U7（8、16 GiB 未到达 OOM）先读案例文件，可能不用跑。
   跑完后 60 个"客户端单独触发"的默认堆一列就齐了。
4. **不跑**：需要外部条件的 6 个 Cassandra 案例（B6、B8、B15、R23、R24、R7）和 Hadoop B13。表里标"未测量"
   （B8 在 2 GiB 已存活，可归"不 OOM"）。
5. **AI 建议、待 owner 确认的两条**：
   - 没跑过的案例标"未测量"，**不按换算归组**。这会改掉 A11 里 owner 2026-12-10 定的"未在默认堆跑过的 case 按此换算
     归组"，理由是 A17 的教训。按机器内存规格报告（同一天定的）不变。
   - **跑之前先定好结果怎么写**：如果 Cassandra 的 convergence 多数在出厂堆下不 OOM，论文写"convergence 在 Hadoop 和
     HBase 的出厂堆下确认；在 Cassandra 中成立到 X GiB 内存的机器"，主打答案不变但带这个限定。结果出来之前定下，
     免得被说成事后改口。（Cassandra 的不少上限是堆的比例，结果两种都有可能。）
6. **论文**（O10，等第 1、2 步之后）：摘要第一句收窄到量过的部分，先讲无凭据那一组，并写明预算范围；§2 或 §4 写明
   2 GiB 是 Hadoop、HBase 在 8 GiB 机器上的出厂堆；§4 的例子从已确认的案例里挑。改摘要前把措辞给 owner 看。

## owner 要做的 / For the owner

- 核对 `default-heap-draft.md` 里标 "check" 的行，先核对无凭据的 19 个和 convergence 的 14 个；上面所有数都依赖它。
- 确认第 5 步的两条。
- A 批出结果后，决定 B 批跑不跑。
