# O7 抽查 7/10 — Cassandra U9：64 KiB clustering key 的宽分区在 compaction 时把整份 row index 堆在写入线程的堆上

路径均相对 `experiments/OOM-exp/cassandra/`。"案例文件" = `cases/big-row-index-buffer--64KiB-clustering-wide-partition/big-row-index-buffer--64KiB-clustering-wide-partition.md`（514 行），下文记作 `CASE:行号`；日志记作 `logs/<运行>/<文件>:行号`（在案例目录下）。

- 案例文件：见上。无 `amendments.md`；修订写在案例文件内（CASE:333-351）。
- 索引行：`cases/_INDEX.md:143`
- 机制类别：unprotected accumulation（没有任何上限管这块内存），default（_INDEX.md:143）
- 证据状态：`verified-OOM · deployment`，判定 **true positive**（_INDEX.md:143）
- 3-a JIRA 标签：`known-open (exact: CASSANDRA-16764)`（_INDEX.md:143；`stage3-jira-check/U9.md:10`，注明"changes stage 1's `new`"）
- 3-b 客户端触发级别：`alone · data role (MODIFY); replicas by key, crash loop (confirmed 1/1)`（_INDEX.md:143；`stage3b-client-trigger/U9.md`）

## 1. 声明

Cassandra 5.0.9 默认的 BIG sstable 格式在写一个分区时（flush 或 compaction），每 64 KiB 数据块生成一个 `IndexInfo`，里面完整拷贝该块第一个和最后一个 clustering key，并全部序列化进一个堆上的 `DataOutputBuffer`，直到分区写完才释放（`BigFormatPartitionWriter.addIndexBlock:128-191`，`IndexInfo.Serializer.serialize:107-117`；CASE:108-126）。clustering key 允许到 65,535 B（`ClusteringPrefix.java:278-287`），此时每行自成一块，buffer 约为分区数据的 2 倍；buffer 以 ×1.5 拷贝扩容，扩容瞬间新旧数组同时存活（`DataOutputBuffer.java:158-181`）。案例声称没有任何配置限制它：没有计数器；`partition_size_*` guardrail 默认关闭且在 index 建完之后才检查；`column_index_cache_size` 只决定用 list 还是 buffer（CASE:136-144）。触发者：有某张表 MODIFY 权限的客户端写入一个约 1 GB、key 顶到上限的分区，之后由 compaction（手动 `nodetool compact` 或后台 STCS）触发。后果：`CompactionExecutor` 线程 `OutOfMemoryError: Java heap space`，JVM 被出厂的 `kill -9` 杀掉。出厂 yaml 对此只有一条建议（调大 index 粒度或改用 BTI 格式，`cassandra.yaml:1174-1188`），不是强制上限。

## 2. 冻结的设计和预测

- **堆与配置**：堆显式设为 2 / 4 / 6 / 8 GiB（direct 为堆的一半）。实验节点 `pc91` 有 125 GiB 内存，出厂脚本在它上面会解析出 15,872 MiB 堆（CASE:171）；案例的理由是这些值等于 `cassandra-env.sh` 在 4 / 8 / 12 / 16 GiB 内存的机器上解析出的堆（CASE:172-176）。所以 **所测堆都小于本机的出厂默认堆**，但等于小内存机器的出厂默认。容量配置全部默认；yaml 只改了目录和 `auto_snapshot: false`，干预组另加 `column_index_size: 4MiB`（CASE:151-163）。
- **各组（arm）**（CASE:233-244）：T = 测试组，1 个分区 15,000 行 × 65,535 B key，分 15 次 flush 后一次 major compaction；C = 匹配对照，行大小相同但 key 只有 16 B；I = 干预，`column_index_size: 4MiB`；S = 6 GiB 单 compaction（M 的对照）；M = 两张表同时 major compaction；B = 全默认、不做任何运维操作，只写入，靠后台 STCS compaction。T/C/I/S/M 的装载用了 `nodetool disableautocompaction` / `flush` / `compact`（CASE:217-223）。
- **预测原文**（CASE:281-287）：
  - "**T2:** 3/3 heap OOM during the major compaction, thrown in the claimed frames on a `CompactionExecutor` thread, at a merged row in [3,888, 8,748]; largest `byte[]` ≈ 729 / 1,094 MiB"
  - "**C2:** 0/3 OOM; compaction completes (one sstable, Data ≈ 985 MB, Index ≈ 1 MB); peak humongous ≤ 64 MiB."
  - "**I2:** 0/3 OOM; compaction completes, Index ≈ 31 MB; compaction time within 2× of C2"
  - "**T4:** 2/3–3/3 OOM, largest `byte[]` ≈ 1,640 MiB; if 0/3, T3 3/3. **S6** 0/3 (Index ≈ 1.97 GB written). **M6** 2/3–3/3 OOM. **B2** 3/3 OOM in background compaction (or a flush writer). **M8** boundary."
