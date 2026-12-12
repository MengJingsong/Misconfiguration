# 交接：出厂默认堆（A11，回应 W1）/ Handoff: the shipped default heap (A11, answers W1)

*2026-12-12 写，供新会话接手。owner 当天同意：先写"必须跑"的两个案例的设计，并把 A11 的默认堆列加进数字宏。*
*Written 2026-12-12 for a new session. Task item: [`../TODO-ATC27.md`](../TODO-ATC27.md) A11（子项"默认堆补跑"）。*

新会话开头可以直接说：**"按 `paper/a11-columns/HANDOFF-default-heap.md` 做 A11 的默认堆部分，从第 1 步开始。"**

## 为什么 / Why

论文摘要说"出厂默认设置管不住内存"，但大多数运行用的是 512 MiB–2 GiB 的堆，出厂默认堆在 125 GiB 节点上是约 30 GiB
（Cassandra 31,744 MiB；Hadoop、HBase 为 JVM 默认 ¼ RAM = 30.0 GiB；`experiments/measure-lib/systems.json`）。审稿人会说
"你把堆调小了，这本身就不是默认"。这是 2026-12-12 评估论文初稿时排在第一位的风险。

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

## 要做的事 / Steps

1. **必须跑的两个案例：先写设计，冻结后再跑。**
   - **Cassandra B31**：无凭据那组唯一没有默认堆读数的案例（案例文件写明 V7 只在 2,048 MiB 做过）。
   - **Cassandra R14**：论文图 1 的 (c) 栏（`atc27-paper` `figures/mechanisms.tex`，画的是 8 GiB 堆）。它在默认堆下不 OOM 的话，
     图 1 (c) 要换案例，告诉 owner。
   - 做法同 A17：设计里**在第一次运行之前**写明负载如何随堆放大（连接数、请求数、时间窗）、对照组、终止条件，以及
     "只有 GC 停顿"如何判定（owner 2026-12-10：单独一类，不算 OOM）。运行数据放节点的 `/mydata/...`，不留进程。
   - 节点：A17 用的 pc89、pc91 已释放；先看哪个节点上有 Cassandra 构建，和 Kerberos 补跑（A7、A19）错开。
2. **把 A11 的默认堆列加进数字宏**（`paper/draft/gen-numbers.py`，规则是"算出来，不抄"）：按上表的四类 × 三个可达性组，
   从 `default-heap-draft.md` 读（或者让 `default-heap.py` 另外输出一个机器可读的文件，不要解析 Markdown 表更好）。
   宏名按现有约定（`\<Sys><Field>`）。把输入路径加进 `overleaf-sync.sh` 的 `INPUTS`。**owner 核对 "check" 行之前，
   宏的说明里写明"草稿、未核对"。**
3. **第二档补跑（范围等 owner 定；AI 建议跑）**：客户端单独触发、需凭据、没跑过的 21 个 Cassandra 案例，去掉 R14（第 1 步）：
   C2、S2、R12、B10、U4、C4、C6、B12、R13、C8、U7、U8、U9、B17、C9、U12、B20、U14、B27、B28。
   其中 S2 在 8 GiB 已存活，可直接归"不 OOM"；B28 在 12 GiB、1000 个任务的上限处存活，U7 在 8 和 16 GiB 未到达 OOM，
   先读案例文件再决定是否还要跑。估计三个节点并行两到三天。
4. **不补跑**：需要外部条件或不可由客户端触发、没跑过的 13 个（Cassandra B6、C1、S1、R1-V、R18、B8、R23、R7、C5、C7、B15、R24；
   Hadoop B13）。表里标"未测量"。
5. **AI 建议、待 owner 确认**：没跑过的案例标"未测量"，**不按换算归组**。这会改掉 A11 里 owner 2026-12-10 定的
   "未在默认堆跑过的 case 按此换算归组"，理由是上面 A17 的教训。按机器内存规格报告（同一天定的）不变。
6. **论文**（O10，等第 1、2 步之后）：摘要第一句收窄到量过的部分，先讲无凭据那一组；§2 或 §4 写明 2 GiB 是 Hadoop、HBase
   在 8 GiB 机器上的出厂堆。改摘要前把措辞给 owner 看。

## owner 要做的 / For the owner

- 核对 `default-heap-draft.md` 里标 "check" 的行，先核对无凭据的 19 个；上面所有数都依赖它。
- 决定第 3 步的范围（只跑第 1 步的两个，还是连第二档一起）和第 5 步。
