# O7 抽查 4/10 — Cassandra C5：开启 hints 压缩后，每个不可达目的节点各占一个约 15 MiB 的 direct 压缩缓冲区，总和无上限

路径均相对于仓库根。`CASE` = `experiments/OOM-exp/cassandra/cases/hints_compression-compressionBuffer--per-destination-writers/hints_compression-compressionBuffer--per-destination-writers.md`；`LOGS` = 同目录下的 `logs/`。

- 案例文件：`CASE`（721 行）；无 `amendments.md`
- 索引行：`experiments/OOM-exp/cassandra/cases/_INDEX.md:125`（表头在 :86）
- 机制类别：`convergence · multiplicity`（多个各自有界的持有者数量叠加，耗尽共享预算）；Regime 列为 `default`
- 证据状态：`verified-OOM · deployment`（JVM direct-buffer OOM；索引行注明 "the claim is limited to deployments that t…"，即仅限开启 `hints_compression` 的部署）；Verdict 列 `true positive`
- 3-a JIRA 标签：`new (related: CASSANDRA-9428, 6230)`（`cassandra/stage3-jira-check/C5.md`）
- 3-b 客户端触发级别：`given a remote-DC outage of ≈ 50+ nodes (hints_compression on) · data role; coordinator`（`cassandra/stage3b-client-trigger/C5.md`）

## 1. 声明

持有内存的结构是 `CompressedHintsWriter.compressionBuffer`（`systems/cassandra/source/src/java/org/apache/cassandra/hints/CompressedHintsWriter.java:39,53-55`，我已对照源码：只增不减的 direct buffer，实例字段，每个 writer 一个）。没有任何配置项声明它的上限；案例认为它只有一个隐含的单 writer 上限 16,843,037 B（由 `max_mutation_size` 16 MiB 推出，`CASE:42-50`），而所有 writer 的总和只受 JVM `MaxDirectMemorySize` 约束（`CASE:135`）。`HintsWriteExecutor.java:43-44` 的注释写的是 "will also share a compression buffer"（已核对源码），实际实现是每个 writer 各一个。
触发方式：协调节点所在 DC 正常，另一个 DC 的 N 个节点不可达；客户端以 `LOCAL_ONE` 写入大（15 MiB，低于 16 MiB 上限）的 blob，每次写入给 3 个不可达副本各存一条 hint，每个目的节点开一个 writer 并保留约 15.06 MiB 缓冲区，直到 hints 文件达到 128 MiB、节点恢复或关机（`CASE:93-112,122-126`）。后果：`HintsWriteExecutor` 线程抛 `OutOfMemoryError: Direct buffer memory`，Cassandra 随后强制堆 OOM 并被 `kill -9`。
前提（案例自己写明）：`hints_compression` 不是出厂默认（默认不压缩）；需要约 50 个以上节点同时不可达；`Client type` 行标为 "malicious"（62 次 15 MiB 写入，key 按不可达 token 范围逐个挑选，`CASE:12`）。

## 2. 冻结的设计和预测

**预算与配置。** 堆 `MAX_HEAP_SIZE=2048M`（G1）；direct 上限 D 从 {512…2048} MiB 中按规则选（`CASE:187-189`）。所有容量配置为出厂默认；唯一非默认功能开关是 `hints_compression: [{class_name: LZ4Compressor}]`（`CASE:168-174`）。与出厂默认的关系：`cassandra-env.sh` 在实验机（64 GiB）上会解析出堆 31,744 MiB / direct 15,872 MiB；案例声称的部署是"4 GiB 节点"，该节点解析为堆 2,048 / direct 1,024 MiB（`CASE:191-196`；我对照 `conf/cassandra-env.sh:57-68` 核对：堆 = RAM/2，direct = RAM/4，成立）。拓扑是模拟的：1 台主机上 `dc1`=受害节点 A，`dc2`=64 个实例，加入后 `kill -9`，`num_tokens: 1`（`CASE:176-184`）。

**各 arm（condition）与预测原文**（`CASE:376-384`，"Prediction (fixed now)"）：
- Cal（校准，D=2048，N=64）："no OOM. All 62 writes acked. 64 open writers, 64 distinct buffers … U_cbuf = 64 × cap ≈ 964 MiB (± 1 MiB)"
- T1–T3（测试，D=D\*，N=64）："direct-buffer OOM 3/3, at a write index w_OOM in [w_pred − 6, 62], with w_pred = ⌈(D* − B0 − slabs − 30)/15.06⌉ − 2. At failure: open-writer buffer sum ≥ D* − B0 − 96 − 64 MiB. Dump: DirectByteBuffers held by `CompressedHintsWriter` ≥ 0.8 × (D* − B0 − 96)"
- L1–L3（对照，低目的节点数 N_low）："survive 3/3. All 62 writes acked. U_plateau ≤ 0.7 · D*. Open writers = N_low"
- I1–I3（干预：补丁让所有 writer 共用一个缓冲区）："survive 3/3. All 62 writes acked. `TotalHints` +186 … **1** distinct `buf`. U_plateau − B0 ≤ 96 + 16 + 4 MiB"
- T0（不挂 Byteman 跟踪）："as T (OOM), so the trace does not create the endpoint"；Bd（D\*+128）："OOM if U_plateau(Cal) + 30 > D* + 128, else survive"
- D\* 的选择规则："the largest value in {1,024, 896, 768, 640, 512} MiB with D* ≤ U_plateau(Cal) − 32 MiB. Expected: 1,024"（`CASE:388-389`）。即 D\* 是看了 Cal 读数后按预先写好的规则确定的。

