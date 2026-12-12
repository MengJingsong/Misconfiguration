# O7 抽查 6/10 — Cassandra U8：SELECT JSON 把一个 vector 单元格拆成每元素一个 ByteBuffer，2 个并发读即堆 OOM

路径均相对于 `experiments/OOM-exp/`；"案例文件" = `cassandra/cases/vector_dimensions--select-json-element-slices/vector_dimensions--select-json-element-slices.md`，"logs/" = 同目录下的 `logs/`。

- 案例文件：见上（47 KB；Cassandra 5.0.9，节点 `ms0640`，aarch64，8 核，62 GiB）
- 索引行：`cassandra/cases/_INDEX.md:142`
- 机制类别：`unprotected accumulation`（没有任何计数器/上限覆盖该内存结构），Mode = `default`（_INDEX.md:142）
- 证据状态：`verified-OOM · deployment`，判定 **true positive**；结果栏 "Heap OOM at 2 GiB, N = 2 readers, 3/3; vector_dimensions guardrail ships off"（_INDEX.md:142）
- 3-a JIRA 标签：`new (no issue; closest related CASSANDRA-18730)`（_INDEX.md:142；`cassandra/stage3-jira-check/U8.md:12`）
- 3-b 客户端触发级别：`alone · DDL role; coordinator (confirmed 1/1)`（_INDEX.md:142；`cassandra/stage3b-client-trigger/U8.md:213`）

## 1. 声明

- 持有内存的结构：`VectorType.toJSONString`（`VectorType.java:278-291`）在 `:282` 调 `split()`（`FixedLengthSerializer.split`，`:445-460`），为整个 vector 单元格建一个 `ArrayList(dimension)`，每个元素一个 `HeapByteBuffer`（48 B）+ 4 B 引用，并在整个拼 JSON 的循环期间保持存活（案例文件:99-107）。
- 系统承诺/检查了什么：写入侧只检查序列化字节数（`max_mutation_size` 16 MiB、帧 16 MiB）；维度 guardrail `vector_dimensions_warn/fail_threshold` 出厂为 −1（关闭）；读大小阈值关闭；并发只受 `native_transport_max_threads` = 128 约束（案例文件:113-118）。
- 声称的失效：`vector<boolean, 16000000>` 单元格只有 16 MB，但每次 `SELECT JSON` 在堆上展开为约 832 MB 的列表（约 52×），外加 112 MB 的 JSON 字符串；没有任何地方计这些字节。
- 触发者和操作：任何能建表并读的客户端；案例文件的 "Client type" 行写的是 **malicious**，并写明该向量 "far past the documented dimension range"（案例文件:12，该行是 2026-12-08 后加的）。操作：建表、写入一行 16 MB 全 false 向量、对同一行并发 2 个 `SELECT JSON v`。
- 后果：协调节点 `java.lang.OutOfMemoryError: Java heap space`，被 `OnOutOfMemoryError="kill -9 %p"` 杀掉。

## 2. 冻结的设计和预测

