# O7 抽查 9/10 — Hadoop U31：NameNode 的 IPC Responder 在每条保持打开的连接上留住一份已经发完的响应对象

路径约定：`CASE` = `experiments/OOM-exp/hadoop/cases/Server.Responder.writeSelector--written-response-proto-kept-per-open-connection/`；"案例文件" = `CASE/Server.Responder.writeSelector--written-response-proto-kept-per-open-connection.md`（819 行，95 KB）；`logs/` = `CASE/logs/`。

- 案例文件：见上；ID `U31`（U = unprotected accumulation，即"没有任何容量控制覆盖这块内存"），来自 `hadoop:OC-267`（案例文件:5-6）
- 索引行：`experiments/OOM-exp/hadoop/cases/_INDEX.md:25`
- 机制类别：`unprotected accumulation · retention (per open connection)`，regime `default`（_INDEX.md:25）
- 证据状态：`verified-OOM · deployment`，判定 **true positive**，附注 "a caught handler OOM counts, owner 2026-12-06"（_INDEX.md:25）
- 3-a JIRA 标签：`known-fixed (incomplete)`（exact: HADOOP-8986，2.0.3-alpha 修复；被 HDFS-13665（3.3.0）的 `rv` 字段重新引入；trunk 未改；not documented）（_INDEX.md:25）
- 3-b 客户端触发级别：`alone · any user name`（对一个合法 10,000-block 文件有 READ 即可；约 3,210 条保持打开的连接）（_INDEX.md:25）

## 1. 声明

- 持有内存的结构：IPC handler 一次非阻塞写不完响应时，把连接注册到 Responder 的 write selector，并把 `RpcCall` 作为 key 的 attachment（`Server.java:1900-1901`）。写完后只执行 `call.rpcResponse = null`（`:1875-1876`，HADOOP-8986 的修复）和 `key.interestOps(0)`（`:1810`）；key 和 attachment 留到连接关闭，而 `RpcCall.rv`（`:1210` 赋值，从不清空）仍指向整棵响应 protobuf 树。我在仓库源码 `systems/hadoop/source/.../ipc/Server.java` 核对了这四处行号，内容相符。
- 没有上限：`ipc.server.max.connections` 出厂为 0（不限）；空闲连接在打开数低于 `ipc.client.idlethreshold` = 4,000 时不会被关闭；没有任何配置或计数器约束"已发完但仍被留住的响应"（案例文件:101-103, 248）。
- 声称的失效方式：每条连接留一棵树（一次合法的 10,000-block `getBlockLocations` 响应，线上 2.96 MB，堆内 7.28 MiB）；连接数 × 7.28 MiB 填满 NameNode 堆。
- 触发者：`simple` 认证下任意用户名；用 raw socket 在每条连接上连发两个 `getBlockLocations`，先读 4 字节、停 2 s、再读完全部字节，然后保持连接打开且静默（案例文件:368-389）。Client type 记为 malicious（案例文件:12）。
- 后果：出厂 JVM 默认堆（本节点 30.0 GiB）下约 3,210 条连接后 IPC handler 抛 `OutOfMemoryError: GC overhead limit exceeded`（被 `RpcCall.run` 捕获，进程不退出），但其他用户的请求从 OOM 前约 5 分钟起基本得不到服务（案例文件:22-26, 613-617）。

## 2. 冻结的设计和预测