- **判定规则**（CASE:288-291）：反驳读数为 Index/Data ≈ 1.0、T2 在 2 GiB 完成、或 OOM 出现在别的栈帧；"**Largest failing budget** = the highest heap with ≥ 1 OOM of 3 in the claimed frames"。
- **冻结时间**：git 无法确认先后。§1–§4 在同一个提交 `a71f10520`（2026-11-18 21:04 EST）一次性入库；之后只有 `843bfb09b`（2026-12-08）加了一行 "Client type"（CASE:12）。冻结哈希 `0a7a3d30…3dbf`（CASE:330）我对今天的文件和 `a71f10520` 的版本各重算一次，都吻合，即 §1–§2 自首次提交以来未变；但"冻结早于读数"只有案例自述（CASE:355-356）。
- **时间自述有重叠**：stage 1 写的是 "13:38–14:20 EST"（CASE:9），stage 2 写的是 "13:50–14:50 EST"（CASE:10），而第一条计数运行 T2-1 在 14:00:18 开始、14:01:37 OOM（`logs/batch-p1.log:1-2`，`logs/T2-1/run.log:5`）。按字面，stage 1 结束晚于最早的读数。是笔误还是真实重叠，未能确认。
- **冻结后的修订 A1–A4**（CASE:333-351）：A1 工作目录改名；A2 G1 region 实为 16 MiB（设计假设 1–4 MiB）；A3 出厂 `kill -9` 使 `system.log` 没有栈，改用 hprof 取栈和直方图；A4 `compactionstats` 采样太慢，"OOM 时合并到第几行"改为由 dump 中最大数组长度推算。A1–A3 标明或属于读数前的环境事实；A4 是读数后改变了 endpoint row 的测量方式（不改变 OOM 与否的判定）。没有改动堆、负载、组别或判定规则。

## 3. 读数

| condition | 预测 | 实测（案例 CASE:386-406） | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| T2（2 GiB，测试） | 3/3 OOM，最大 `byte[]` ≈ 729 / 1,094 MiB | OOM，dump 中 1 个 764,458,560 B（729.0 MiB）数组；栈 `expandToFit:178` ← `IndexInfo$Serializer.serialize:110` ← `addIndexBlock:187` ← `CompactionTask` | 3/3 | `logs/T2-{1,2,3}/summary.txt:7-8,14-15`；`logs/T2-1/stdout-oom.txt:3`；`logs/T2-1/hprofstacks-first.txt:6,31` | 已核对 |
| C2（2 GiB，16 B key 对照） | 0/3，Index ≈ 1 MB | 完成，Index.db 745,899 B，humongous 0；compaction 7.67 / 7.70 / 8.26 s | 0/3 | `logs/C2-*/summary.txt:7-8,11`；`logs/C2-*/system-compaction.txt:61` | 已核对 |
| I2（2 GiB，`column_index_size: 4MiB`） | 0/3，Index ≈ 31 MB，耗时 ≤ 2× C2 | 完成，Index.db 30,807,049 B；7.72 / 7.92 / 7.91 s | 0/3 | `logs/I2-*/summary.txt:7-8`；`logs/I2-*/system-compaction.txt:61`；`logs/I2-1/yaml.diff:27-29` | 已核对 |
| T4（4 GiB） | 2/3–3/3，≈ 1,640 MiB | OOM，1 个 1,720,031,760 B（1,640.4 MiB）数组 | 3/3 | `logs/T4-*/summary.txt`（outcome、U9 行） | 已核对 |
| S6（6 GiB，单写入对照） | 0/3，Index ≈ 1.97 GB | 完成，Index.db 1,966,375,901 B；≈ 24 s | 0/3 | `logs/S6-*/summary.txt:7-8` | 已核对 |
| M6（6 GiB，2 个并发 compaction） | 2/3–3/3；矩阵行写 "OOM at row ≈ 13,122 of both"（CASE:241） | OOM；数组 1,640+1,094+1,094 MiB（M6-1/3），1,094+1,094 MiB（M6-2），即失败在 1,094→1,640 这一步，比 13,122 行早 | 3/3 | `logs/M6-*/summary.txt:9-10,18-19` | 已核对（次数）；失败步早于矩阵行预测 |
| B2（2 GiB，全默认，后台 compaction） | 3/3 OOM | 装载途中 OOM；数组 486+324 / 324+324 / 324+324 MiB；栈 ← `BackgroundCompactionCandidate.run:374`；客户端写入错误 13 / 83 / 13 | 3/3 | `logs/B2-*/summary.txt:3-6,11-12`；`logs/B2-*/hprofstacks-first.txt:6,31` | 已核对 |
| M8（8 GiB，2 个并发） | "boundary" | M8-1 完成（29.4 s 与 42.4 s）；M8-2、M8-3 OOM | 2/3 | `logs/M8-*/summary.txt`；`logs/M8-1/system-compaction.txt:96-97` | 已核对 |
| 负载检查 | Index/Data ∈ [1.85, 2.15] | 首次 flush 65,909,326 / 131,090,992 B，比值 1.989；15 个 sstable 共 Index 1,966,364,880 B | — | `logs/T2-1/summary.txt:3-4` | 已核对（T/S/M）；B 组日志里没有这项检查 |