- 堆：主条件 **2 GiB**（`MAX_HEAP_SIZE=2G` 手工设置）。**不是该节点的出厂解析值**：案例文件:145-146 写明节点自行解析为 heap 31,744 MiB。direct 为自动解析 15,872 MiB。向上搜索 4/8/16 GiB（案例文件:147-150）。依据是协议的常设规则"heap ≥ 512 MiB 即满足 V7，2 GiB 为理想值"（`verification-protocol.md:199`）。
- 其他配置：所有容量约束为出厂默认（案例文件:134-140）；`cassandra.yaml` 只改 5 个目录；单节点，客户端在同一台机器；`AllowAllAuthenticator`。
- 各 arm（案例文件:190-197）：D1 = 诊断（8 GiB，N=1，用 `jcmd` 直方图量列表大小）；T = 测试（2 GiB，`json`，N=2，3 次）；C1 = 对照（同行同并发，`SELECT v` 不走 JSON）；I = 干预（把 `toJSONString` 改成逐元素遍历、不建列表的补丁类）；C2 = 对照（`json`，N=1）；B = 预算搜索（4/8/16 GiB，N=6/11/21）。N = 并发读数量。
- 预测原文（案例文件:274-282）：
  - T："Java heap OOM … in **3/3**, in round 1, in a Native-Transport-Requests thread inside `toJSONString` … the dump shows ≈ 2·D `HeapByteBuffer`. Live heap after the last full GCs > 1.9 GiB. cgroup `oom_kill` 0."
  - C1："**0/3** OOM; all 10 requests per run return 16,000,000 B; live heap < 0.5 GiB."
  - I："**0/3** OOM; all requests return 112,000,007 B; live heap peaks ≈ 0.9–1.3 GiB."
  - C2："**0/3** OOM (peak 1.1–1.5 GB live; … the margin is the weakest prediction)."
  - B："OOM at 4 GiB (N = 6) and 8 GiB (N = 11); at 16 GiB (N = 21) OOM or GC service loss".
- 判伪条件（案例文件:283-284）："D1 shows ΔHeapByteBuffer < 0.5·D in every in-loop sample …, or T survives at N = 4 with the list measured at the predicted size".
- 冻结时间（git）：**未能确认先后**。案例文件只有两个提交：`a71f10520`（2026-11-18 21:04 EST）一次性提交了 §1–§4 和全部日志；`843bfb09b`（2026-12-08）只加了 "Client type" 一行。没有只含 §2 的更早提交。
- 间接证据：案例文件:323 的冻结哈希 `952aa7d5…ad7e`，我按文件里给的命令重算，今天的文件和 `a71f10520` 版本都得到同一个值，即 §1–§2 自首次提交以来未变；但这个哈希本身是和读数一起提交的，不能独立证明它早于读数。
- 冻结后的改动：5 条 stage-2 amendment（案例文件:328-357），都写在冻结线之后。A1 路径、A2 D1 重跑（直方图解析器 bug）、A3 解析时机，都在 T 读数之前或与判定无关；**A4（14:50 和 15:10 EST）是在 B 组已有读数之后**修改客户端和 harness 的停止规则，并重排了 B 的重跑顺序（先 16 GiB，8 GiB 不再重跑）。A4 不涉及 2 GiB 的 T/C1/I/C2。

## 3. 读数

