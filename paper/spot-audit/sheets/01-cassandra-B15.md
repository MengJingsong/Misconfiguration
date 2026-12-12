# O7 抽查 1/10 — Cassandra B15：commit log 由 8 GiB 堆写出、在 1 GiB 堆上重放且数据盘卡顿时，重放队列撑爆堆

路径均相对 `experiments/OOM-exp/cassandra/`。"案例文件" = `cases/commitlog_max_outstanding_replay_bytes--smaller-heap-restart/commitlog_max_outstanding_replay_bytes--smaller-heap-restart.md`（529 行，下文写作 `CF:行号`）；`RA` = 同目录 `logs/replay-arms.txt`；`WI` = `logs/writer-images.txt`。

- 案例文件：见上；原始材料 `harness/`（11 个文件）、`logs/`（7 个摘录文件）；没有 `amendments.md`（修订写在 CF:355-382）。
- 索引行：`cases/_INDEX.md:134`。
- 机制类别：`bypass · accounting mismatch`（绕过单个上限；计数单位与实际占用不符），Regime `default`（_INDEX.md:134 第 2、3 列）。
- 证据状态：`verified-OOM · deployment`。索引行该单元格仍写 "(proposed, pending the researcher's review of §2.3 (a) heap change between writer and replayer…"（_INDEX.md:134 第 4 列，被截断）；案例文件 CF:488-490 写 owner 于 2026-11-18 已接受。Verdict 列：`true positive`。
- 3-a JIRA 标签：`known-fixed (incomplete) (partial: CASSANDRA-8639; fix in 5.0.9 bounds serialized bytes, not heap)`（_INDEX.md:134；`stage3-jira-check/B15.md`）。
- 3-b 客户端触发级别：`given crash + restart at a smaller heap + replay disk stall · data role; restarting replica only`（_INDEX.md:134；`stage3b-client-trigger/B15.md`，其中称三个节点侧事件合在一起 "rare"）。

## 1. 声明

- 上限：commit log 重放队列的上限 `cassandra.commitlog_max_outstanding_replay_bytes`（默认 64 MiB）和 `..._replay_count`（默认 1,024 条），`config/CassandraRelevantProperties.java:114-115`；检查点在 `CommitLogReplayer.handleMutation`（`db/commitlog/CommitLogReplayer.java:513-531`）：读线程 `main` 在 `futures.size() > 1024` 或 `pendingMutationBytes > 64 MiB` 时等待（CF:51-57）。
- 声明的失效方式有两层（CF:29-42）：(1) 该上限按**序列化字节**计数，而排队的已反序列化 mutation 占堆约为其 14–15 倍；(2) 重放量由**写日志的那个 JVM** 的 memtable 池（堆/4）决定，与重放的 JVM 无关（候选 OC-59，CF:49）。
- 触发条件：普通写入负载（每条 INSERT 一个 5,900 项的 `map<int,int>`，序列化约 63.7 KiB，记作 P64；64 并发）→ 节点崩溃 → 在更小的堆上重启 → 重放期间数据盘卡顿（dm-delay，每次写 30 s，持续 120 s）。flush 完不成，32 个 `MutationStage` 线程阻塞在 `MemtableAllocator.SubAllocator.allocate`，读线程继续反序列化并排队（CF:111-131）。
- 后果：启动（重放）阶段 `java.lang.OutOfMemoryError: Java heap space`，节点起不来。客户端只负责写入；崩溃、换小堆、盘卡顿都是节点侧事件（CF:12 "careless"）。
- 前例 B8：同一上限，用删除 sstable + Byteman 注入 flush 停顿得到 OOM，标为 diagnostic；B15 想把这两个偏离换成"部署中会发生的事件"（CF:65-80）。

## 2. 冻结的设计和预测

