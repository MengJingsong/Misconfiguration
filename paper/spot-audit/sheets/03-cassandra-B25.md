# O7 抽查 3/10 — Cassandra B25：`nodetool profileload` 的读采样器保留 memtable slab 切片 key，每条样本钉住 1 MiB region

- 案例文件：`experiments/OOM-exp/cassandra/cases/profileload-capacity--read-sampler-pins-slab-regions/profileload-capacity--read-sampler-pins-slab-regions.md`（557 行，下称"案例"；`logs/`、`harness/` 在同目录；无 `amendments.md`）
- 索引行：`experiments/OOM-exp/cassandra/cases/_INDEX.md:167`（表头在 `:86`）
- 机制类别：`bypass · accounting omission (U > C, K ≤ C)`（U = 实际占用内存，K = 系统自己的计数，C = 上限；即"计数没超、实际内存超了"）；Regime 列 `default`
- 证据状态：`verified-OOM · deployment`（OOM 终点；所有容量配置为出厂默认）；Verdict 列 **true positive**
- 3-a JIRA 标签：`new (related: CASSANDRA-6077, 11026 same slab-slice pattern, 16310 TopPartitionTracker only; not documented)`
- 3-b 客户端触发级别：`given operator-run profileload of ≈ 3.5 attacker tables per GiB (rare) · DDL role; profiled node only (as run: not client-triggerable, nodetool profileload)`

## 1. 声明

上限是采样器容量：`nodetool profileload` 的 `-s`（默认 256 条/采样器/表，`ProfileLoad.java:52-53`；服务端 `MaxSampler.java:45-47`、`FrequencySampler.java:60`），单位是"条目数"。案例声称：读路径采样器（`READS`、`READ_ROW_COUNT` 等）按引用保存分区 key 的 `ByteBuffer`（`Sampler.java:109-113` 的 `addSample` 不复制；调用点 `SinglePartitionReadCommand.java:915-917`、`ReadCommand.java:545`）。默认 `memtable_allocation_type: heap_buffers` 下，从 memtable 读到的 key 是一个 1 MiB 堆上 slab region 的切片（`SlabAllocator.java:197-205`），所以每条样本让整个 1 MiB `byte[]` 存活。memtable flush 后 `memtable_heap_space` 池不再计这些 region；`finishSampling` 结束后条目仍留着（`MaxSampler.java:52-63`），直到同一张表下一次 `beginSampling`。触发者：运维人员对一张又一张表运行默认参数的 `nodetool profileload <ks> <table>`，同时客户端向该表写约 1.06 MiB 的分区并立即读回。后果：节点堆 OOM（`kill -9`）。同一代码库的 `TopPartitionTracker.java:240` 用 `key.retainable()` 复制 key，案例据此称为"suspected implementation defect"。

## 2. 冻结的设计和预测

