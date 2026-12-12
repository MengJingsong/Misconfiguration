# O7 抽查 5/10 — Cassandra R20：词法错误消息占满堆后，一个普通的 16 MiB 请求把 GC 抖动变成堆 OOM（4 GiB 配套三组）

路径约定：`CF` = `experiments/OOM-exp/cassandra/cases/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB.md`；`logs/…`、`harness/…` 在同一目录下；`DH` = `experiments/OOM-exp/cassandra/default-heap/R20/`。

- 案例文件：`CF`（676 行）
- 索引行：`experiments/OOM-exp/cassandra/cases/_INDEX.md:140`
- 机制类别：`unprotected accumulation`（没有任何上限覆盖该结构）；Regime 列 `default`（_INDEX.md:140）
- 证据状态：`verified-OOM · deployment`，判定 **true positive**（_INDEX.md:140；`deployment` = 所有容量配置为出厂默认且堆 ≥ 512 MiB，`diagnostic` = 依赖某项偏离）
- 3-a JIRA 标签：`new`（未查到已有报告；_INDEX.md:140 → `stage3-jira-check/R20.md`）
- 3-b 客户端触发级别：`alone · login role, no grants; coordinator (confirmed 1/1)`（单个客户端、只需能登录；_INDEX.md:140 → `stage3b-client-trigger/R20.md`）

## 1. 声明

持有内存的结构是 `ErrorCollector.errorMsgs`（`ErrorCollector.java:52`，无界 `LinkedList<String>`，在 `:81` 追加）。CQL 词法分析器对每个无法匹配的字符报一条错误，每条约 138 B 都留在链表里，直到解析结束才抛出，而实际只用第一条（`:98-102`）（CF:147-150）。唯一相关的上限是 native 传输的 in-flight 预留（按 IP 为 heap/40），它只计线上字节：一个 16 MiB 的全 `#` QUERY 计 16.8 MB，却持有约 2.2 GB 消息（CF:33-37, 181, 185）。案例声称：同一客户端发 3 个这样的 QUERY 把 4 GiB 堆占到只剩 1–6 个空闲 region（G1，16 MiB/region），随后再发 3 个内容无害（纯注释）的 16 MiB QUERY，它们的 32 MiB 解码缓冲区（`CBUtil.decodeString:107` → `CharBuffer.allocate`）需要 2 个连续空闲 region 而拿不到，JVM 抛 `OutOfMemoryError: Java heap space`，出厂的 `kill -9` 杀掉节点（CF:152-160）。案例自己写明：没有第二批大请求时结果只是 GC 服务中断，不是 OOM（CF:667-668）。客户端类型标为 malicious（CF:12，2026-12-08 补加的一行）。

**尝试历史（R = 重试）。** U6（2026-11-18，aarch64，2 GiB）：只有 GC 抖动，OOM 0/3，判 retry（CF:52-57）。R15 条件 A（2026-11-20，pc82）：2 GiB 下触发请求在 180 s 内收不完，OOM 0/3；4 GiB 下 OOM 3/3 但**没有跑对照和干预**，判 retry（CF:65-79）。R20（2026-11-21）：把 R15 的 4 GiB 负载原样重跑，并补上对照 C4 ×3 和干预 I4 ×3；R15 的 T4 读数不计入，只作先验（CF:112-122）。**true positive 判定只依据 R20 自己的 9 次 4 GiB 运行。**

## 2. 冻结的设计和预测

