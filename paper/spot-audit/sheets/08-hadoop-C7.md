# O7 抽查 8/10 — Hadoop C7：每个文件可挂 32 × 16 KiB 的 `user.*` xattr，NameNode 堆被 xattr 值填满而没有任何计数或配额看见

路径均相对 `experiments/OOM-exp/hadoop/cases/`；`CASE` = `XAttrFeature--user-xattrs-per-file-outside-counts-and-quotas/XAttrFeature--user-xattrs-per-file-outside-counts-and-quotas.md`，`LOGS` = 同目录下 `logs/`。

- 案例文件：`CASE`（635 行，约 80 KB）；修订记录 `amendments.md`（同目录，56 行）
- 索引行：`_INDEX.md:19`
- 机制类别：`convergence · multiplicity`（每个局部上限都守住，但实例个数无上限，总和超出预算）；配置 `default`（`_INDEX.md:19`）
- 证据状态：`verified-OOM · deployment`（V1–V7 全满足、终点是 OOM、在出厂默认配置下），判定 **true positive**（`_INDEX.md:19`）
- 3-a JIRA 标签：`known-fixed (incomplete)`（部分：HDFS-2006 的 per-inode 上限，设计讨论里提过恶意撑大 NN；部分：HDFS-8900 的 32 KiB 硬上限；文档只说了一部分）（`_INDEX.md:19`）
- 3-b 客户端触发级别：`alone · any user name`（任意用户名即可；后果是 NameNode 退出或 RPC 全死，同堆重启陷入崩溃循环）（`_INDEX.md:19`）；案例文件另标 Client type = malicious（`CASE:12`）

## 1. 声明

HDFS 对 xattr 有两个 per-inode 上限：`dfs.namenode.fs-limits.max-xattrs-per-inode` = 32 和 `dfs.namenode.fs-limits.max-xattr-size` = 16,384 B（`FSDirXAttrOp.java:435-446`、`:383-386`）。大于 1,024 B 的值不打包，各自作为独立 `byte[]` 留在该 inode 的 `XAttrFeature` 里直到 inode 被删（`XAttrFeature.java:47-67`），并写入 edits 和 fsimage（`CASE:28-36`）。
案例声称：两个上限都守住，但 `setXAttr` 不调用 `checkFsObjectLimit`，也不计入任何配额；`dfs.namenode.max.objects` 默认 0（关），即使打开也只数对象个数，不数 xattr 字节（`CASE:199-203`、`:231-235`）。
触发者：默认 `simple` 认证下任何有可写目录的用户，在自己 home 目录里创建空文件，每个文件 `setXAttr` 32 次（每次 16,384 计数字节），每个文件钉住约 527 KB NameNode 堆（`CASE:321-329`）。
后果：NameNode Java 堆 `OutOfMemoryError`，随后进程退出或进程在但 RPC 不再应答，所有 HDFS 用户失去服务；值随 edits/fsimage 持久化，同堆重启失败（`CASE:613-623`）。

## 2. 冻结的设计和预测