- 堆与配置：写入方 `MAX_HEAP_SIZE=8192M`，重放方 `1024M`（搜索 1,280 / 1,536 M）；两者都是手工设定，不是这台 62 GiB 节点上公式解析出的默认堆（CF:170 称它们分别代表 16 GiB 和 2 GiB 内存节点的解析值）。容量类设置全部为出厂默认（CF:156-170）；只有干预组把 count 改为 64。V7（预算可接受）依据的是"≥ 512 MiB 即可"的固定规则（CF:172）。
- 各组（CF:237-247）：L = 8 GiB 写入方的崩溃镜像，K = 1 GiB 写入方的镜像。N = L 镜像、1 GiB、无卡顿；T = L、1 GiB、卡顿（**测试组**）；C = K、1 GiB、卡顿（**对照组**）；I = T 加 `-Dcassandra.commitlog_max_outstanding_replay_count=64`（**干预组**）；U = 向上找堆边界。
- 预测原文（CF:285-290）：
  - N: "started, ≤ 90 s after JVM start"；"0–1 Full GC in replay; live `Mutation`s ≤ 20 at +15 s; tail 1,450–2,600 mutations"
  - T: "**heap OOM in replay 3/3**, within ≈ 20–120 s of T_r"；"histogram before death: ≈ 1,000–1,030 live `Mutation`s (K ≈ 62–64 MiB) and U ≈ 0.85–0.95 GiB, D2 ≈ 256 MiB; GC live after Full GC → ≥ 95 % before the error"
  - C: "started 3/3 (after the stall clears)"；"tail ≤ 450; live `Mutation`s ≤ 450 at +15 s; max live after Full GC ≤ 75 %"
  - I: "started 3/3, slower (≈ 3–5 min)"；"live `Mutation`s ≤ 65; U ≤ 70 MiB; every mutation replayed"
  - U 1,536: "OOM or GC service loss (borderline)"；U 2,048: "started (≈ 77 % live)"
- 有效性门（CF:253-262）：G1 L 镜像尾部 ≥ 1,450 条；G2 "in every fault arm the T_r + 30 s thread dump shows at least one `MemtableFlushWriter` thread in `FileChannel.force` / `fsync` (or blocked in the flush) **and** `MutationStage` threads parked in `MemtableAllocator$SubAllocator.allocate`; otherwise the arm is `invalid (fault not engaged)`"；G3 "C arms' tails ≤ 450 replayed mutations"。
- 判定规则（CF:318-321）：T OOM 且 U ≫ C、K ≤ C → bypass · accounting mismatch；`deployment` 仅当 owner 接受 §2.3 (a) 换堆是部署事件、(b) 存储卡顿是可接受的外部故障，否则 `diagnostic`。
- 时间顺序：**git 未能确认设计先于读数**。案例文件只有 3 次提交；第一次 `a2fd635b1`（2026-11-18 10:33 EST）已同时包含 §2 和全部 §3/§4 及日志。能确认的是：按 CF:323 的方法重算，今天的文件和三次提交（`a2fd635b1`、`a55707490`、`843bfb09b`）的 §1–§2 哈希都是 `be36c76a…3355d6`，即 §1–§2 自首次提交后没变。之后的两次提交只加了 CF:488-490 的 owner 接受段和 CF:12 的 Client type 行。
- 文件内自述的时间有一处对不上：CF:9 写 stage 1（设计）"≈ 08:00–08:40"，CF:10 和 CF:327 写 stage 2 在 08:09 核对了冻结哈希，`logs/series.txt:1` 显示系列在节点时间 06:15:30 开始（日志里 UTC 13:24 对应本地 06:24，即 UTC-7，折合 08:15 EST）；CF:299 设计里假定 stage 2 "by ≈ 08:45" 开始。
- 读数之后的改动（都写明在 CF:355-382）：**A2**（T1 之后）加了 +60/+90 s 线程转储，并把 G2 改为"+30 s 看不到就看之后第一份"；**A3**（整个系列跑完之后）在 L1 上重跑 T1，称 T1r。仓库里的 `harness/replay.sh` 只有 A2 之后的版本。

## 3. 读数

