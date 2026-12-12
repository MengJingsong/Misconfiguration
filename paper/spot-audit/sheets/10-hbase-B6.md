# O7 抽查 10/10 — HBase B6：连接头不带 VersionInfo 时 multi 响应的 100 MiB 上限被跳过，一个 multi 即可撑爆 RegionServer 堆

路径均相对 `experiments/OOM-exp/hbase/`；`CASE` = `cases/hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap/`，案例文件 = `CASE/<同名>.md`（536 行）。

- 案例文件：`CASE/hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap.md`
- 索引行：`cases/_INDEX.md:17`
- 机制类别：`bypass · exempt mode`（上限存在且开启，但客户端自己选的一种模式绕过了它）；Regime `default`
- 证据状态：`verified-OOM · deployment`（OOM；deployment = 约束为出厂默认且内存预算可接受，V6、V7 都满足）；Verdict **true positive**
- 3-a JIRA 标签：`known-fixed (incomplete)`（exact: HBASE-14946，2.6.7 里的修复只限制自报版本 ≥ 1.2 的客户端，豁免是有意设计；partial: HBASE-17408；只在 release notes 里有记载）
- 3-b 客户端触发级别：`alone · unauthenticated network client [table reader]`（单独一个未认证网络客户端即可；RegionServer 被杀，可对每台 RS 重复）

## 1. 声明

`hbase.server.scanner.max.result.size`（默认 104,857,600 B = 100 MiB）在 `RSRpcServices.java:823-827` 限制一次 multi 调用返回的 cell 字节数，超过后其余 action 以 `MultiActionResultTooLarge` 拒绝。该检查的第一个条件是 `context.isRetryImmediatelySupported()`，而这个标志只在连接头带有 VersionInfo 且版本 ≥ 1.2 时才为 true（`ServerRpcConnection.java:135`, `:475-478`）。案例声称：客户端只要在连接头里不写 VersionInfo（默认 `simple` 认证，任意用户名，需手工构造 raw socket 连接头），上限对它的每个 action 都被跳过；一个 multi 里 N 个对同一 1 MiB 行的 Get 全部执行，handler 线程在发送任何字节之前把全部结果编码成一个 cell block（前 ≈ 118 MiB 来自共享 direct 池，其余 `ByteBuffer.allocate` 在堆上，`ByteBuffAllocator.java:284-297`），大小只受堆限制。后果：RegionServer 堆 OOM，被 `-XX:OnOutOfMemoryError="kill -9 %p"` 杀掉，其他用户的 Get 全部失败。客户端类型记为 malicious（恶意，手工构造）；"careless"（粗心）形式（1.2 之前或第三方客户端发大批量 Get）只记录，没有跑（案例文件 :12）。

## 2. 冻结的设计和预测

- **预算与配置**：RS 堆三档：S = `HBASE_HEAPSIZE=2g`（2,048 MiB，**小于出厂默认**）；B = 4/8/16 GiB（向上搜索）；D = 不设 `HBASE_HEAPSIZE`（出厂默认；本节点 125 GiB 内存下 JDK 8 自动取 32,210,157,568 B = 30.0 GiB）（:223-227）。`hbase-site.xml` 只改 `hbase.cluster.distributed=true` 和 `hbase.tmp.dir`，其余全是出厂默认（:199-202）。数据：一行一个 1,048,576 B 的 cell，留在 memstore。
- **各组（arm）与预测**，逐字引自 :279-287：
  - CAL（校准，2g，无 VersionInfo，N = 1,000/1,500/2,000）："1,000 survives (response ≈ 1,000 MiB delivered); 1,500 survives or fails (near N\*); 2,000 fails or survives near the boundary; measure B₀"
  - T-S（测试，2g，无 VersionInfo，N = 2,400，3 次）："heap OOM 3/3 (O1), N\* 1,510–1,960 encoded, exit within 30 s of the request"
  - C-S（配对对照，同样字节但带 VersionInfo 2.6.7，3 次）："survives 3/3; response: 100 results (cap trips after 100 Gets: 100 × 1,048,603 B > 104,857,600), 2,300 `MultiActionResultTooLarge` pairs; cell block ≈ 100 MiB"
  - I-S（干预：补丁构建，删掉 `RSRpcServices.java:824` 的 `isRetryImmediatelySupported() &&`，3 次）："survives 3/3, same response shape as C-S"
  - DIAG（2g，加 `HeapDumpOnOutOfMemoryError`，1 次）："dump at the OOM: ≥ 1.3 GiB in 66,560-byte `byte[]` of `HeapByteBuffer`s reachable from `ByteBufferListOutputStream.allBufs`"
  - B（4g/8g/16g，N = 1,900，k = 4/7/13 个并发连接，各 1 次）："heap OOM each"
  - T-D（默认堆 30 GiB，N = 1,900 × k = 30，3 次）："heap OOM 3/3 (O1) within 5 min, at ≈ 14–16 held responses"
  - C-D / I-D（默认堆的对照 / 干预，各 3 次）："survives 3/3; 30 × ≈ 100 MiB" / "survives 3/3"