- **堆和配置**：主条件 2 GiB（`HADOOP_HEAPSIZE_MAX`，**小于出厂默认**）；向上 4/8/16 GiB；T-def 不设堆 = JVM 默认，在该节点（125.8 GiB 内存）解析为 30.0 GiB（`CASE:309-315`）。所有容量配置为出厂默认，仅 I1、I3、AQ 三个 arm 各改一项（`CASE:284-297`）。
- **arm（condition）**（`CASE:448-461`）：T = 测试（按上述负载填到 OOM）；CA = 对照，同样 160,000 次调用但落到 64 个文件上；CB = 对照，只填 0.7 k₁ 个文件，保持后删除；I1 = 干预，`max.objects` 设为 0.7 k₁；I2 = 干预，打补丁加 512 MiB 的 xattr 字节总预算（diagnostic 构建）；I3 = 干预，关掉 xattr；AQ = 配上 `max.objects`=1,000,000 和名字/空间配额仍应 OOM；AS = 快照放大（需管理员 `allowSnapshot`）；RS-E/RS-I = 从 edits / fsimage 重启。k₁ = 第一次 T-2G 运行的失败文件序号。
- **预测原文**：`CASE:450` "O1 in 3/3, k ∈ [2,490, 3,843]"；`CASE:452` "O1 (or O2) in 3/3, k ∈ [40,125, 58,768]"；`CASE:419-420` "The 2 GiB dump holds 32 × (k − 1) (± 512) `byte[16381]` reachable only through inode `XAttrFeature`s, ≥ 60 % of the heap."；`CASE:421-422` "the probe's small operations keep succeeding (≥ 95 %) with longer latencies"；CA `CASE:453` "no OOM; heap after GC flat at B + E + RC + 64 R (≈ 32 MiB) + 5,000 × 100 B ± 10 MiB"；I1 `CASE:455` "no OOM; creates refused from ≈ 0.7 k₁ files on"。R（每文件保留字节）= "527,416 B (0.503 MiB) ± 0.5 %"（`CASE:328`）。
- **判定规则**（`CASE:427`）：O1 "first heap OOM at k in band … with the dump/histogram showing D1 as the dominant holder (≥ 60 % of heap)" → "if V1–V7: `verified-OOM · deployment` → true positive"；O2 = 首个 OOM 落在其他线程（含 Jetty）但 D1 占大部分堆（`CASE:428`）；O7 = k 出带但持有者确认（`CASE:433`）。
- **时间顺序（git）**：§1–§2 冻结提交 `9a1ba89f4`，2026-12-06 14:08:24 -0500（= 12:08 MST），当时 Verdict 为 `pending`。第一次读数 R0 开始于 2026-12-06 17:35:06 MST（`LOGS/batch.log:1`），在冻结提交之后约 5.5 小时。结果提交 `43755b609`，2026-12-07 04:17:15 -0500。之后 `843bfb09b`（12-08）只加了 `CASE:12` 的 Client type 行。
- **预测是否改过**：我对三个提交和今天的文件分别用 `CASE:480` 给出的 awk 命令重算 §1–§2 的 sha256，四次都是 `2bc3a048…382e47`，与 `CASE:480` 声明的一致。**§1–§2 自冻结后逐字未变。**
- **修订（`amendments.md`，A1–A4）**。注意该文件首次进入 git 就是结果提交 `43755b609`，所以下面的时刻只是文件自述，git 无法独立确认：
  - **A1**，2026-12-06 17:40 MST（`amendments.md:5`）：R0 的三次直方图后各加一次 live heap dump 按长度数 `byte[16381]`，因为 `[B` 总量有约 10 MB 噪声。只改仪器。自述"before R0"，即**在任何正式读数之前**（依据是一次 300 文件的 smoke 检查，不算正式运行）。**时刻不一致**：`LOGS/batch.log:1,21` 显示 R0 在 17:35:06–17:38:19 运行，早于 17:40；但 R0 的日志里确有三份 dump 分析（`LOGS/R0/dump-analysis-b0.txt` 等），说明改动在 R0 运行时已生效，17:40 更像是写下文字的时间。
  - **A2**，2026-12-06 20:05 MST（`amendments.md:14`）：第一个会话在 R0 和 T2G-1 后中止，第二个会话续跑；固定 k₁ = 3,423，按冻结公式推出 k_B = 2,395、M_I = 2,414、k_s = 3,223 和运行顺序。**在 R0、T2G-1 读数之后**（k₁ 按设计本来就取自 T2G-1），**在所有对照/干预读数之前**（`batch.log:66` CA-1 于 20:56 开始）。
  - **A3**，2026-12-06 20:43 MST（`amendments.md:34`）：停止规则里 "15 min after the last call" 读作最后一次**成功**调用；T2G-3 的攻击端手动停止，之后 `run.sh` 看门狗改为 900 s。**在 T2G-1、T2G-2 读数之后、T2G-3 运行期间**，在对照运行之前。改的是运行何时结束，不是负载、预测或判定规则。
  - **A4**，2026-12-07 02:12 MST（`amendments.md:45`）：记录会话因用量限制暂停 00:27–02:10，后台 driver 无人值守跑完；共 25 次运行、约 6.4 h；RS-E/RS-I 在第一次重启即 OOM，后续步骤未跑。**在全部读数之后**，纯记录。

## 3. 读数

R 预测 = 527,416 B/文件。核对来源：`S` = `LOGS/summary-all.jsonl`（每行一次运行，括号内为行号）。