- **堆和配置**：2 GiB 堆（`MAX_HEAP_SIZE=2G`），所有容量配置为出厂默认并在每次运行开始时回读（案例 `:183-190`）。注意 2 GiB 小于 `cassandra-env.sh` 在该节点（125 GiB 内存）自动解析出的 15,872 MiB；设计因此冻结了向上的"预算阶梯"4,096 / 8,192 / 15,872 MiB（`:315-317`）。非容量选择：单节点 RF 1，每分区 9 × 122,880 B，一个写线程 28 分区/秒（`:192-195`）。
- **各组（arm）**：T = 未改构建 U + 默认 `profileload`（8 个采样器），共 16 张表依次采样；C（对照）= 同样一切但 `-a WRITES,WRITE_SIZE,LOCAL_READ_TIME,CAS_CONTENTIONS`（只开写侧采样器）；I（干预）= 构建 P（`addSample` 里用 `ByteBufferUtil.minimalBufferFor` 复制 key 的补丁，`:154-167`）+ T 的命令；D = 诊断（3 次采样 → flush → 对 t0 再采样 → 空闲 300 s，各取堆转储）。R_s = 堆转储中"只能经采样器结构到达"的 1 MiB region 数；K_pool = memtable 池计数；K_s = 采样器条目数；n_k = 第 k 次采样窗口内的读次数。
- **预测原文**（案例 `:303-312`）：
  - P1：`heap OOM **3/3** (java.lang.OutOfMemoryError: Java heap space) at session **k* ∈ [4, 10]** (point 6–7); old-gen floor rises **200–300 MiB per session** for k ≥ 1 until the OOM; at each OOM dump **R_s ≥ 800 regions** and **R_s ≥ 0.5 × live regions**, with **K_pool ≤ 1.0 × C_contract (600 MiB)** and **K_s ≤ 8 × 256 × (k*+1)**`
  - P2：`survives all 16 sessions + tail **3/3**; old-gen floor ≤ 1,100 MiB in every phase and its slope ≤ 20 MiB per session; end dump R_s ≤ 8 regions; median n_k within ± 15 % of T's`
  - P3：`survives all 16 sessions + tail **3/3**; … end dump R_s ≤ 8 regions while K_s is of the same order as T's … median n_k ≥ 0.85 × T's`
  - P4（D）：`D1: K_pool ≤ 16 MiB … R_s ≥ 0.85 × Σ_{k<3} (min(n_k, 512) − 12) …; D2: R_s falls by ≥ 0.8 × t0's share (≥ 200 regions); D3: R_s ≥ 0.95 × D2 … **D on P:** R_s ≤ 8 at D1–D3`
  - 阶梯：`4,096 MiB … (predicted OOM at k ≈ 12), 8,192 MiB … (k ≈ 24), 15,872 MiB … (k ≈ 48 …)`
- **判定规则**（`:327-331`）：行 1 = `P1 (≥ 3 OOMs, R_s and K as stated), P2 0 OOM in 3, P3 0 OOM in 3, P4 consistent` → true positive；行 2（C 或 I 也 OOM）→ retry；行 3（T 不 OOM 但增长）→ retry；行 4 → false positive。
- **时间顺序（git）**：§1–§2 在提交 `bef6bc8a6`（2026-11-24 06:07:24 -0500）入库，当时 §3、§4 均为 `pending`。结果在 `ae340f153`（2026-11-25 09:06:49 -0500）入库。日志里的运行起始时间（scope 名里的 epoch）：最早 shk-U2 09:34 EST、T1 09:38 EST，最晚 X1 12:33 EST，均晚于冻结提交。
- **预测是否被改过**：我按案例 `:350` 给出的 awk 命令对三个提交（`bef6bc8a6`、`ae340f153`、`843bfb09b`）和今天的文件分别重算 §1–§2 的 sha256，四者都是 `895b55b0…7beb7`，与 `:350` 记录一致 —— §1–§2 自冻结以来逐字未变。`:350` 写 `amendments after the freeze: none`。最后一次提交 `843bfb09b`（12-08）只在表头加了一行 `Client type`（`:12`）。
- **读数前后的偏离**（案例自己记录，未走 amendment）：节点由设计的 pc82 改为 pc99（`:364-368`，32 核而非 40 核）；Step A（读数之前）修了 harness 的设置期望值（`16MiB` vs `16777216B`）、`pgrep` 模式，以及 known-answer 检查的测试程序（第一次得 18/R_s 6，改测试程序后得 22/R_s 10，`:388-400`）。

## 3. 读数