- **堆和配置：** 主条件是不设 `HADOOP_HEAPSIZE_MAX` 的 JVM 默认堆，`MaxHeapSize` 32,210,157,568 B = 30.0 GiB（125 GiB 节点的 1/4）；2 GiB、8 GiB 为辅助档，R0 用 4 GiB（案例文件:301-305）。所有容量配置为出厂默认（案例文件:274-281）。非默认的只有环境项：`dfs.replication=1`、单节点、攻击者/探针/NameNode 同机走 loopback、NameNode `nofile` 65,536（案例文件:282-289）。
- **各 arm（condition）：** T-def = 测试组，30 GiB，3 次；CB = 低倍数对照（0.7×k₁ 条连接，保持打开）；CA = 归因对照（每条连接读完即关）；I1 = 干预（补丁一行 `call.rv = null`）；T-2G / T-8G = 小堆档；CR（立即读）、ST（原装客户端）、TB（批量放大、`nofile` 1,024）= 辅助，不计入判定（案例文件:477-487）。k = 首次 OOM 时两个响应都已读完且仍打开的连接数。
- **预测原文：** "**T-def (30.0 GiB), 3/3:** … the first `java.lang.OutOfMemoryError` (GC overhead limit exceeded or Java heap space) at **k ∈ [2,750, 3,700]** (centre ≈ 3,120)"（案例文件:441-445）；"**Ladder:** T-2G k ∈ [175, 245] (≈ 2–5 min); T-8G k ∈ [725, 975]."（:451）；CB "no OOM; trees = n_B ± 32 at the hold end … STW < 50 % in every 60 s window; probe ≥ 95 %"（:480）；CA "no OOM; trees ≤ 32 + in-flight"（:481）；I1 "no OOM; trees ≤ in-flight at every histogram (≤ 2 × 32) … **all 7,900 responses SUCCESS with R_legal bytes**"（:482）。
- **判定规则：** O1 "first OOM (any thread), k in range, `histo-endpoint` trees ≈ k (+ in-flight), D1 ≥ 80 % of live heap" → "`verified-OOM · deployment` → true positive (a caught OOM counts, owner 2026-12-06)"（:455）；O5/O9 为否证并停止，O6 为只有服务损失无 OOM，O7 为 k 落在区间外（:459-463）。
- **冻结与读数的时间（git）：** 设计提交 `8f5777efa`，2026-12-07 19:14:50 -0500 = 17:14:50 MST，此时 §3、§4 均为 "pending"。节点锁 17:16:13 MST，第一次运行 R0 17:23，T-def-1 17:29:50（`logs/batch.log:1`）。结果提交 `29847f973`，2026-12-08 00:51:29 -0500。
- **预测是否被改过：** 我对三个提交和今天的文件分别重算了 §1–§2 的 sha256，全部是 `c3a3dbe558b98dee…`，与案例文件:545 记录的冻结值一致。即 §1–§2（含全部预测和判定规则）自冻结提交以来逐字未变。冻结后的改动只在哈希范围之外：表头的 Stage 2 / Verdict 行、Summary 第一条、§3、§4，以及 2026-12-08 提交 `843bfb09b` 加的 Client type 行（:12）。
- **amendments.md（6 条，全部标 2026-12-07；文件本身只在结果提交 `29847f973` 里出现，所以各条的先后只能依据文件自述的时间，git 无法独立确认）：**
  - A1（"before any run"）：owner 对 §2.9 七个开放点的答复，全部"按设计"。注意原文写的是 "Given by the parent session on the owner's standing instructions"（amendments.md:11），即由父会话代答。**读数之前。**
  - A2（17:30，R0 之后、计数运行之前）：R0 的 NameNode 实际 `nofile` 是 1,048,576 而不是设计的 65,536（`ulimit` 没传进 systemd scope）；改用 `prlimit`，此后每个计数运行记录 65,536。**在 R0 读数之后、T-def 读数之前。** 同条指出旧案例 S1/U6/A4 实际也是 1,048,576。
  - A3（无具体时刻）：harness 实现细节。其中两点在读数之后：kick 的等待从 300 s 改为 120 s（20:14 MST，ca-3 起）；CB 的 "STW < 50 %" 判据改为**扣除 harness 自己的直方图暂停后**读取（`gcstw2.py`；A3 未写这一改动的时刻，仓库里该文件的修改时间是 12-07 21:27，时区未能确认；CB 的原始读数是 85–94 %，所以这一读法是看到读数后定的）。**部分在读数之后。**
  - A4（17:29，R0 之后）：R0 的预登记规则全部通过，§2.4 的 k 表不重算。**在 R0 读数之后、T-def 之前；无设计改动。**
  - A5（18:03，T-def-1 之后、对照之前）：定 k₁ = 3,209、n_B = 2,246（设计规定此时才定）；并规定"首次 OOM 时刻"取 driver 在 `.out` 里看到 OOM 的那一秒，而不是 `onoom.sh` 的时刻（开了 heap dump 后者晚 221–254 s）。**在 T-def-1 读数之后**；这是测量口径的确定，影响 k 的取值窗口（见 §5 第 3 点）。
  - A6（22:47，全部运行之后）：记录与预测不同的读数（ST 75/300 高于预测的 ≤ 30；TB 首个 OOM 线程是 Jetty `/jmx`；30 GiB 下 kick 从未被应答；2/8 GiB 下探针仍 ≥ 99 %）。**读数之后；记录性质，无设计改动。**

## 3. 读数