**判定规则**（`CASE:361-363, 477-502`）：终点 = `system.log` 出现 "OutOfMemory error letting the JVM handle the error" + `Direct buffer memory` **且** A 进程结束；"V1–V7 met → true positive (`verified-OOM · deployment`; `diagnostic` only if T0 shows the endpoint needs Byteman)"。有效运行条件之一："the client acked every write before an OOM"（`CASE:489-490`）。

**时间顺序（git）。** 案例文件第一次提交是 `b037b4fb2`（2026-11-18 02:52:50 -0500），其中已有 §1–§2、冻结 sha256、§3.0（含 Cal 读数和 D\* 的选择），§3 其余和 §4 为 "pending"。而全部 14 次运行在 2026-11-17 23:25 – 11-18 00:12 完成（`LOGS/queue.log:1-25`，日志文件时间戳）。**因此 git 不能证明 §2 早于读数；"先冻结后运行"未能确认**，只有文件内自述的 sha256（`CASE:513`）和表头时间。表头自身有重叠：Stage 1 写 "22:44–23:30 EST"（`CASE:9`），Stage 2 写 "22:55 EST onward"（`CASE:517`）、runs 从 23:01 起（`CASE:10`），而 Shake/Cal 在 23:25–23:30 已跑完；harness 文件时间戳为 22:58–23:01。
我能确认的：今天文件的 §1–§2（第 29–512 行）sha256 = `713e4e4f…aa18b49`，与 `b037b4fb2` 中第 24–507 行的哈希相同，也与文件记录的冻结哈希相同，即**自首次提交以来预测和判定规则没有改动**。之后的提交：`8bf51cc19`（11-18 05:30，补全 §3–§4 和 `logs/`）、`843bfb09b`（12-08，只加了 `Client type` 一行）。

## 3. 读数

D\* 实际按规则取 896 MiB（1,024 差 7.9 MiB 不满足规则，`CASE:524-525`），N_low = 29。B0 = 运行前 direct 基线 50.3 MiB；U_cbuf = 跟踪得到的未关闭 writer 的缓冲区总和。

| condition | 预测 | 实测 | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| Cal D=2048 N=64 | 不 OOM；64 个缓冲区；U_cbuf≈964 MiB | 不 OOM；64×15,790,416 B=963.77 MiB；平台 1,048.1 MiB | 0/1 | `LOGS/runs/summary-all.txt:2`；`cal/marks.txt:6`；`cal/hprof-direct.txt:21` | 已核对 |
| T1–T3 D=896 N=64 | direct OOM 3/3；写序号在 [40,62]；缓冲区和 ≥685.7 MiB | direct OOM 3/3；62 次写入全部结束后 16–18 s 才 OOM；51 个缓冲区=768.0 MiB；OOM 前最后采样 882.4 MiB | 3/3 | `summary-all.txt:3-5`；`T1/first-oom.txt:5-11,26,47`；`T1/hprof-direct-detail.txt:24`；`T{1,2,3}/hprof-direct.txt:21`；`T1/samples.csv:112` | 已核对（OOM 栈、768.0、882.4、51 个）；T2/T3 的 OOM 原始栈不在仓库，只有汇总行 `directOOM=3` |
| L1–L3 D=896 N=29 | 存活 3/3；平台 ≤627.2 MiB；open writers = 29 | 存活 3/3；平台 460.8/490.9/475.8，峰值 ≤552.1 MiB；**未关闭 writer 23 个**（6 个因文件到 128 MiB 关闭） | 0/3 | `summary-all.txt:6-8`；`L1/marks.txt:6`；`L1/hprof-direct.txt:21` | 已核对；writer 数与预测不符（案例已列为偏差 3） |
| I1–I3 补丁 D=896 N=64 | 存活 3/3；186 hints；1 个缓冲区；平台−B0 ≤116 MiB | 存活 3/3；186；1 个；79.1 MiB（平台 129.5） | 0/3 | `summary-all.txt:9-11`；`I1/marks.txt:6`；`I1/javap-patch.txt:6` | 已核对 |
| T0 无 Byteman D=896 | OOM | direct OOM；dump 中 51 个缓冲区 | 1/1 | `summary-all.txt:12`；`T0/first-oom.txt:6,11,26`；`T0/hprof-direct.txt:21` | 已核对 |
| Bd D=1024 N=64 | OOM | direct OOM；60 个缓冲区=903.5 MiB；最后采样 1,017.9 MiB | 1/1 | `summary-all.txt:13`；`Bd/first-oom.txt:6,11`；`Bd/hprof-direct.txt:21`；`Bd/A-flags.txt:1` | 已核对 |
| U0 不压缩 D=896（可选） | 平台−B0 ≤100 MiB；0 个压缩 writer | 存活；64.1 MiB；0 | 0/1 | `summary-all.txt:14` | 已核对 |

