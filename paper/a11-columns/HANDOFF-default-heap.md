# 交接：出厂默认堆（A11，回应 W1）/ Handoff: the shipped default heap (A11, answers W1)

*2026-12-12 写，供新会话接手；同日改过一次：补跑对象改为按"论文哪句话缺论据"来选（owner 同意这个标准），原来按"谁能触发"分的三档作废。*
*owner 当天同意：先写第一批案例的设计，并把 A11 的默认堆列加进数字宏。*
*同日第二次改（owner 同意 AI 对本文件的评审）：开跑前加第 0 步关卡（AI 先核对 check 行、先定写法、全部纸面检查、截止日
2026-12-31）；A 批分优先级，convergence 和 combo 每格出 1 个确认就停；B31、R14 后移（它们支撑的话已有论据）。*
*同日第三次改（owner 定）：图 1 (c) 换成 R22，R14 不跑；截止日 2026-12-31 和"没跑的标未测量"确认。*
*Written 2026-12-12 for a new session. Task item: [`../TODO-ATC27.md`](../TODO-ATC27.md) A11（子项"默认堆补跑"）。*

新会话开头可以直接说：**"按 `paper/a11-columns/HANDOFF-default-heap.md` 做 A11 的默认堆部分，从第 0 步开始。"**（第 2 步不依赖第 0、1 步，可以同时做。）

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
| "五类机制在三个系统的出厂堆下都出现"（Finding 1，主打答案"上限存在但失效"） | 每个"机制 × 系统"格子至少 1 个确认，**除了 Cassandra convergence（10 个：0 确认、1 混合、9 没跑）和 Cassandra combo（2 个都没跑）** | **A 批 A1、A2**（每格 1 个确认就够） |
| "N 个无需凭据的缺陷在出厂堆下 OOM"（摘要） | 19 个里 15 确认，已够写 N = 15 | 不缺；Cassandra B31 只是补全（A3） |
| 图 1 三栏、§2 的例子都是出厂堆下成立的真实案例 | (a) Hadoop C1、(b) HBase B3 已确认；(c) 已换成 Cassandra R22（owner 2026-12-12），31,744 MiB 下 3/3（A17） | 不缺 |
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

0. **开跑前的关卡（owner 2026-12-12 同意）。下面四件做完才占节点。**
   **2026-12-17 状态：第 0 步完成，owner 同日同意 [`check-proposals.md`](check-proposals.md) 的 D1–D6（证据在 `step0/`）。A1 按 C2 → C9 → C7 → B27，C2（pc89）和 C9（pc34）同时开跑；C1、C8、R18、S1 归"按自身上界不 OOM"，C5、B31 记"未测量"，combo 一格按"没确认"写。R1-V、S2 的依据仍待补一句。**
   **2026-12-17 结果：C2 在出厂预算（31,744 MiB 堆 / 15,872 MiB direct）下 D-T 3/3 direct OOM、对照 0/1（`experiments/OOM-exp/cassandra/default-heap/C2/`），Cassandra convergence 一格已确认，A1 按停止规则结束：C7、B27 转入 B 批；C9 已按 D3 同时在跑，跑完照常入库。§3 的措辞用 (a)。**
   **同日 C9（pc34）也 D-T 3/3 direct OOM、对照 0/1（`default-heap/C9/`）。A 批到此结束：A2（S1）、A3（B31）按第 0 步不跑。下一步：owner 确认 C2、C9 两行；R1-V、S2 补依据；其余 26 个 check 行；B 批由 owner 定。**
   **同日全部完成：C2、C9 owner 确认；第二轮 [`check-proposals-2.md`](check-proposals-2.md)（E1–E6）owner 同意并落实，check 行 0，默认堆列定稿（OOM 30、不 OOM 15、混合 11、没跑 29）。剩下：B 批由 owner 定；论文正文按 §3 措辞写（O10）；R1-V 的 V6 问题若 owner 认为不满足，复查其真阳性判定。**
   **2026-12-18 B 批：owner 2026-12-17 定"跑"；纸面检查 15/15（`step0/batchB/`），裁定 F1–F5 见 [`check-proposals-3.md`](check-proposals-3.md)（owner 同意）。已入库 R12、U8、R13、U7、B20、U3、B12（yes）、B27、B10（no – survives）、C6（no – service loss only），这 8 个 re-run 行待 owner 确认；U14 在跑；U9、B28 的"按自身上界"待 owner 确认。做法同 A1，brief 模板 `~/a11-runs/mkbrief.sh`；锁客户端节点前先查是否同一 CloudLab 实验。**
   **第 2 步（数字宏）同日完成。**
   - **AI 先核对 "check" 行**：A 批 11 个和无凭据 19 个里标 "check" 的行，由 AI 读案例文件，每行给出建议类别和出处行号，
     写成一张表（`paper/a11-columns/check-proposals.md`）交 owner 确认；owner 不用从头读。有的"没跑过"可能只是关键词没
     提取到（S1 就标了 check）。owner 确认后修 `default-heap.py` 的来源再重新生成草稿，不手改草稿。
   - **先定结果怎么写**（原第 5 步第二条，提前到这里）：Cassandra convergence 一格和 combo 一格，各写"确认"和"没确认"
     两种措辞，owner 定稿后再跑，免得被说成事后改口。combo 尤其要先定：只有 S1 一个候选，纸面上就可能归"不 OOM"（见 A2）。
   - **A 批全部先做纸面检查**（做法见第 1 步的列表），结论写在各案例 `DESIGN.md` 的开头；纸面能定的不跑。
   - **截止日 2026-12-31**（owner 2026-12-12 确认）：到这天 A 批没出结果的一律标"未测量"，按预先定的措辞写论文。节点和 A5、A7、A19
     共用，B 批只有 A 批提前跑完、节点有空时才考虑。