另外核对：运行顺序和 24 条计数运行的结果与 `logs/batch-p1.log`、`batch-p2.log`、`batch-p3.log` 一致；`-Xms2G -Xmx2G -XX:MaxDirectMemorySize=1024M`、jar sha256 在 `logs/T2-1/run.meta:2-3`，已核对。
未找到：(a) "Live after last Full GC" 一列（1,067 / 1,159 / 903 MiB 等，CASE:388-406）——仓库摘录里只有 humongous region 行，完整 `gc.log` 在 `pc91:/mydata/s4/u9-w4/runs/`，不可达；hprof 的 total shallow（1,068 / 1,160 / 900 MiB，`logs/T2-*/summary.txt`）与之接近。(b) `concurrent_compactors` 解析为 2 的 `nodetool getconcurrentcompactors` 输出（CASE:367）；`run.meta:8` 只有 `concurrent_compactors=null`，间接证据是 M8-1 中 `CompactionExecutor:3` 和 `:4` 并行。

## 4. 记录的判定

- 结论（CASE:449-464）：true positive，`verified-OOM · deployment`。推导：T2 3/3 在声明的栈帧 OOM（未出现反驳读数）；对照 C2 0/3；干预 I2 0/3 且 compaction 时间不变；向上搜索 T4 3/3、M6 3/3（S6 0/3）、M8 2/3。按冻结规则，largest failing budget = 8 GiB（2/3，两个并发 compaction）；单写入为 4 GiB，6 GiB 单写入不失败（CASE:466-471）。
- V1–V7（判定必须满足的七条：V1 重复 ≥ 3 次、V2 匹配对照、V3 独立测量、V4 干预消除 endpoint、V5 首个错误及持有者证据、V6 容量配置为默认、V7 堆预算可接受；`verification-protocol.md:196-199`）：案例对固定条件 T2 逐条标为满足（CASE:484-494）。V3 注明没有可比较的计数器 K，只有独立测量 U。V7 依据"堆 ≥ 512 MiB 即满足"的 standing rule。干预和对照只在 2 GiB 做；4 GiB 无对照/干预，6、8 GiB 无干预，案例自己写明（CASE:479-481, 514）。
- 严格与宽松判定：案例没有区分两种判定，没有 "owner call"。
- 排除或重跑：没有计数运行被排除。`SHAKE0-harnessbug`（探测脚本误把 JVM 参数里的 `OnOutOfMemoryError` 当成 OOM）和 `SHAKE` 是声明为不计数的试运行（CASE:348-351；`logs/SHAKE0-harnessbug/result.txt:3-6`）。T3 按设计未运行（T4 不是 0/3）。

## 5. 复核时值得看的点

1. **冻结先后无法由 git 证明，且自述时间重叠**：设计和结果同一提交入库；stage 1 "13:38–14:20" 与 stage 2 "13:50–14:50"、T2-1 14:00 开始（CASE:9-10；`logs/batch-p1.log:1`）。
2. **堆小于本机默认**：`pc91` 的默认堆是 15,872 MiB，测试用 2–8 GiB（CASE:171-176）。单个 compaction 只在 ≤ 4 GiB 失败，6 GiB 单写入 3/3 存活；分区再大则先撞 2 GiB 数组上限，抛 `BufferOverflowException` 而不是 OOM（CASE:131, 511）。6、8 GiB 的失败需要两个这样的分区同时 compaction。
3. **负载是否现实**：15,000 行、每行 key 恰为 65,535 B；案例自己把客户端类型标为 "malicious … pathological key size, no ordinary data model"（CASE:12）。主测试组 T 用了客户端做不到的 `nodetool` 操作；只有 B2（仅 2 GiB）是纯客户端写入（`stage3b-client-trigger/U9.md` "Condition assessed"）。
4. **文档已有建议**：出厂 yaml 建议大行时调大 index 粒度，干预组用的正是这条建议；案例把它解释为"有建议、无强制上限的配置规模缺口"（CASE:500-505）。是否算"文档承诺的上限失效"由复核人判断。
5. **4 GiB 及以上的失败部分来自 G1 humongous 连续区域**而不只是字节总量（T4 存活字节 ≤ 4,039 / 4,096 MiB；CASE:423-427, 468-471）；M6、B2 的失败步都早于设计的算术预测（CASE:190, 228 对 CASE:397-403）。
6. **案例文件与索引的 JIRA 标签不一致**：案例 §1 仍写 "**Verdict: `new`**"（CASE:96），索引和 stage 3-a 已改为 `known-open (exact: CASSANDRA-16764)`。另：CASE:375-376 称负载比值检查对 B 组也通过，但 `logs/B2-*/summary.txt` 没有该项。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