| condition | 预测 | 实测（案例文件） | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| T1（L1，卡顿） | 堆 OOM | OOM，T_r 后约 85 s；+30 s 只有 5 个 applier、0 个阻塞 → 按 G2 记为 invalid | 1/1（不计入） | RA:29-39 | 已核对 |
| T2 / T3 / T1r | 堆 OOM 3/3；约 1,000–1,030 条排队 | 全部 OOM（约 59 / 79 / 66 s）；+45 s 排队 741（T3）、773（T1r），T2 直方图失败；Full GC 后存活 1,009–1,012 MiB | 3/3 | RA:98-108、169-179、324-335 | 已核对（OOM 行 RA:99、170、326；`oom_kill 0`）。OOM 时刻是"结果时间减转储耗时"推出的，日志没有 OOM 的直接时间戳 |
| T3 账本 | U ≈ 0.85–0.95 GiB，K ≈ 62–64 MiB | 741 条，K = 46.1 MiB，U ≈ 666 MiB，存活 1,010/1,024 MiB | — | `logs/T3-histogram-plus45s.txt:6,19,20` | 已核对：`ArrayCell` 4,364,197 个 / 174,567,880 B（166.5 MiB），`Mutation` 741，Total 1,058,668,368 B。U 中 `byte[]` 约 233 MiB 是估算（CF:527-528） |
| C1 / C2 / C3（K，卡顿） | 启动 3/3；尾部 ≤ 450；存活 ≤ 75 % | 启动 145–146 s；尾部 513 / 568 / 564（G3 未达）；排队 31 / 1 / 31；存活 ≤ 343 MiB | 0/3 | RA:52-65、123-136、194-207 | 已核对。+30 s 时 0 个 applier 阻塞（RA:59、130、201），+60/+90 s 才 31/31 |
| I1 / I2 / I3（count 64） | 启动 3/3；排队 ≤ 65；≈ 3–5 min | 启动 161–163 s；排队 66 / 97 / 97；存活 ≤ 375 MiB；重放 2,351 / 2,350 / 2,350 | 0/3 | RA:74-87、145-158、216-229 | 已核对 |
| N1 / N2 / N3（无卡顿） | 启动 ≤ 90 s；0–1 次 Full GC | 启动 70 / 64 / 64 s；重放 2,351 / 2,350 / 2,350；gc 行各 `full=5` | 0/3 | RA:9-18、287-296、305-314 | 已核对 |
| U1536（L1） | OOM 或 GC 服务丧失 | 启动 162 s；排队 1,026；存活 1,408 MiB（92 %）；STW 16 % | 0/1 | RA:238-242；`logs/histograms-plus45s.txt:12-13` | 已核对 |
| U1280（L2） | （分支） | OOM，约 76 s；排队 943；存活 1,263 MiB | 1/1 | RA:260-269 | 已核对 |
| 写入镜像 | L 尾部 ≈ 2 GiB 充量；K ≤ 约 300 条 | L：kill 时 643 / 643 / 635 MiB，重放充量 2,077 MiB；K：2 / 46 / 56 MiB，重放充量 284 MiB | — | WI:7、52、97、29、73、119；`logs/series.txt:45-54` | 已核对 |
| T1 OOM 转储 | — | 770 条 `Mutation`，4.36 M `ArrayCell` | — | `logs/T1-oom-dump-histogram.txt:4,42` | 已核对 |

未找到（仓库日志摘录里没有，原始数据在 `ms0611:/mydata/s4/b15-w3/runs/`，够不到）：dm-delay 自检的 154.9 s / 0.068 s（CF:348）、`commitlog_total_space` 2,997 MiB（CF:340）、flush 行 "85.4 MiB (33 %)"（CF:344、434）、jar 的 sha256（CF:337）、完整的 `system.log` / GC 日志 / `stdout.txt`。`logs/` 下的文件是 stage 2 自己整理的摘录，不是原始文件。

## 4. 记录的判定