| condition | 预测 | 实测（案例文件:390-405） | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| D1（8 GiB，N=1） | ΔHeapByteBuffer ≥ 0.9·D；列表 0.79–0.87 GB | 基线 647，循环中 16,000,654（Δ = 16,000,007），768,031,392 B；3/3 请求各 112,000,007 B | 诊断，无 OOM | `logs/D1-8G/histsum.csv:1,4,7`；`logs/batch.outcomes:1` | 已核对 |
| T（2 GiB，json，N=2） | OOM 3/3，dump ≈ 2·D | `OutOfMemoryError: Java heap space` 3/3，约 +10.6–11.8 s；dump 中 `HeapByteBuffer` 32,000,660；出错线程在 `toJSONString:286` | 3/3 | `logs/batch.outcomes:2-4`；`logs/T-2G-N2-1/oom-check.txt:19,23-25`；`logs/T-2G-N2-{1,2,3}/hprofhist.txt:2`；`logs/T-2G-N2-1/hprofstacks.txt:2-9,17` | 已核对（见 §5 第 5 条：时间有两种口径） |
| T 末次 Full GC 后存活 | > 1.9 GiB | 1,894 / 1,862 / 1,862 MB（约 1.82–1.85 GiB） | — | `logs/T-2G-N2-1/gc-pauses-tail.txt:29-30`；`logs/T-2G-N2-3/gc-pauses-tail.txt:23` | 已核对；**预测未达到**（案例文件:413-415 自己写了） |
| C1（2 GiB，plain，N=2） | 0/3；存活 < 0.5 GiB | 10/10 每次，16,000,000 B；0 次 Full GC；任一 GC 后最大 32 MB | 0/3 | `logs/batch.outcomes:5-7`；`logs/C1-2G-N2-*/gc-max-after.txt`、`gcwin.txt` | 已核对 |
| I（2 GiB，json，N=2，补丁类） | 0/3；112,000,007 B；峰值 0.9–1.3 GiB | 10/10 每次，112,000,007 B；Full GC 后 305 / 385 MB，第 3 次无 Full GC；任一 GC 后最大 1,495 / 1,601 / 820 MB；类从该次运行的 `conf/` 加载 | 0/3 | `logs/batch.outcomes:8-10`；`logs/I-2G-N2-{1,2}/gc-pauses-tail.txt:16,17`；`logs/I-2G-N2-*/gc-max-after.txt`、`classload-vectortype.txt:1` | 已核对 |
| C2（2 GiB，json，N=1） | 0/3；峰值 1.1–1.5 GB | 5/5 每次；Full GC 后峰值 969–973 MB；4–6 次 Full GC | 0/3 | `logs/batch.outcomes:11-13`；`logs/C2-2G-N1-*/gc-pauses-tail.txt`（如 `-1:22`，`-3:28`） | 已核对；Full GC 前占用最高到 1,954 MB / 2,048 MB（`logs/C2-2G-N1-3/gc-pauses-tail.txt:18`） |
| B 4 GiB，N=6 | OOM | 堆 OOM，+66 / +79 / +74 s（先 GC 服务丧失） | 3/3 | `logs/batch.outcomes:14,17,18`；`logs/B-4G-N6-*/oom-check.txt:19` | 已核对 |
| B 8 GiB，N=11 | OOM | 两次都被 harness 提前停掉（+126 s、+157 s），节点当时活着，没有 OOM | 未定论 0/2 | `logs/batch.outcomes:15,20` | 已核对；**预测未验证** |
| B 16 GiB，N=21 | OOM 或 GC 服务丧失 | 头两次被提前停（+128 s）；改规则后 w1–w3 堆 OOM +266 / +367 / +332 s | 3/3（另 2 次不计） | `logs/batch.outcomes:16,19,21-23`；`logs/B-16G-N21-w*/oom-check.txt:19` | 已核对；w1、w3 发出了 42 个请求而非 21 个 |
| 隔离 cgroup | `oom_kill` 0 | 全部 23 个运行目录 `oom_kill 0` | — | `logs/*/memory.events` | 已核对 |

完整的 `stdout.log`、`gc.log`、`classload.log` 和 heap dump 只在 `ms0640:/mydata/s4/u8-w4/runs/`（dump 已删），不可达；以上核对用的是仓库里的摘录文件。

## 4. 记录的判定

- 结论原文（案例文件:428-432）："**Verdict: true positive.** Protocol status: **`verified-OOM · deployment`**, direction **unprotected** …, endpoint **Java heap OOM**, n/N **3/3** at heap 2 GiB / direct 15,872M (resolved), every capacity constraint at its shipped default. Largest failing heap budget tested: **16 GiB, 3/3** (after GC service loss); 4 GiB 3/3; 8 GiB not concluded".
- 与冻结规则的关系：两个判伪条件都没有发生（D1 的 Δ = 1.0000·D；T 在 N=2 就 OOM，没有用到"升到 N=3、4"的预设拨盘）。`verified-OOM` 要求 V1–V7 全部满足（`verification-protocol.md:205`）；`deployment` = 约束为默认（V6）且预算可接受（V7）（`:216-218`）。
- V1–V7（案例文件:454-460，全部记为满足）：V1 重复 = T 3/3；V2 对照 = C1 0/3、C2 0/3；V3 独立测量 = D1 直方图 + 3 个 dump；V4 干预 = I 0/3 且响应相同；V5 首发故障 = dump 里的线程栈和直方图；V6 默认约束 = `yaml.diff` 只有目录；V7 预算 = 2 GiB，靠 ≥ 512 MiB 常设规则，无逐案审查。
- 严格/宽松判定：案例文件里没有 "strict/lenient"、"owner call" 或 "frozen vs corrected" 的区分，只有一个判定。
- 被排除或重跑的运行：`D1-8G-attempt0`（A2，丢弃后重跑）；`B-8G-N11-1/-2`、`B-16G-N21-1/-2` 四次提前停止，案例文件写明 "count neither as survivals nor as failures"（案例文件:348-349）。`logs/batch.outcomes:15-16` 把其中两次标成 `SURVIVED`，与案例文件的"未定论"口径不同。
- 案例文件自列的归因限制（案例文件:469-475）：1600 万维 boolean 向量对向量检索不常见；单节点单客户端；16 GiB 的并发数实际为 21–42；8 GiB 未跑到 600 s；`toJson()` 和 `asComparableBytes` 未测。