| condition | 预测 | 实测（案例 §3.2–3.5） | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| T，2 GiB，构建 U | OOM 3/3，k* ∈ [4,10] | OOM 于 k = 7 / 6 / 7（124 / 117 / 123 s） | 3/3 | `logs/T{1,2,3}/stdout-tail.txt:1-8`；`logs/T1/summary.json:198-199`，`T2:187-188`，`T3:198-199` | 已核对（三份都有 `java.lang.OutOfMemoryError: Java heap space` → heap dump → `kill -9`；`memory.events` 均 `oom_kill 0`） |
| T 的 R_s | ≥ 800 且 ≥ 0.5 × live | 1,625 / 1,655 / 1,667，live 1,831 / 1,837 / 1,839 | — | `logs/T1/reach-oom.json`（单行）及 `summary.json:225`，`T2:210`，`T3:221` | 已核对 |
| T 的 K_pool、未计 region | K_pool ≤ 600 MiB | 184.9 / 163.8 / 154.3 MiB；未计 region = R_s | — | `logs/T1/summary.json:234,247`，`T2:219,228`，`T3:230,239` | 已核对（193,876,832 / 171,742,976 / 161,771,947 B；`uncounted_regions` = 1625 / 1655 / 1667） |
| T 的 old-gen floor | 每次 +200–300 MiB | 斜率 245–250 MiB/次；单步 132–287，首步 475–483 | — | 来自 gc.log，仓库里没有 | 未找到（gc.log 在节点上且已在清理时删除，案例 `:507-508`） |
| C（对照），2 GiB | 存活 16 次 3/3，R_s ≤ 8 | 存活 3/3，R_s 0，K_s ≈ 11.9 k | 0/3 | `logs/C1/summary.json:292-293,347`（C2、C3 同构） | 已核对（三份 `endpoint done`、`sessions_done 16`、`R_s 0`） |
| I（补丁构建 P），2 GiB | 存活 3/3，R_s ≤ 8，n_k ≥ 0.85 × T | 存活 3/3，R_s 0，K_s ≈ 19.8 k，n_k 0.97–0.99 × T | 0/3 | `logs/I1/summary.json:294-295,349`（I2、I3 同构） | 已核对（`addSample_minimalBufferFor` 在 P 上非空、U 上为空） |
| D（构建 U） | D1 R_s ≥ 717；D2 降 ≥ 200；D3 ≥ 0.95 × D2 | 816 / 540 / 540；D1 K_pool 3,839 B | — | `logs/DU/summary.json:276,285,300,324` | 已核对 |
| D（构建 P） | R_s ≤ 8 | 0 / 0 / 0 | — | `logs/DP/reach-D{1,2,3}.json` | 已核对 |
| 阶梯 4,096 / 8,192 MiB，T | OOM 于 k ≈ 12 / 24 | OOM 于 k = 14 / 29 | 1/1，1/1 | `logs/L4/`、`logs/L8/` 的 `summary.json`、`stdout-tail.txt` | 已核对（`sessions_done` 15 / 30；R_s 3,449 / 6,987） |
| 阶梯 15,872 MiB，T | OOM 于 k ≈ 48 | OOM 于 k = 54 / 53 / 53 | 3/3 | `logs/L16/summary.json:715-716,738`，`L16b`，`L16c` | 已核对（R_s 13,403 / 13,435 / 13,461） |
| 15,872 MiB，C（LC16） | —（设计：有时间则跑一次） | 存活 124 次，R_s 0 / 641 | 0/1 | `logs/LC16/summary.json:1480-1481,1535` | 已核对 |
| X1（`unslabbed_heap_buffers`）、C0a（无 profileload） | 存活（P5，非判定条件） | 均存活，R_s 0 | 0/1，0/1 | `logs/X1/`、`logs/C0a/` 的 `summary.json` | 已核对 |

说明：`logs/` 里是摘录（summary.json、reach JSON、stdout 尾部、yaml.diff、memory.events）。原始 `system.log`、`gc.log`、`rawgen.csv`、堆转储只在 pc99 的 `/mydata/s4/b25/` 上，堆转储和 gc.log 已删除（`:505-510`），无法从仓库复核。案例里的 n_k 中位数是 `harness/analyze.py:66-67` 的"上中位数"并排除 OOM 那次采样，按此算法与 summary.json 一致。