- 堆与配置：V-set（判定用的配套三组）堆 **4 GiB**，手工设 `MAX_HEAP_SIZE`；该节点出厂默认会解析为 **31,744 MiB**，所以 4 GiB **小于出厂默认堆**（CF:220-223）。按项目常设规则 ≥ 512 MiB 即满足 V7（可接受预算），不逐案审查。其余配置为出厂文件（md5 逐次记录），单节点，`AllowAllAuthenticator`，客户端与服务端同机（CF:198-205, 219）。
- 三个 arm（CF:299-301）：`T4`（测试：3 个全 `#` 16 MiB QUERY 循环发送 + 检测到堆饱和 30 s 后发 3 个注释 QUERY）；`C4`（对照：负载换成等长注释，触发请求和时刻取自同序号的 T4）；`I4`（干预：打两行补丁只保留第一条消息的构建，负载同 T4）。另有预算搜索 `T8`/`T6`/`T16` 和 2 GiB 诊断 `P2-1`，不属于 V-set（CF:302-307）。
- 预测原文（CF:344-345）："**`T4-1..3`: heap OOM 3/3**, `java.lang.OutOfMemoryError: Java heap space`; t_det +95–120 s, t_trig +125–150 s; after-GC before the trigger 3,940–3,990 MiB, free regions ≤ 8; **t_OOM − t_trig 3–30 s** (bound ≤ 60 s; R15: 5.4–12.9 s)"；（CF:350）"**`C4-1..3`: survive 3/3**; the three triggers answered `0x2000` EOF within 1 s"；（CF:352）"**`I4-1..3`: survive 3/3**; the three triggers answered within 1 s"；T4-1 堆转储中消息类 "**≥ 60 %** of shallow bytes"（CF:348）。
- 判定规则（CF:368）：行 A1 "`T4` OOM 3/3; `C4` 0/3 with triggers answered; `I4` 0/3 with ≥ 1 response per connection; `T4-1` dump message classes ≥ 60 %; defaults; 4 GiB" ⇒ true positive；A2（对照或干预也 OOM）、A4（消息类 < 60 %）⇒ retry（CF:369-371）。
- 冻结与读数的先后：**git 无法确认**。案例文件只有两次提交：`08f0194a3`（2026-11-21 05:51 −0500）一次性提交了 §1–§4 全文、harness 和 logs；`843bfb09b`（2026-12-08）只加了 Client type 一行。冻结只靠文件内的哈希（CF:462）：我对今天的文件和 `08f0194a3` 版本按该行命令各算一次，均为 `01ab8ba1…1472`，与记录值相同，即 §1–§2 自首次提交起未改。§3.0 称 "No amendment to the design"（CF:471），无 `amendments.md`。
- 时间记录不自洽（未能确认）：表头写 stage 1 为 01:50–02:50 ET、stage 2 为 01:59 起（CF:9-10），§3 写 01:59 复算哈希、02:02 开始运行（CF:466, 482），而 §2.9 计划 stage 2 约 03:00 开始（CF:430）。即表头记录的设计时段与运行时段重叠约 50 分钟；日志里 T4-1 的 JVM 启动时间是 07:08 UTC = 02:08 ET（`logs/T4-1/stdout-oom.txt:2`）。

## 3. 读数