1. **A 批：论点有洞的地方。按 A1 → A3 的优先级跑，每个案例先写设计，冻结后再跑。**
   案例目录都在 `experiments/OOM-exp/cassandra/cases/` 下。

   **A1. Cassandra convergence 这一格（Finding 1）。只要 1 个确认：第一个 D-T 3/3 出来就停，其余转入 B 批（只为分布）。**
   纸面检查之后按"最可能在出厂堆下 OOM"排序再跑，不按 3-b 可达性排。"需要外部条件"的也算：这里要证明的是机制在出厂
   堆下存在，不是谁能触发。下表按原来的可达性顺序列出，不是运行顺序。

   | Case | 3-b | 案例目录 | 已知情况 |
   |---|---|---|---|
   | B27 | 单独 · data role | `native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves` | — |
   | C2 | 单独 · data role | `coordinator_read_size_fail_threshold-concurrent-reads` | — |
   | C9 | 单独 · DDL role | `compressed_read_ahead_buffer_size--range-read-scanner-per-sstable` | direct memory 终点 |
   | C8 | 单独 · DDL role | `segment_write_buffer_size--fixed-1GiB-index-build-small-heap` | 目录名写的是"小堆"：按案例自己的算术可能直接归"不 OOM" |
   | C1 | 外部条件 · data role | `internode_application_receive_queue_capacity-multiplicity` | direct 终点。2 GiB 堆 / 512 MiB direct 下 8 个 peer 10/10；最大失败 direct 640 MiB，≥ 672 MiB 都没失败。出厂 direct 15,872 MiB 约是它的 25 倍：纸面上先看 peer 数能不能放大到这个量 |
   | C5 | 外部条件 · data role | `hints_compression-compressionBuffer--per-destination-writers` | — |
   | C7 | 外部条件 · DDL role | `repair_session_space--coordinator-merkle-tree-backlog` | — |
   | R18 | 不可由客户端触发 | `index_summary_capacity--parked-load-and-merge-overlap-2560` | 排最后 |

   **A2. Cassandra combo 这一格：S1**（外部条件 · data role，`internode_receive_queue+hint_slabs+DOB+networking_pool--direct-combo`）。
   已知：2 GiB 堆 / 768 MiB direct 下 3/3 direct OOM，**832–2048 MiB direct 都存活**；出厂 direct 是 15,872 MiB。设计里写不出
   负载如何随 direct 放大，就按纸面归"不 OOM"，这一格用预先定的"没确认"措辞。另一个候选 S2 在 8 GiB 已存活（见下）。

   **A3. B31**（bypass，单独 · 无凭据，`MessagingService.messageHandlers--per-forged-peer-handlers-never-removed`）。只是补全：
   摘要那句用已确认的 15 个就站得住，B31 最多把 15 变成 16，所以排在 A1、A2 后面。成本高：stage 2 设计里的可选组 `T-def`
   （约 154 万个伪造 peer，最长约 2.5 小时，当时没跑；3 次加对照超过 10 节点小时）。index 写着每次握手要对所有 peer 做一次
   `Collections.min`，攻击按 1/N 变慢：设计前先在纸面上估算按 1/N 变慢后能否在时间上限内到 OOM；估不出能到就不跑，标"未测量"。

   **A4 已撤（owner 2026-12-12）**：图 1 (c)（`atc27-paper` 的 `figures/mechanisms.tex`，`f2f7210`）已从 R14（只有 8 GiB 读数）
   换成 R22（31,744 MiB 下 D-T 3/3，`experiments/OOM-exp/cassandra/default-heap/R22/`）。R14 不跑，默认堆一列标"未测量"。

   - **不用跑、直接归"不 OOM"的两个**（先读案例文件确认，写明依据）：R1-V（convergence，2 GiB 已存活；stage 2 的失败是
     容器上限 1536 MiB 下的 memcg kill，出厂没有容器）、S2（combo，8 GiB 已存活）。"小堆存活所以出厂堆也存活"只在两个条件
     下成立：负载和上限都不随 RAM 放大得比堆快；那次存活的运行没有被时长或操作数提前截断（B23 的教训：按堆放大的操作数
     让攻击提前结束）。依据里写明这两点。
     另有 C10（convergence）草稿标"混合"：31 GiB 下到 120 个并发都没失败，已有读数，不用跑。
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
3. **B 批：让 Finding 5 的分布完整。A 批出结果后由 owner 决定跑不跑；按第 0 步的截止日，多半跑不完，Finding 5 就报
   "已测 N 个中 M 个"。** 客户端可单独触发、没读数、不在 A 批里的 15 个 Cassandra 案例：B10、B12、B17、B20、B28、C6、
   R13、C4、R12、U12、U8、U9、U14、U4、U7；再加 A1 里在第一个确认之后没跑的那些 convergence 案例。
   其中 B28（12 GiB、1000 个任务的上限处存活）和 U7（8、16 GiB 未到达 OOM）先读案例文件，可能不用跑。
   跑完后 60 个"客户端单独触发"的默认堆一列就齐了。