| condition | 预测 | 实测（案例文件） | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| T-def（30 GiB） | OOM，k ∈ [2,750, 3,700] | k = 3,209 / 3,212 / 3,209；首次 OOM 在开始后 890 / 867 / 879 s；live 0.78 H | 3/3 | `logs/tdef-{1,2,3}/summary.txt:13`；`run.log:10` | 已核对 k 和 in-flight 32。OOM 时刻：`run.log` 为 890/867/879 s；`summary.txt:13` 为 890/878/933 s（按 A5 这是另一种算法的交叉核对值） |
| T-def 首个 OOM 线程 | IPC handler 或 Jetty/daemon | 三次都是 IPC handler（`LocatedBlockProto$Builder` / `setupResponseForProtobuf:3593` / `DatanodeInfoProto$Builder`） | — | `logs/tdef-*/oome-java_pid*.txt:2-22`；`endpoint.txt` | 已核对（栈底均为 `Server$RpcCall.run` → `Server$Handler.run`）；heap dump 已删，只剩这份报告 |
| T-def 堆占用 | D1 ≥ 80 % live | endpoint 3,209 / 3,211 / 3,207 棵树，23,883 / 23,889 / 23,880 MiB；每棵 7.28 MiB | — | `logs/tdef-*/summary.txt:2-7` | live 值已核对。树数**不一致（小）**：tdef-3 日志为 3,209.51（案例文件:597 写 3,207）；afterclose 日志 3,209.26 / 3,210.79 / 3,209.23（案例文件:619 写 3,207 / 3,211 / 3,207）。base：tdef-3 日志 450.6 MiB（案例文件:589 写 450.2–450.3） |
| T-def 堆和 nofile | 30.0 GiB，65,536 | 同 | — | `logs/tdef-*/vmflags.txt:3-4` | 已核对（`MaxHeapSize=32210157568`，`Max open files 65536`） |
| CB（2,246 条，保持打开） | 不 OOM；STW < 50 % | 2,246 / 2,246 / 2,243 棵树，16.8 GiB = 0.55 H，无 OOM；kick 后 1 棵树 449.6 MiB | 0/3 | `logs/cb-*/summary.txt:5-8`；`endpoint.txt:3`；`gcstw2.txt` | 已核对。STW：含直方图暂停 94 / 92 / 85 %，扣除后 35 / 32 / 30 %。探针 cb-1 日志 674/674（案例文件:630 写 675/675） |
| CA（3,950 条，读完即关） | 不 OOM；树 ≤ 32 | 每个直方图 1 棵树，live ≈ 448 MiB，7,900 SUCCESS | 0/3 | `logs/ca-*/summary.txt:3-12`；`endpoint.txt:3` | 已核对 |
| I1（补丁 `call.rv = null`，3,950 条保持打开） | 不 OOM；树 ≤ 64；7,900 SUCCESS | 0 棵树，live 451.7–452.4 MiB，7,900 SUCCESS × 2,960,215 B | 0/3 | `logs/i1-*/summary.txt:3-12`；`harness/i1/i1-Server.java.diff`；`logs/i1-1/jars.sha` | 已核对（diff 只加一行；common jar `a8dc0fd4…` ≠ 原版 `b049c9e2…`） |
| T-2G / T-8G | k ∈ [175, 245] / [725, 975] | k = 209 / 847 | 1/1，1/1 | `logs/t2g/summary.txt:13`；`logs/t8g/summary.txt:13` | 已核对。t2g 探针日志 277+420 = 697（案例文件:679 写 698/698） |
| T-2G OOM dump 的持有者 | 树只经 attachment 可达 | 209 个 attached `RpcCall`：`rv` set、`rpcResponse` null、queue 0 | — | `logs/t2g/paths-oom.txt:1-2, 13-60` | 已核对；逐棵查根路径的只有 5 棵（`--max 5`），其余 204 棵靠 `RpcCall` 字段统计 |
| CR / ST / TB（辅助） | ≤ 10 % / ≤ 30 of 300 / k ∈ [28, 34] | 0 棵树 / **75 of 300**（超出预测）/ k = 31 | 0/1，0/1，1/1 | `logs/{cr,st,tb}/summary.txt` | 已核对 |
| 配置默认值 | 全部默认 | 同 | — | `logs/tdef-1/getconf.txt:1,2,6,13,19` | 已核对 5 项 |
| DataNode 被判死 | — | T-def-2、-3 结束时 `MissingBlocks` = 20,000 | 2/3 | `logs/tdef-{2,3}/run.log:21` | 已核对；tdef-1 无结束检查行（案例文件称 JMX 无应答） |

原始运行目录（`/mydata/jingsong-oom/U31/runs/`，完整 NameNode 日志、gc.log、攻击者逐连接 JSON 全文）在节点 `pc85` 上，不可达；7 个 heap dump 分析后已删（`logs/deleted-dumps.txt`）。以上核对用的是仓库里的摘录。