- **判定规则**：O1 = handler 线程里 VM 抛出的 `Java heap space`，栈经过 `ByteBuffAllocator.allocateOnHeap ← … ← ServerCall.setResponse`，随后 `kill -9` 和/或 `halt(1)`（:321）；O3（Netty `OutOfDirectMemoryError`，RS 仍在）"does not count as the endpoint alone"（:323）。停止预算：S 最多 4 次测试取 3 次失败，D 最多 5 次，不得超过所列负载（:336-340）。
- **时间顺序（git + 日志）**：
  - 冻结提交 `97e7ef09d`，2026-12-09 00:06:19 -0500（= 22:06:19 MST）。结果提交 `f09ddfc17`，2026-12-09 01:56:54 -0500。此文件只有这两个提交。
  - 今天文件的 §2 与冻结提交逐字相同（`diff` 无差异）；§1–§2 的 sha256 我重算为 `4bb72d6f…5b49`，两个版本都等于文件 :350 写的值。冻结后的改动只在表头、Summary、§3、§4。
  - **需要注意**：第一次读数（`cal-1000`，校准组）在 pc99 上是 22:02:13–22:05:53 MST（`CASE/logs/batch.log:1-14`），即比冻结**提交**时间早约 3 分钟。阶段 2 笔记记有 "23:58:22 EST … freeze check OK"（`CASE/logs/stage2-notes.md:3`），说明设计文件当时已在工作区，但 git 不能证明它早于 `cal-1000`。T/C/I/B/D 各组都在提交之后（`ts-1` 22:23 MST 起，`batch.log:51`）。
- **修订（`CASE/amendments.md`，共 1 条）**：**A1**，自标 "2026-12-08 22:12 MST"（:5）：新增 1 次诊断运行 `d3-hold`（2g，N = 1,000，读端读 1 MiB 后停 40 s），用来观察 Netty 写出时的 direct 拷贝（D3）；声明 "No arm, load, budget, constraint or prediction of §2.6 changes"（:25），"does not count toward V1–V7"（:23）。原因是 `cal-1000` 显示 `/jmx` 指标约 10 s 才刷新一次。
  - 相对读数的先后：它在 `cal-1000` 读数**之后**（由其引发）；文件自称在 `d3-hold` 读数**之前**（:3）。**时间戳不一致**：`batch.log:16-26` 显示 `d3-hold` 于 22:06:25–22:10:44 MST 运行（攻击 22:07:22–22:08:05），早于自标的 22:12。仓库里 `amendments.md` 的 mtime 是 00:04:43 EST（= 22:04:43 MST），`B6Client.java`（加了 `--hold-s`）是 22:04:29 MST，都早于 `d3-hold` 开始，支持"之前写的"。但该文件首次进 git 是结果提交 `f09ddfc17`，git 上**未能确认**。

## 3. 读数

秒数从攻击者第一个请求字节算起。"实测"取自案例文件 §3.1（:405-424）；核对用 `CASE/logs/`。