- 结论（CF:492-512）：true positive，`verified-OOM · deployment`。推理：T 3/3 有效运行 OOM；对照 3/3 启动；干预 3/3 启动且全部重放；T3 在 +45 s 时 K = 46 MiB ≤ C = 64 MiB 而 U ≈ 666 MiB。最大失败堆 1,280 MiB（1/1），1,536 MiB 启动。
- V1–V7（CF:514-522，全部记为 yes）：V1 重复 3/3；V2 对照（带 G3 说明）；V3 U 由类直方图独立于 K 测得；V4 干预；V5 有 OOM 行和转储，但**没有抛出线程名**（CF:520）；V6 默认约束；V7 1 GiB ≥ 512 MiB。
- deployment 与 diagnostic：stage 2 只"提议" deployment；owner 当天接受 (a)(b)（CF:488-490，提交 `a55707490`，11:17 EST）。若不接受则为 `verified-OOM · diagnostic`，verdict 仍是 true positive（CF:494-495）。
- 严格与宽松不同之处：按冻结的 G2 原文（只看 +30 s），有效的 T 只有 T2、T3（T1 无效，T1r 是事后补的）；C1–C3 在 +30 s 都没有 applier 阻塞，按原文也不满足 G2，是靠 A2 才算有效；G3 按条数未达，案例文件改用充量（284 MiB ≈ 1.1 个池）解释（CF:401-403）。
- 排除 / 重跑：T1 排除（它也 OOM 了）；T1r 重跑；U 2,048 没跑（按 §2.7 分支）。

## 5. 复核时值得看的点

1. **冻结先后只有文件自述**。设计和结果在同一个提交里（`a2fd635b1`），git 无法证明 §2 写于读数之前；CF:9 的 stage 1 结束时间（≈ 08:40）晚于第一次运行开始（08:15 EST，`logs/series.txt:1`）。
2. **堆不是出厂默认解析值**。重放方 1 GiB、写入方 8 GiB 都是手工设的（CF:170）；这台节点实际内存 62 GiB。1,536 MiB 就能启动（RA:240），失败边界只有 1/1 的 1,280 MiB。场景需要"崩溃 + 换到 ≤ 1,280 MiB 的堆 + 重放时盘卡 120 s"三件事同时发生；是否算 deployment 是 owner 的判断（CF:488-490），3-b 标为 rare。
3. **T 组的机制预测没中**。预测上限在 ≈ 1,024 条时生效、U ≈ 0.85–0.95 GiB；实测 1 GiB 堆在 741–773 条时就耗尽，"the heap ran out **before the bound ever blocked the reader**"（CF:463）。上限真正生效的 U1536（1,026 条，U ≈ 912 MiB）是存活的那一组。OOM 这个结果本身中了。
4. **其他没中、且案例文件没有逐条点出的预测**：I 组排队 "≤ 65"，实测 66 / 97 / 97（RA:74、145、216）；N 组 "0–1 Full GC"，实测 `full=5`（RA:11，其中含直方图强制的 Full GC）；U1536 预测 OOM 或服务丧失，实测启动；I 组 "≈ 3–5 min"，实测 161–163 s。
5. **G2 的事后放宽和 T1r 与 T1 的差别**。A2、A3 都在读数之后。T1r 在 +30 s 时两个 flush 线程才存在 1.51 s / 0.89 s，停在 `open0` / `File.exists` 而不是 `force`（`logs/thread-dumps-excerpt.txt:202-221`，RA:335 `flushwriter_in_force=0`），和被判无效的 T1（1.55 s / 0.89 s，同文件 :152-171）一样；区别只在 applier 是 32/32 还是 0/5 阻塞。
6. **对照组与测试组的差别不止重放量**。K1、K3 写入方在 1 GiB 下负载期间 Full GC 128 / 134 次、暂停占 37 % / 36 %（WI:33、123；K2 的 gc 行 WI:77 只覆盖 4 s，看不出），尾部条数超出 G3；另外 L 镜像 kill 时采样只有 635–643 MiB（最后一次采样在 kill 前约 45 s），而重放充量是 2,077 MiB，设计里的 kill 阈值（≥ 1,536 MiB）从未触发（CF:371-376）。案例文件各处状态也不一致：CF:11、CF:492-493 和索引行仍写 "proposed / pending"，CF:99 的 JIRA 结论是 `new` 而索引 3-a 是 `known-fixed (incomplete)`。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