## 4. 记录的判定

- 结论原文要点（案例文件:762-782）：true positive，`verified-OOM · deployment`；由冻结规则 O1 推出（k 在区间内、树数 ≈ k、D1 96–98 % ≥ 80 %），不是 O7（区间外修正）。
- V1–V7（协议 `experiments/OOM-exp/verification-protocol.md:193-199`）在案例文件里的状态：V1 重复 = T-def 3/3；V2 对照 = CB 0/3、CA 0/3；V3 独立测量 = full-GC 类直方图的树数对 `NumOpenConnections`/`SentBytes`，加两份 dump；V4 干预 = I1 0/3 且响应全部送达；V5 首个错误 = dump 里的抛出线程 + endpoint 直方图 + GC 日志；V6 默认约束 = `getconf.txt`；V7 预算 = JVM 默认 30.0 GiB。全部记为满足。
- 严格与宽松：没有 "strict / lenient" 或 "frozen vs corrected" 两套判定。判定依赖一条 owner 裁决："a caught OOM counts, owner 2026-12-06"——OOM 被 handler 捕获，NameNode 进程和线程都没有退出（案例文件:611-612）。
- 排除或重跑：没有。20 次节点运行（G、R0、18 次计数/辅助）全部按冻结顺序跑完，无丢弃、无重跑（案例文件:741-743；`logs/batch.log` 每次 "exit 0 leftover 0"）。扩展 E 未启用。
- 未命中的预测（都在辅助或次要项）：ST 75/300 对预测 ≤ 30；30 GiB 下 kick 3/3 未被应答，"释放规则"在该堆上未观察到（在 CB、T-8G、TB 观察到）；T-def 预测探针 "< 50 % success"：OOM 之后为 0/8、2/8、2/8；OOM 之前的攻击期间按调用数计是 99 %（`logs/tdef-*/summary.txt:18-19`），案例文件称探针从 OOM 前约 5 分钟起挂起（该时刻我没有在摘录里逐条核对）。

## 5. 复核时值得看的点

1. **OOM 被捕获，进程未退出。** 判定成立依赖 owner 2026-12-06 的裁决（案例文件:455, 762）。30 GiB 下的实际后果是服务停摆和 DataNode 被判死（2/3）；2 / 8 GiB 下探针仍 ≥ 99 %，只有大的 `getBlockLocations` 失败（案例文件:804-806）。
2. **触发负载是否现实。** 需要约 3,210 条并发保持的连接，NameNode `nofile` 须 ≥ 4,096；OS 默认 1,024 时单次 `getBlockLocations` 形态到不了默认堆（案例文件:522-526, 813-814）。运行用 65,536，是 owner 接受的环境值，非 Hadoop 默认。客户端是刻意"先读 4 字节再停 2 s"的 raw socket，且同机 loopback；立即读的客户端留 0 棵树（CR），原装客户端在 loopback 上留 75/300（ST）；"真实网络上原装客户端也会触发"没有跑（案例文件:530-534）。
3. **k 的取值口径在 T-def-1 之后才定（A5，amendments.md:79-83）。** `summary.txt` 的另一算法给 tdef-2 878 s、tdef-3 933 s，`gcstw2.txt` 用的 OOM 时刻也是后者（18:19:55、18:54:45，而非 18:19:44、18:53:50）。因最后一次应答在 810–818 s，两种口径下 k 相同（3,209/3,212/3,209），不影响结论，但可自行确认。
4. **CB 的 STW 判据在读数后改了读法（A3，amendments.md:52-54）。** 冻结预测是 "STW < 50 % in every 60 s window"；原始读数 85–94 %，扣除 harness 直方图暂停后 30–35 %。CB 的无 OOM、堆平稳、探针 100 % 不受此影响。
5. **A1 的 "owner answers" 是父会话按 owner 的常设指示代答**（amendments.md:11），不是 owner 当场逐条答复；amendments.md 的时间戳无法用 git 独立确认（只有一次提交）。
6. **案例文件与摘录日志的小出入**（均不改变结论）：tdef-3 endpoint 树数 3,207 对 3,209.5；afterclose 3,207 对 3,209；tdef-3 base 450.6 MiB 对 "450.2–450.3"；cb-1 探针 675 对 674；t2g 探针 698 对 697。另：堆是出厂默认值，不小于默认；`dfs.replication=1` 使每棵树偏小（保守方向，案例文件:283-284）。

## 6. 复核记录
| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
