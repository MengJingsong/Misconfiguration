# O7 抽查 2/10 — Cassandra B23：`maxHintsInProgress` 的按目的地计数器从不计数，hint 任务在非副本协调者上无界排队直至堆 OOM

路径均相对 `experiments/OOM-exp/cassandra/`；"案例文件" = `cases/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator/<同名>.md`，"logs/" 指其旁边的 `logs/`。

- 案例文件：见上（628 行，65 KB）；无 `amendments.md`
- 索引行：`cases/_INDEX.md:163`
- 机制类别：bypass · enforcement failure（上限存在但检查永远不触发），默认配置（`_INDEX.md:163`）
- 证据状态：verified-OOM · deployment（`_INDEX.md:163`，注明 "owner ruling 2026-11-23: single-token placement E2 / tmpfs peers E3 count as deployment"）；判定 **true positive**
- 3-a JIRA 标签：known-open (exact: CASSANDRA-10825)（`_INDEX.md:163`；`stage3-jira-check/B23.md:12`）
- 3-b 客户端触发级别：given a replica down · data role (MODIFY)；在出厂 16-vnode 环上挑选不落在协调者上的 key，confirmed 2/2（`_INDEX.md:163`；`stage3b-client-trigger/B23.md:205`）

## 1. 声明

`StorageProxy.checkHintOverload`（`StorageProxy.java:1585-1599`）承诺：协调者上在途 hint 任务数 K（JMX `TotalHintsInProgress`）超过 `maxHintsInProgress`（默认 128 × 核数，40 核节点为 5,120 个任务）时拒绝写入，源码注释为 "avoid OOMing due to excess hints"（案例文件:101-104）。案例声称该检查永远不会触发：按目的地计数器 `hintsInProgress` 是裸的 Guava `CacheLoader` 而不是 `LoadingCache`（`:202-208`），`getHintsInProgressFor` 直接调 `load()`（`:2764-2768`），每次读写都落在新的 `AtomicInteger(0)` 上，`&&` 第二项恒为假（案例文件:168-174）。触发方式：一个副本宕机时，客户端经一个**不是该分区副本**的协调者以 CL=ONE 写 64,000 B 的值；存活副本应答后，每个写在协调者无界的 MutationStage 队列上留下一个持有整个 `Mutation`（约 2 × 64 KB）的 hint 任务；唯一的 hint 写线程在 3 × 32 MiB slab 上限处阻塞，只能按本地盘 fsync 速度排空（案例文件:143-177）。后果：协调者 Java 堆 OOM。客户端类型记为 "careless"（200 线程不限速写，案例文件:12）。

## 2. 冻结的设计和预测

- **预算与配置**：协调者 n1 堆 2 GiB（手工 `MAX_HEAP_SIZE=2G`，**小于出厂默认**；项目规则 V7 = "预算是部署可接受的值"，≥ 512 MiB 即满足，2 GiB 为"理想值"），直接内存 15,872M，无 cgroup 限制；所有容量约束为 5.0.9 默认（案例文件:207-229）。预算向上搜索 2 → 4 → 8 → 15,872 MiB（:229, :331）。
- **环境偏离（设计中已披露）**：E1 三个实例同机 loopback；E2 `num_tokens: 1` + `initial_token`，使几乎所有写都走"协调者非副本"路径（出厂为 16 vnodes）；E3 n2/n3 的数据放 tmpfs、堆 8 GiB，n1 的数据和 hints 在本地机械盘；E4 压测客户端同机（:231-246）。
- **各组（arm）**：T = 原版、n3 宕机；C（对照）= 原版、n3 在线；I（干预）= n1 打 `hintsInProgress-LoadingCache.diff` 补丁、n3 宕机；X（可选）= 1 MiB 值，原版与补丁版；各 ×3。
- **预测原文**（案例文件:295-297）：
  - T："K passes 5,120 within ≈ 10 s of load with **0 refusals** … **Java heap OOM** at K ≈ 11–15 k, within ≈ 30–120 s of load start … Dump: ≥ 10 k hint tasks holding ≥ 1.2 GiB of 64 KB `byte[]`. **3/3.**"
  - C："No hints (K = 0); old gen after GC ≤ 0.6 GiB; all 200,000 writes complete; **no OOM 0/3**."
  - I："Refusals start when K > 5,120 … K plateaus at ≤ ≈ 5,300 … old gen after GC ≤ ≈ 1.1 GiB … **no OOM 0/3**."
  - 预算（:333-334）："Predicted: OOM at 4 and 8 GiB … 15,872 MiB … fails only if λ·s − D ≥ ≈ 200 MB/s for ≈ 60 s; otherwise boundary."
  - 判定规则（:299-300）："If T survives with K > 5,120 and 0 refusals but no OOM … that is a **verified-gap (U > C, K > C)** → retry with a longer/larger load"。