| condition | 预测 | 实测 | 失败/总数 | 日志位置 | 核对 |
|---|---|---|---|---|---|
| R0 可达性 2 GiB | 1,000 文件 Δheap = 527.4 MB ± 1 %，Δ`byte[16381]` = 32,000 | Δ直方图 529,144,560 B（+0.33 %）；dump 32,032 − 32 = 32,000 | 0/1（按设计无 OOM） | `LOGS/R0/run.log:8,11`；`R0/dump-analysis-b0.txt:19`、`-b1.txt:19` | 已核对 |
| T-2G ×3 | OOM，k ∈ [2,490, 3,843] | k = 3,416 / 3,416 / 3,429；dump 109,297 / 109,305 / 109,722 个 `byte[16381]`，全部由 `XAttr` 引用 | 3/3 OOM | `T2G-1/dump-analysis-java_pid3974623.txt:19,23,31`；`T2G-1/namenode-first-ooms.txt:2-3`（首条 OOM：Jetty `/jmx`，`Java heap space`）；`T2G-2/…pid3988198.txt:19`；`T2G-3/…pid4000808.txt:19` | 已核对（109,297/32 = 3,415.5） |
| T-4G / 8G / 16G | k ∈ [5,179, 7,767] / [10,557, 15,615] / [21,313, 31,311] | k = 6,840（dump 218,864）/ ≈12,394 / ≈24,825 | 各 1/1 OOM | `T4G-1/dump-analysis-java_pid118472.txt:19`；S(15)、S(16) `files_full` 12,393、24,824 | 已核对 |
| T-def ×3（JVM 默认 30.0 GiB） | OOM，k ∈ [40,125, 58,768] | 填满 46,514 / 46,513 / 46,511 个文件后 OOM（`GC overhead limit exceeded`）；`MaxHeapSize=32210157568`；结束时 `XAttr` 1,488,671 个、`[B` 24.42 GB | 3/3 OOM | `Tdef-1/vmflags.txt:2`；`Tdef-1/namenode-markers.txt:9`；`Tdef-1/histo-end.txt:5,10,54`；S(17–19) | 已核对 |
| CA ×3（对照，64 文件） | 无 OOM，堆平在约 B + 32 MiB | 无 OOM；堆 81.0 MB，`XAttr` 2,050；160,000 次 `set:OK` | 0/3 | `CA-1/endpoint.txt:3`（OOM count 0）；`CA-1/histo-hold0.txt:27,54`；S(5–7) | 已核对 |
| CB ×3（对照，2,395 文件 + 删除） | 无 OOM；删后回到 B ± 30 MiB | 无 OOM；1,309.8 MB → 删后 43.6 MB | 0/3 | `CB-1/histo-hold0.txt:54`、`CB-1/histo-del0.txt:54`；`CB-*/endpoint.txt:3` | 已核对 |
| I1 ×3（`max.objects`=2,414） | 无 OOM，约 0.7 k₁ 起拒绝 create | 无 OOM；2,405 文件，2,595 次 create 被拒；victim `mkdirs` 40–41/653 | 0/3 | `I1-1/getconf.txt:4`；`I1-1/histo-end.txt:54`；S(11–13) | 已核对 |
| I2 ×1（补丁，diagnostic）/ I3 ×1（xattr 关） | 无 OOM | 无 OOM；I2 32,767 接受 / 127,233 拒绝；I3 160,000 全拒 | 0/1，0/1 | `I2-1/run.log:7`、`I3-1/run.log:7`；`I3-1/getconf.txt:1` | 已核对 |
| AQ ×1（配了对象上限和配额） | OOM，k 在 T-2G 带内；计数均 < 4 % | k = 3,433（dump 109,851）；`FilesTotal` 最大 3,448 | 1/1 OOM | `AQ-1/dump-analysis-java_pid430211.txt:19`；`AQ-1/getconf.txt:4`；`AQ-1/k-end.txt:2` | dump 已核对；`FilesTotal` 3,448 **未找到**（仓库内 15 s 抽样最大 2,501；`-count -q` 输出为 `count: Interrupted`） |
| AS ×1（快照） | 第 9–14 轮 OOM；第 5 轮后删除应释放 128.8 MiB | 第 11 轮 OOM；删除释放 0（855.7 → 855.7 MB） | 1/1 OOM | S(23) `histos` as-r5 / as-deleted | 已核对；删除释放的预测未中 |
| RS-E / RS-I ×1 | 第一次重启成功，第二次才失败 | 第一次重启即 OOM → `Failed to start namenode` → exit 1 | 各 1/1 | `RSE-1/namenode-first-ooms.txt:2-3,15,34`；`RSI-1/namenode-first-ooms.txt:5-8,42` | 已核对；比预测更早失败 |

堆 dump 原件（1.7–3.8 GB）已在节点上分析后删除（`LOGS/deleted-dumps.txt:1-11`），仓库里只有分析文本；完整 NameNode 日志、调用 CSV 和 1 s 采样在 pc82 的 `/mydata/jingsong-oom/C7/`，不可达，未核对。