| condition | 预测 | 实测 | 运行（端点/总数） | 日志位置 | 核对 |
|---|---|---|---|---|---|
| T-S 2 GiB, N=2,400 | heap OOM 3/3，≤ 30 s | RS 进程被 SIGKILL，+5.0/+5.0/+6.0 s；Full GC 后 live 1,979.6–1,979.7 / 1,979.8 MiB | 3/3 | `ts-2/endpoint.txt:1,3`；`ts-2/gc-summary.txt:1`；`batch.log:58` | 已核对（退出 5,035/5,039/6,039 ms，`summary-all.jsonl:5,8,11`）。日志里**没有** `OutOfMemoryError` 行（`endpoint.txt:4-5` 为空），只有 `Killed` |
| DIAG 2 GiB + heap dump | dump ≥ 1.3 GiB 的 66,560 B 数组 | +7.6 s 退出；30,557 个 `byte[66560]` = 2,033,873,920 B；`allBufs` 32,417；OOM 栈在 `allocateOnHeap(:297) ← … ← ServerCall.setResponse(:308)` | 1/1 | `diag/dump-analysis.txt:158-170`；`diag/oom-thread-stack.txt:1-17` | 已核对。hprof 本身已删除（`deleted-dumps.txt`），只能看这份分析输出 |
| C-S 2 GiB, 带 VersionInfo | 存活，100 results + 2,300 拒绝 | 100 results + 2,300 `MultiActionResultTooLarge`，cell block 104,860,300 B，RS 存活 | 0/3 | `summary-all.jsonl:6,9,12` | 已核对 |
| I-S 2 GiB, 补丁构建 | 存活，同 C-S | 同 C-S；连接仍是 `version=UNKNOWN` | 0/3 | `is-1/endpoint.txt:1,12,17`；`summary-all.jsonl:7,10,13` | 已核对；补丁 = `CASE/harness/intervention.diff`（只删一个条件） |
| B 4/8/16 GiB | heap OOM each | +9.6 / +17.6 / +37.7 s 退出，live = 容量 | 各 1/1 | `summary-all.jsonl:15-17`；各 `gc-summary.txt` | 已核对 |
| T-D 默认 30 GiB, 30×1,900 | heap OOM 3/3，≤ 5 min | +70.9/+71.4/+74.4 s 退出；live 29,408.6 MiB = 容量；最差 60 s 内停顿 59.1–59.7 s | 3/3 | `td-1/endpoint.txt:1,3,58`；`td-*/gc-summary.txt`；`td-*/rs-vmflags.txt`（`MaxHeapSize=32210157568`） | 已核对。同样无 `OutOfMemoryError` 日志行，且此档没有 heap dump |
| C-D / I-D 默认堆 | 存活 3/3 | 30 × (100 results + 1,800 拒绝)，共 3,145,809,000 B，RS 存活 | 0/3，0/3 | `summary-all.jsonl:19,20,22,23,25,26`；`cd-1/attacker.log` 末行 | 已核对。完成时间案例文件写 2.85–2.99 s，日志里每次运行最后一个响应的 `done_s` 为 2.61–2.75 s；"+" 列（攻击进程启动起算）我只看了 cd-1（2.854 s）和 id-1（2.915 s），与案例文件的数字属同一量级，计时起点不同 |
| CAL 1,000 / 1,500 | 存活 / 存活或失败 | 都存活，响应完整送达 | 0/2 | `summary-all.jsonl:1,3` | 已核对 |
| CAL 2,000 | "fails or survives" | 堆上构建成功，写出时 Netty `OutOfDirectMemoryError`（O3），RS 存活，攻击者无响应 | 不计为端点 | `cal-2000/rs-log-lines.txt:3`；`cal-2000/endpoint.txt:1,18` | 已核对；**不一致**：案例文件 :410 写 probe 1,764/1,764，日志是 2,103/2,103（都是 100 %） |
| d3-hold（A1） | `nettyDirectMemoryUsage` 升 ≈ 1,000 MiB | 24.0 → 1,028.0 MiB，JDK direct 持平 121.2 MiB | 无端点 | `d3-hold/jmx-summary.txt:32-37` | 已核对 |

节点上的原始运行目录（`pc99:/mydata/jingsong-oom-hbase/B6/runs/`，完整 GC 日志、`jmx.jsonl`、RS 日志）不可达，以上只核对了仓库里的摘录。

## 4. 记录的判定