4. **不跑**：需要外部条件的 6 个 Cassandra 案例（B6、B8、B15、R23、R24、R7）和 Hadoop B13。表里标"未测量"
   （B8 在 2 GiB 已存活，可归"不 OOM"）。
5. **owner 2026-12-12 已确认的两条**：
   - 没跑过的案例标"未测量"，**不按换算归组**。这会改掉 A11 里 owner 2026-12-10 定的"未在默认堆跑过的 case 按此换算
     归组"，理由是 A17 的教训。按机器内存规格报告（同一天定的）不变。
   - **跑之前先定好结果怎么写**（已移到第 0 步，开跑前做；owner 2026-12-12 同意）：例如 Cassandra 的 convergence 在出厂堆下
     没有确认，论文写"convergence 在 Hadoop 和 HBase 的出厂堆下确认；在 Cassandra 中成立到 X GiB 内存的机器"，主打答案
     不变但带这个限定；combo 同样写一句。（Cassandra 的不少上限是堆的比例，结果两种都有可能。）
6. **论文**（O10，等第 1、2 步之后）：摘要第一句收窄到量过的部分，先讲无凭据那一组，并写明预算范围；§2 或 §4 写明
   2 GiB 是 Hadoop、HBase 在 8 GiB 机器上的出厂堆；§4 的例子从已确认的案例里挑。改摘要前把措辞给 owner 看。

## owner 要做的 / For the owner

- 确认 AI 对 "check" 行的建议表（第 0 步，`check-proposals.md`），先确认无凭据的 19 个和 convergence 的 14 个；上面所有数都依赖它。
  其余 check 行之后再核对。
- 定稿 convergence 和 combo 两格的"确认 / 没确认"措辞（第 0 步；AI 起草后交 owner）。
- 已定（2026-12-12）：截止日 2026-12-31；没跑的标"未测量"；图 1 (c) 换成 R22。
- A 批出结果后，决定 B 批跑不跑。