## 4. 记录的判定

- 结论（`CASE:601-612`）：true positive，`verified-OOM · deployment`。推导走判定行 O1/O2：每个 T 运行的 k 都在预测带内，dump 显示值占 2 GiB 堆的 83.5 %（≥ 60 %）。
- V1（≥3 次重复）：T-2G 3/3、T-def 3/3。V2（对照不到终点）：CA 3/3、CB 3/3 无 OOM。V3（U 独立于 K 测量）：堆斜率 0.989–1.002 R、dump 计数。V4（干预消除终点）：I1 3/3 无 OOM；I2、I3 各 1 次作辅助。V5（首个错误 + 持有者）：每次运行的首条 OOM 及 2/4 GiB 的 dump；8–30 GiB 只有 GC 日志和结束直方图。V6（默认配置）：T arm 的 `getconf.txt`。V7（预算可接受）：2 GiB 到 JVM 默认 30.0 GiB。
- 没有 strict/lenient 两种判定，案例文件没有记录 "frozen vs corrected" 的分歧。Owner notes（`CASE:629-634`）记了一个接受项：首个 OOM 线程常是 Jetty（服务于 harness 采样器的 `/jmx` 请求），按 O2 接受；方向标签由 owner 2026-12-06 裁定保持 convergence · multiplicity。
- 没有被排除或重跑的运行（25 次全部计入）。smoke1（300 文件）声明为非正式运行。RS-E/RS-I 的续填和第二次重启未执行（`CASE:593-594`）。
- 案例自己列出的未中预测（`CASE:560-592`）：(a) NameNode 存活时探针应 ≥ 95 % 成功，实际任何运行都没有；(b) 重启 arm 在第一次重启就失败；(c) AS 的删除没有释放内存。

## 5. 复核时值得看的点

1. **堆与默认值**：对照和所有干预（CA、CB、I1–I3、AQ、AS、RS）只在 2 GiB 下跑，小于出厂默认；默认堆只有 3 次 T-def，没有对照或干预。30.0 GiB 是 JVM 按该节点 125.8 GiB 内存解析出的值，不是 Hadoop 写死的数（`CASE:313-314`、`:511`）。
2. **负载是否现实**：T-def 需要一个 16 线程客户端发约 149 万次 RPC、写 24.5 GB edits、6–7 分钟（`CASE:540`、`:620`）；案例自己标为 malicious（`CASE:12`）。HDFS-8900 的讨论把这类用法称为应用误用（`CASE:149`）。
3. **首个 OOM 线程**：9 次 T 运行里多数首条 OOM 在 Jetty，服务的是 harness 自己每 1 s 的 `/jmx` 采样（如 `LOGS/T2G-1/namenode-first-ooms.txt:2-3`）；设计把这归为 O2。没有跑不带采样器的 T 运行（`CASE:564-568`）。
4. **终态**：T4G-1、Tdef-1、Tdef-3 日志里有 `Bug in read selector!`（`LOGS/T4G-1/namenode-markers.txt:10`），设计 §2.1 说该路径 → `terminate(1)`（`CASE:242`），但这些运行记为"进程存活、RPC 死"；Tdef-2 记了 `Exiting with status 1` 却 4 分钟未退出（`CASE:541`）。"退出 4/9、存活 5/9" 的分法取决于怎么数这几次。
5. **AQ 的计数读数**：设计要求终点处用 `hdfs dfs -count -q` 读名字数和空间用量（`CASE:458`），实际该命令被中断（`LOGS/AQ-1/k-end.txt:2`）；"names ≈ 3,450"、"0 B" 是推算，`FilesTotal` 3,448 我在仓库摘录里没找到。
6. **修订的可验证性**：A1 自述时刻 17:40 晚于 R0 的实际运行（17:35–17:38）；`amendments.md` 与结果同一次提交入库，A1–A4 的"之前/之后"无法由 git 独立证明。另：k 有两种取法（dump 计数 3,416 与攻击端首个 OOM 回复 3,423 = k₁，`amendments.md:21-24`），两者都在带内；AQ 的斜率 0.989 R 略超出 R 的 ± 1 % 预测（`CASE:543`、`:413`）。

## 6. 复核记录
| 复核人 | 同意判定 / 不同意 / 存疑 | 理由 |
|---|---|---|
| Jingsong | | |
| 导师 | | |