- 结论（:481-484）：**true positive**，`verified-OOM · deployment`，"RS heap OOM ended by `kill -9` at 2 GiB (3/3) and at the shipped default heap 30.0 GiB (3/3); no heap boundary up to the default"。从冻结规则推出：T-S 3/3 和 T-D 3/3 达到 O1，C 和 I 共 0/12。
- V1–V7（:486-494，全部记为 **yes**）：V1 重复（≥ 3 次干净启动达到端点）：T-S 3/3 + DIAG，T-D 3/3；V2 配对对照：C-S、C-D 各 3/3 存活；V3 持有量 U 与计数器 K 分开测：U 来自 dump 和 GC 日志，K 来自 `responseTooLarge` 的 `responsesize`（2,516,673,478 / 1,992,366,478）；V4 干预：I-S、I-D 各 3/3 存活；V5 首个错误的线程/栈 + dump：**只来自 DIAG 这一次的 dump**，其余靠 SIGKILL + GC 日志满堆（`ts-1` 只有 `/jmx`）；V6 默认约束：`conf-diff.txt` 只有两项启动配置；V7 预算：2 GiB 到出厂默认 30 GiB 都失败。
- 严格/宽松：案例文件没有两种判定；没有 "strict/lenient" 或 "frozen vs corrected" 的区分。
- Owner 裁定（`wave1-plan.md:80`，2026-12-09，"yes to all" 见 :62-63）：第 14 条 "B6 | cal-2000 not counted; malicious client; meta-read route optional"。即 `cal-2000` 的 O3 不算端点、客户端类型定为 malicious；"meta-read route" 在 `wave1-plan.md` 里没有进一步解释。
- 排除/重跑：没有重跑。`cal-2000` 不计数（裁定 14 + 冻结规则 O3）；`d3-hold` 不计入 V1–V7。偏差记录在 §3.2（:443-477）：`ts-1` 的 GC 日志被覆盖丢失（note 3）；`cs-1` 的 120 s 尾段因脚本被原地替换跑了两次（note 4）；运行期间有 harness 修改（GC 日志文件名、端点 grep）。

## 5. 复核时值得看的点

1. **T 组日志里没有任何 `OutOfMemoryError` 行**（:449-454；每个 `endpoint.txt:4-5` 为空，`summary-all.jsonl` 的 `oom_out` 全为 0）。"堆 OOM" 的直接证据是 DIAG 一次的 dump 栈；其余运行是 "`Killed` + Full GC 后满堆 + 攻击者 EOF + 无内核 OOM 记录" 的推断。30 GiB 档没有 dump，持有者归因靠 2 GiB 的 DIAG 类推。
2. **预测区间没中**：N\* 预测 1,510–1,960，实测 ≈ 2,057（:445-448）；B₀ 预测 150–350 MiB，实测 37 MB；请求大小预测 30–40 KB，实测 ≈ 24 KB（:472）。端点类型和 3/3 的预测都中了。
3. **时间顺序**：冻结提交比第一次校准读数晚约 3 分钟（§2）；A1 自标时间 22:12 晚于 `batch.log` 里 `d3-hold` 的运行时间，阶段 2 笔记的几个时间（`stage2-notes.md:14-18`）也与 `batch.log` 对不上。都只涉及校准/诊断运行，不涉及 T/C/I 组。
4. **预算**：2 GiB 小于出厂默认；默认档的 "30 GiB" 是 JDK 按本节点 125 GiB 内存自动算出的 1/4，不是 HBase 写死的值（:227）。默认档需要 30 个并发连接 × 1,900 个 Get（需求 55.7 GiB），不是一个请求。
5. **触发是否现实**：需要手工构造不带 VersionInfo 的连接头（stock 2.6.7 客户端总会带，:147），并对同一 1 MiB 行发 1,900–2,400 个 Get。HBASE-14946 中该豁免是为旧客户端有意保留的（:128）；案例文件 §1.4 的先例结论写 `new`（:133），而索引行 3-a 标签是 `known-fixed (incomplete)`，两处说法不同（3-a 是之后单独做的阶段）。
6. **干预是否隔离了机制**：补丁只删一个条件，I 组连接仍为 `version=UNKNOWN`，响应与对照组逐字节同形（104,860,300 B）。补丁 jar 的 sha256 记在 `logs/intervention-jar-sha256.txt`，但 `dist-patched` 已删除，无法复验 jar 本身。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