其他核对：`MaxDirectMemorySize=939524096`（896 MiB）、`MaxHeapSize=2147483648`（`LOGS/runs/T1/A-flags.txt:1-2`）已核对；yaml 与出厂差异仅拓扑/目录行加 `hints_compression`（`T1/A-yaml.diff:1-36`）已核对。
"A 进程被 `kill -9`"：证据在 `launch.log`，只在实验节点 `ms0604:/mydata/s4/c5-w1/` 上，仓库内**未找到**；仓库里 T1、T2 的 `outcome.txt:1` 写的是 `A=alive`（T3/T0/Bd 为 `A=DEAD`）。Byteman 原始跟踪 `c5.trace`、`system.log` 全文、heap dump 也只在节点上，无法核对。

## 4. 记录的判定

结论原文要点（`CASE:672-690`）："**Verdict: true positive.** Protocol status: **`verified-OOM · deployment`** … The claim covers deployments that enable `hints_compression` (LZ4 here); the shipped default writes hints uncompressed and has no such holder (U0)"。推导：T 3/3 到达冻结的终点，L 3/3 和 I 3/3 未到达，T0 说明不依赖 Byteman，按 `CASE:500` 的映射得 true positive。
V1–V7（`CASE:694-702`，全部记为 "yes"）：V1 重复（T 3/3）；V2 匹配对照（L 3/3 存活）；V3 独立测量（跟踪 + JMX + dump；无计数器 K）；V4 干预（I 3/3 存活，186 hints）；V5 首个错误（`HintsWriteExecutor:1` 栈在 `CompressedHintsWriter.java:55` + dump）；V6 容量配置均为默认（`hints_compression` 视为功能开关而非容量约束）；V7 预算（堆 2,048、direct 896/1,024 ≥ 512 MiB 的常设规则）。
没有 strict/lenient 或 owner call 的区分记录。没有运行被排除或重跑（`CASE:541-542,721`）。第一个 stage-2 会话在队列跑完后因 API 用量上限中断，02:54 由新会话接手做 dump 分析并写 §3–§4（`CASE:531-551`），即判定由没有执行运行的会话写成。案例列出 7 条偏差（`CASE:631-647`）。

## 5. 复核时值得看的点

1. **冻结先后无法由 git 证明**：首次提交（02:52）晚于全部运行（至 00:12），且同一提交里已有 Cal 读数；表头 Stage 1 的结束时间 23:30 晚于 Shake/Cal 的运行时间（`CASE:9-10,517`；`LOGS/queue.log`）。§3.0 自称 "written 23:32, before any T run"，而 `queue.log:1` 显示 T1 于 23:31:44 开始。
2. **T 的"写序号"预测未按原意命中**：预测 OOM 发生在写入期间的第 [40,62] 次写；实际 62 次写全部结束后 16–21 s 才 OOM。案例把窗口改读为"目的节点序号"（第 52 个 writer）并记为 "yes"（`CASE:624,640-641`）。这是读数后的重新解释；OOM 本身和缓冲区总和的预测是命中的。
3. **"All 62 writes acked" 与日志不一致**：每次运行有 1–4 次 `timeout`（如 T1 `ok=59 timeout=3`，`LOGS/runs/T1/client.log:1`），而有效运行规则要求 "the client acked every write"（`CASE:489-490`）；§3.4 仍写 "all 62 writes were acked"（`CASE:624`）。设计另一处预期过超时并让客户端继续（`CASE:309`），hints 数在存活运行中为 186。
4. **预算与部署前提**：D\*=896 MiB 是按规则从 Cal 选出的，不是任何节点的默认组合（堆 2,048 对应 4 GiB 节点，其 direct 默认是 1,024）；在 1,024 MiB 只跑了 1 次（Bd）。实验机自身默认是堆 31 GiB / direct 15.5 GiB。还需要非默认的 `hints_compression`（`CASE:168-174`）。是否算 `deployment` 取决于对这两点的接受程度。
5. **触发负载是否现实**：64 个节点同时不可达 + 62 次 15 MiB 不可压缩 blob + 按 token 范围挑 key + `num_tokens: 1`（`CASE:12,178-179,305`）；案例自己估算 2 GiB direct 需要约 130 个不可达节点（未运行，`CASE:706-707`）。
6. **对照组偏差与进程终止证据**：L 组实际只有 23 个未关闭 writer 而非 29（`CASE:636-639`），对照的"多重度"比设计更低；T1/T2 的 `outcome.txt` 记 `A=alive`，案例解释为检查时 JVM 仍在写 heap dump（`CASE:643-644`），但 `kill -9` 的证据不在仓库里。

## 6. 复核记录

| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