## 5. 复核时值得看的点

1. **堆小于该节点的出厂解析值。** 主结论在手设的 2 GiB；节点自己会解析成 31,744 MiB（案例文件:145-147），最大只测到 16 GiB，出厂解析的堆没有跑。`deployment` 标签靠的是 ≥ 512 MiB 常设规则（`verification-protocol.md:199`）。
2. **触发负载是否现实。** 需要 DDL 权限建 `vector<boolean, 16000000>`，案例文件自己归为 malicious 且 "far past the documented dimension range"（案例文件:12, 469-471）。对 `float` 向量放大倍数是 13× 而非 52×，未测。3-b 的确认只有 1/1 次（`cassandra/stage3b-client-trigger/U8.md:206-214`）。
3. **冻结先后无法由 git 证明，且文件头时间自相矛盾。** 文件头写 stage 1 为 "13:40–14:20 EST"（案例文件:9），但 stage 2 在 13:51 复核哈希、13:54 开始运行（案例文件:10, 325-326；`logs/D1-8G-attempt0/run.meta` start=18:54:17Z = 13:54 EST；`harness/vectortype-intervention.diff:2` 时间戳 13:52:08）。按字面，设计阶段结束于首次运行之后 26 分钟。冻结的时间表还预期 stage 2 约 14:30 开始（案例文件:291）。
4. **B 组的停止规则是读数之后改的（A4）。** 两次修改都发生在 8/16 GiB 已有运行之后；改后只重跑了 16 GiB，8 GiB 的 "OOM" 预测没有验证（案例文件:340-351, 466）。16 GiB 的 3 次 OOM 中 2 次实际发出 42 个请求（案例文件:352-357；`logs/batch.outcomes:21,23`）。这些都不影响 2 GiB 的 T 组。
5. **两处数量预测偏了，方向预测都中了。** T 的存活堆 1.82–1.85 GiB < 预测的 "> 1.9 GiB"；I 的 Full GC 后存活 0.3–0.4 GB、C2 的 0.97 GB 都低于预测区间（案例文件:412-419）。另：OOM 时间有两种口径，案例文件用 GC 日志推出的 +10.6–11.8 s，`logs/batch.outcomes:2-4` 的 harness 记的是 `at+65s/+65s/+63s`（含约 48 s 的 heap dump，`logs/T-2G-N2-1/oom-check.txt:25`）；B-4G 同理（+66/+79/+74 对 +72/+86/+80）。不算矛盾，但核对时会看到两个数。
6. **干预和对照是否隔离了机制。** 补丁只去掉列表，JSON 缓冲保留（`harness/vectortype-intervention.diff:7-25`），I 的响应长度与未打补丁时相同。可留意：T 的 OOM 线程是在扩 `StringBuilder`（JSON 缓冲）时失败，不是在建列表时（`logs/T-2G-N2-1/hprofstacks.txt:2-7`）；C2（N=1，未打补丁）在 2 GiB 下 Full GC 前占用到过 1,954 MB（`logs/C2-2G-N1-3/gc-pauses-tail.txt:18`），余量很薄，设计里也说这是最弱的预测（案例文件:280）。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