| condition | 预测 | 实测（案例文件） | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| `T4-1..3`，4 GiB，原版 | 堆 OOM 3/3，触发后 3–30 s | `Java heap space`，触发后 4.3 / 17.9 / 4.9 s；触发前空闲 region 2,2,6 / 3,1,2 / 6,1,3（CF:522-528） | 3/3 | `logs/T4-{1,2,3}/stdout-oom.txt:3-8`；`summary.txt:46`；`summary.txt:48-50` | 已核对 |
| OOM 线程（T4） | 触发请求的 event loop，`CBUtil.decodeString` | 三次相同（CF:522-528） | — | `logs/T4-1/oome-thread.txt:4-5`（T4-2、T4-3 同栈） | 已核对 |
| T4-1 堆转储占比 | 消息类 ≥ 60 % | 4,444,474,821 / 4,802,471,197 B = 92.5 %；`ErrorCollector` 3 个（CF:537-542） | — | `logs/T4-1/histo.txt:1,2,6,7,9`（我重算 = 92.5 %） | 已核对 |
| K（被计数的量） | ≤ 100,663,242 B，无暂停 | `RequestsSize` 最大 50,331,621 B，`PausedConnections` 0；U/K = 88.3 | — | `logs/T4-1/summary.txt:19-20` | 已核对 |
| `C4-1..3`，对照 | 存活 3/3，触发 1 s 内应答 | 300 s hold 后存活；触发 160–220 ms 应答；after-GC ≤ 611 MiB；STW 1 %（CF:523, 526, 529） | 0/3 | `logs/C4-*/summary.txt:1,3,40,68`；`trigger.txt:7-9`；`stdout-oom.txt`（无 OOM 行） | 已核对 |
| `I4-1..3`，干预构建 | 存活 3/3，触发 1 s 内应答 | 存活；触发 160–204 ms；after-GC ≤ 1,419 MiB；每连接 9 个应答（CF:524, 527, 530） | 0/3 | `logs/I4-*/summary.txt:1,3,40`；`trigger.txt:7-9` | 已核对（每连接 9 个应答未逐条数） |
| `T8-1..3`，8 GiB（预算搜索） | 第二波后 OOM（中等把握） | 第一波后 39.1 / 7.6 / 10.9 s 堆 OOM；线程在 `ANTLRStringStream.<init>`（CF:553-555） | 3/3 | `logs/T8-*/summary.txt:54`；`oome-thread.txt` | 已核对 |
| `T16-1`，16 GiB | 第二波后 OOM | 第一波 3 个请求**被应答**（131–278 s）；第二波（预发帧，到上限才发）后 7.6 s OOM（CF:558） | 1/1 | `logs/T16-1/trigger.txt:15-25`；`summary.txt:70-71` | 已核对 |
| `P2-1`，2 GiB（诊断，预发帧） | 触发后 ≤ 60 s OOM | 最后一个字节后 4.8 s OOM；消息类 89.8 % | 1/1 | `logs/P2-1/summary.txt:42`；`histo.txt:1-7` | 已核对 |
| 出厂堆 31,744 MiB（后补，2026-12-10，pc34，不在案例文件内） | 预测 "yes"（DH `RESULTS.md:100`） | D-T 0/3 OOM，3/3 GC 服务中断；D-C 0/1 | 0/3 | DH `RESULTS.md:9-11,42`；`run/category.json`；`run/D-T-1/verdict.json:9,20` | 已核对 |

完整 `gc.log`、`threads-full.txt`、堆转储只在节点 `pc82:/mydata/s4/r20/runs/` 上（转储已删，CF:604），不可达；上表只核对了仓库里的摘录。`holdfrom:` 规则把 C4/I4 的 hold 定为 300 s（T4 的 hold 是 600 s，但都在 18 s 内结束）（CF:517-518）。

**OOM 与"仅服务中断"的确切边界（本案专项）：**

| 堆 | 负载与触发 | 结果 | 出处 |
|---|---|---|---|
| 2 GiB | 2 个 `#` 请求，无触发（R15 `S1`）；或整帧触发、180 s hold（R15 `T2` ×3）；U6 ×3 | 无 OOM，仅 GC 服务中断 | CF:54-57, 63-67 |
| 2 GiB | 整帧触发、1,800 s hold（R15 `D1`）；或预发帧触发（R20 `P2-1`） | 堆 OOM（219.7 s / 4.8 s），各 1/1，诊断 | CF:69-73, 557 |
| 4 GiB | 3 个 `#` + 3 个整帧触发 | 堆 OOM 3/3（R20）；R15 也 3/3 | CF:522-528, 74-79 |
| 8 GiB | 6 个 `#` + 3 个整帧触发 | R20：堆 OOM 3/3；R15 `T8-1`（同一设置，300 s hold）：**无 OOM**，触发被应答 | CF:553-555, 80-82 |
| 16 GiB | 12 个 `#`；整帧触发 | 无 OOM，触发被应答 | CF:558, 583-585 |
| 16 GiB | 同上，再加预发帧第二波 | 堆 OOM 1/1 | CF:558 |
| 31,744 MiB（出厂默认） | 23 个 `#` + 整帧波 + 预发帧波，hold 到第一波 + 600 s | **无 OOM 0/3**；≥ 90 % 时间停在 GC 702–708 s、0 个负载应答 | DH `RESULTS.md:9, 37, 42` |