## 4. 记录的判定

- 结论原文（`:515-516`）：`**Verdict: true positive.** Status **verified-OOM · deployment** (V1–V7 met for T on build U at 2 GiB, all defaults); direction **bypass — accounting omission** (U > C, K ≤ C); interpretation **suspected implementation defect**.` 对应冻结判定表的行 1（`:11`、`:327`）。
- 分类说明（`:531-534`）：设计允许 stage 2 改标为 mixed；结论保留 bypass，理由是 OOM 只靠"未计数的持有者"按表叠加（R_s ≈ 堆的 80 %，池只有 154–185 MiB）。
- V1–V7（协议 `verification-protocol.md:193-199`；案例 `:544-550`）全部记为满足：V1 重复 3/3；V2 对照 C 0/3；V3 U（R_s，堆转储）与 K（条目数、池计数）独立测量；V4 干预 P 0/3；V5 stdout 的 OOM 序列 + OOM 转储；V6 默认配置回读；V7 2 GiB 及阶梯到 15,872 MiB。
- 预测对照表（`:489-501`）：P1 的"每次 200–300 MiB"记为 `yes as a trend; one step per lifetime below the band`；阶梯记为 `≈ 15 % later than predicted (P per session ≈ 245 MiB, not 275)`。其余记为 yes。
- 严格/宽松：案例没有 strict/lenient 或 owner call 的区分；没有被排除的读数运行。非读数运行：Step A 的 shakedown（shk-U2、shk-P，以及一次在设置回读处停下、未加载的首次尝试）和 known-answer 检查的第一次尝试（`:388-398`）。L16b/L16c/LC16 是设计 `:317` 允许的"有时间则重复"。

## 5. 复核时值得看的点

1. **堆小于该节点的默认值**：判定条件是 2 GiB，而 `cassandra-env.sh` 在 pc99 上会解析出 15,872 MiB。阶梯在 15,872 MiB 也 OOM 3/3（需依次采样 54–55 张表，约 15 分钟），对照 LC16 只跑了 1 次（`:454-474`）。
2. **触发负载是否现实**：需要运维人员连续对 7–8 张不同的表各运行一次 `profileload`，每次恰好该表正在承受"写约 1.06 MiB 分区后立即读回"的流量，且之后不再对同一张表采样；分区刻意做成 > 1 MiB，使每个 key 独占一个 region。案例自己写明更小的分区钉住更少（`:538-539`、`:552-555`）。3-b 标签为 "rare"、"as run: not client-triggerable"。
3. **对照组与干预组**：C 与 T 的差别是采样器选择（`-a`），即触发变量本身；I 是源码补丁。X1（换分配器）和 C0a（不采样）各只有 1 次，且不是判定条件（`:476-485`）。
4. **未达标/偏差的预测**：old-gen floor 的单步增量有 132–138 MiB（低于带）和 475–483 MiB（高于带）；阶梯的 OOM 位置比预测晚约 15 %（`:492`、`:500`）。floor 数据我无法从仓库核对。
5. **harness 文件时间**：`harness/run.py` 的修改时间是 2026-11-24 11:17:58 EST，`harness/table.py` 是 10:12:41 EST，都落在读数期间（T1 09:38 起，X1 12:33 起）；案例只记录了 Step A（读数前）的 harness 修改（`:394-400`）。harness 只有一次 git 提交，这些时间是文件拷贝时间还是内容改动、改了什么，未能确认。
6. **第二个会话写结论**：所有运行在第一个 stage-2 会话（09:15–12:41）完成，写作、摘录和节点清理由第二个会话（15:00–15:10）完成，它"read the readings from the node logs"（`:354-355`）；T 组"`system.log` 无 `ERROR`"这一条在摘录的 summary.json 里没有对应字段（OOM 运行没有 `system_log_errors` 键），未找到。

## 6. 复核记录
| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