- **冻结时间**：文件自述 2026-11-21 08:13（纽约时间）冻结，§1–§2 的 sha256 `7bcbfda7…ee64d74`（:354）；运行 08:16–10:30（`logs/seq.log`）。
- **git 能确认什么**：案例文件第一次提交是 `7c274d968`（2026-11-23 11:16），此时 §3/§4 为 "pending"，但**同一提交已带入 smoke/K1/T/C/I/B4G 的日志**（154 个文件）；结果写入是 `e96be53cd`（11-23 11:34）。所以"设计先于读数"**不能由 git 确认**（未能确认），只有文件自述的时间和哈希。我对四个提交及当前文件重算 §1–§2 的 sha256，五次均等于 `7bcbfda7…`：自首次提交以来预测未改动。无 amendment；§3 列出 7 条执行偏离（:388-409），其中第 3 条影响读数方式：stress 默认先做 50,000 次 warm-up，2 GiB 的 T 全部在 warm-up 内 OOM，读数取自 n1 的 JMX 和日志而非 stress 汇总。

## 3. 读数

K = `TotalHintsInProgress`；拒绝数 = Write `Unavailables`；L = 负载开始。全部在 pc75（40 核，125 GiB）。

| condition | 预测 | 实测 | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| T，2 GiB，64,000 B | OOM，K≈11–15 k，0 拒绝 | 堆 OOM；K max 15,304 / 15,439 / 15,353；拒绝 0；n1 在 L+109 / 97 / 51 s 死亡 | 3/3 | `logs/T{1,2,3}/summary.txt:1`、`oom-grep.txt:1`、`logs/seq.log:2,4,6` | 已核对（`java.lang.OutOfMemoryError: Java heap space`，`T1/n1-oom-context.txt:5`）。"抛出于 L+16–18 s" 由节点上 gc.log 推出，未能核对 |
| T 的堆转储持有者 | ≥ 10 k 任务，≥ 1.2 GiB | T1：15,572 个 `StorageProxy$7`；31,146 个 64 KB 数组 = 1,902.2 MiB / 2,023 MiB | — | `logs/T1/hprofhist.txt:2,40` 及末尾 | 已核对；抛出线程栈 `StorageProxy.java:1269 ← mutate:955` 见 `T1/hprofstacks.txt:448-450` |
| C（n3 在线），2 GiB | K=0，无 hint，无 OOM | 存活；K max 0；250,000 写全部完成；GC 后老年代 353 / 269 / 329 MiB；但 C1、C3 产生 1,156 / 1,693 个 hint | 0/3 | `logs/C{1,2,3}/summary.txt:1` | 已核对（"No hints" 字面未中，案例文件:490-492 已说明来源未追查） |
| I（补丁版），2 GiB | K>5,120 起拒绝，无 OOM | 存活；K max 5,121；拒绝 178,208 / 176,973 / 176,366；GC 后 730 / 724 / 723 MiB | 0/3 | `logs/I{1,2,3}/summary.txt:1` | 已核对计数；"Too many in flight hints" 报错文本在 `logs/` 摘录中未找到 |
| 预算 4 GiB | OOM | 堆 OOM；K max 31.6–31.8 k；B4G 第 1 次 JVM 未自杀，由 harness 杀掉（记录为 `alive=1`） | 3/3（自行退出 2/3） | `logs/B4G*/summary.txt:1`、`B4G/oom-timeline.txt:16-26`、`logs/seq.log:21` | 已核对 |
| 预算 8 GiB | OOM | 堆 OOM；K max 64.5–67.0 k | 3/3 | `logs/B8G*/summary.txt:1` | 已核对 |
| 预算 15,872 MiB | 两种结果都允许 | 堆 OOM；K max 127.7–130.9 k；n1 在 L+389–416 s 死亡 | 3/3 | `logs/B15872M*/summary.txt:1` | 已核对。多数预算运行 `summary.txt` 中 `unavail=-1`（结束时 JMX 已不可读）；表中"拒绝 0"取自最后一个可读的 poll 样本（如 `B15872M/poll1-every5s.log` 倒数第 2 行） |
| X，1 MiB 值，2 GiB | 原版与补丁版都 OOM，K≈1,500–1,800 | 都 OOM；K max 1,800（XT1），1,797 / 1,807 / 1,814（XI1–3），拒绝 0 | 1/1，3/3 | `logs/X*/summary.txt:1` | 已核对（XT1 的拒绝数为 -1，不可读） |
| 默认值 5,120、配置差异 | — | `MaxHintsInProgress=5120`；n1 配置只改了集群名、token、地址、目录、JMX 端口、GC 日志 | — | `logs/T1/driver.log:40`、`T1/n1-conf.diff`、`T1/n1-cmdline-excerpt.txt` | 已核对 |

原始数据（n1 的 `gc.log`、`system.log`、`stdout.txt`、T1 堆转储）只在 `pc75:/mydata/s4/b23/`，本次不可达。

**"已验证 OOM" 与 "仅服务中断" 的关系（本案例专项）。** 两条记录是不同堆、不同节点上的不同运行，并不互相否定：