所以索引的 "verified OOM" 指 4 GiB（及 8、16、2 GiB 的补充运行）；项目记录里的 "service loss only" 指 2026-12-10 在出厂默认堆 31,744 MiB 下的补跑（`paper/TODO-ATC27-log.md:346`；`default-heap/README.md:54`）。两者是不同堆下的不同读数，互不矛盾，但索引行和案例文件都没有提到后者。

## 4. 记录的判定

- 结论（CF:619-624）：true positive，outcome 行 A1；`verified-OOM · deployment`；"V1–V7 met at 4 GiB with every capacity at its shipped default"；最大失败预算 16 GiB（1/1，预发帧第二波）和 8 GiB 3/3。
- 由冻结规则推出：T4 3/3、C4 0/3 且触发被应答、I4 0/3 且每连接 ≥ 1 应答、转储 92.5 % ≥ 60 %，四项逐条对应 A1（CF:368）。
- V1–V7（CF:645-651；V = 协议 `verification-protocol.md` 的七项要求）：V1 重复 3/3；V2 配套对照 0/3；V3 U（GC 日志 + 转储）独立于 K 测量，U/K = 88；V4 干预 0/3；V5 首发失败线程 = 触发请求的解码；V6 出厂配置（仅 I4 用诊断构建）；V7 4 GiB ≥ 512 MiB 常设规则，无容器限制。案例文件记为全部满足。
- 严格/宽松判定：没有区分，也没有 owner call。没有被排除或重跑的运行；T6 按冻结的跳过规则未跑（CF:556, 594-597）；T8 的第二波未触发，因为第一波已 OOM（CF:598-601）。
- 预测偏差：T8 预测"第二波后 OOM"，实测第一波即 OOM（冻结的 G1 行写了 "or wave 1"，CF:380）；T8 的 OOM 线程是解析拷贝而非解码缓冲区（冻结时已允许，CF:346-347, 602-603）。

## 5. 复核时值得看的点

1. 堆小于出厂默认：V-set 在 4 GiB，节点默认 31,744 MiB（CF:220-223）；在默认堆下的后补运行是 0/3 OOM、仅服务中断（DH `RESULTS.md:9`），而索引行（_INDEX.md:140）仍只写 OOM 结果。`deployment` 标签依据的是 "≥ 512 MiB" 常设规则。
2. 冻结先于读数无法由 git 证明：设计和结果同一次提交（`08f0194a3`）；表头的 stage 1 时段（01:50–02:50）与运行开始（02:02）重叠（CF:9-10, 466, 482）。哈希只能说明首次提交后未改。
3. OOM 需要第二批大请求在堆饱和的窗口内到达；触发时刻由客户端读服务端 `gc.log` 决定（`gc:` 规则，`logs/T4-1/trigger.txt:3-7`），真实客户端看不到该日志。案例把它说成"同一客户端的普通请求"（CF:159-160）。没有触发时只是服务中断（CF:667-668）。
4. 结果对堆大小和触发形式敏感：8 GiB 同一设置在 R15 无 OOM、在 R20 3/3（CF:80-82, 553-555）；16 GiB 整帧触发被应答，只有"预发帧只差最后一个字节"的形式 OOM，且只跑了 1 次（CF:558, 669-671）。
5. 负载形态：3 个 16 MiB 全 `#` 请求恰好贴着帧上限和按 IP 预留（最多 6 个请求 = 0.94 × 上限，CF:181），客户端类型为 malicious（CF:12）；客户端与服务端同机、单 IP、`AllowAllAuthenticator`（CF:665-667）。
6. 对照和干预是否隔离了机制：C4 与 T4 的帧、K、解码缓冲区和触发时刻相同，只差"每字符一条消息"（CF:391-396）；I4 补丁为 `harness/iv.diff`（两处 `if (errorMsgs.isEmpty())`）。C4/I4 的堆始终远未饱和（空闲 region ≥ 165），所以它们检验的是"没有保留消息就不 OOM"，没有检验"堆被别的东西占满时触发请求是否也 OOM"。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