| | 抛出 `OutOfMemoryError` | 仅服务中断、无 OOM |
|---|---|---|
| 堆 | 2 GiB、4 GiB、8 GiB、15,872 MiB（均手工设定） | 31,744 MiB（`cassandra-env.sh` 在 G1 下自动解析的出厂默认） |
| 节点 / 日期 | pc75，40 核，上限 5,120，2026-11-21 | pc89，32 核，上限 4,096，hint 盘慢 4–5 倍，2026-12-10 |
| 结果 | 各 3/3 堆 OOM，0 拒绝 | D-T 0/3 OOM（观察上限 1,200 s）；K max 257.7–259.6 k（上限的 63 倍），0 拒绝；Full GC 后堆占 99.6 %，STW ≥ 99 % 持续 6–17 分钟；客户端 850,000 次操作结束后 n1 恢复；对照 D-C 0/1 |
| 出处 | 案例文件:433-456，上表 | `default-heap/README.md:53`；`default-heap/B23/RESULTS.md:9-11, 27-52, 61` |

也就是说：上限被绕过（K 远超上限、0 次拒绝）在所有堆下都成立；`OutOfMemoryError` 只在 ≤ 15,872 MiB 的手工堆上观察到；在真实出厂默认堆 31,744 MiB 上只观察到 GC 服务中断。`RESULTS.md:110-112` 写明节点与堆两个因素没有分开（pc89 上没有重跑 2 GiB 的 T）。

## 4. 记录的判定

- 结论（案例文件:537-538）："**Verdict: true positive.** Protocol status: **`verified-OOM · deployment`**, direction **bypass · enforcement failure** (U > C, K > C, 0 refusals)."；判定所依据的固定条件是 2 GiB 的 T 组。
- V1–V7（:548-556，均记为满足）：V1 重复 = T1–T3 3/3；V2 对照 = C 0/3；V3 独立测量 = JMX 老年代 + 堆转储，与 K 一致；V4 干预 = I 0/3；V5 首发错误 = heap OOM + 转储中的持有者；V6 默认约束 = 仅 I/X-I 改了构建；V7 预算 = 2 GiB 按常设规则满足。
- 与冻结预测的差异（:558-573，文件自己列出）：OOM 抛出早于预测窗口（16–18 s，预测 30–120 s）；K 落在预测区间上沿（15.3–15.4 k，预测 11–15 k）；λ·s 为 240–299 MB/s（预测 ≥ 300）；C 中出现少量 hint。
- owner 裁定 2026-11-23（:621-628）：E2/E3 与非 token-aware 客户端仍算 deployment；B4G 第 1 次算 OOM 运行。案例文件在裁定前写明 "The owner may rule that E2 … make it `diagnostic`; the verdict (true positive) would not change"（:603-604）。
- 排除/重跑：无运行被排除或判为无效；K1（校准运行，也 OOM）不计入 V1；写 §3–§4 的是 11-23 的第二个会话，依据节点日志，未重跑（:358-362）。

## 5. 复核时值得看的点

1. **"最大失败预算 = 默认堆" 这一说法已被后来的记录推翻，但案例文件和索引行未更新。** 案例文件:545、:556 与 `_INDEX.md:163` 称 15,872 MiB 是 `cassandra-env.sh` 在该节点上解析的堆；`default-heap/README.md`（"Why" 一节）说明 G1 下出厂默认是 31,744 MiB，15,872 MiB 是 CMS 的上限值。31,744 MiB 下 0/3 OOM（见 §3 专项表）。
2. **判定依据的堆（2 GiB）小于出厂默认**，按项目 V7 规则算可接受预算；在出厂默认堆上的终点是服务中断而非 OOM，且那次换了节点（核数、盘速不同），两个因素未分开（`default-heap/B23/RESULTS.md:110-112`）。
3. **设计先于读数无法由 git 证明**：首次提交（11-23）已同时含设计和部分日志；只有自述的 08:13 冻结时间和哈希。另：harness 文件 mtime 为 11-21 08:16 起，而 §2.10 的计划写 09:00 才开始（案例文件:340）。
4. **拓扑**：单 token 布局让 100 % 的写走非副本协调者路径，副本节点用 tmpfs；出厂 16 vnodes 下只有部分写如此（案例文件:597-604）。后来的 3-b 在 16-vnode 环、2 GiB 下复现 2/2（`stage3b-client-trigger/B23.md:143-149`），其中 R1 没有堆转储。
5. **JIRA 新颖性前后不一**：案例文件 §1.4 结论为 "**new**"（:132-133），3-a 标签为 known-open (exact: CASSANDRA-10825)（`stage3-jira-check/B23.md:12, 35-39`，称该 issue 的评论已指出同一根因）。
6. **干预的代价与隔离性**：补丁版拒绝了约 71 % 的写（176–178 k / 250 k）才存活（案例文件:553）；X 组显示即使计数器修好，1 MiB 值下仍 3/3 OOM（上限按任务数而非字节计）。B4G 第 1 次的 OOM 时间线靠事后从节点日志重建（`logs/B4G/oom-timeline.txt`）。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
