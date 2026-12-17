# A11 默认堆列：第二轮建议（其余 26 个 check 行、R1-V、S2、R21）/ Round 2 proposals for the owner

*2026-12-17，AI 汇总。依据：3 个新 agent 读了 15 个 check 行的案例文件，又给 R1-V、S2 做了纸面检查（证据在
[`step0/round2/`](step0/round2/)，都没跑、没改仓库）；另外 11 行我自己核对了（A17 冻结结果、VM-limit 裁定、手工覆盖）。
第一轮见 [`check-proposals.md`](check-proposals.md)。*

**owner 2026-12-17：E1–E6 全部同意，已落实**（`default-heap.py` 的 `OWNER` 表；E3、E6 的更正加在各文件末尾，不动原行号）。check 行 0，默认堆列不再是草稿；数与 §3 的模拟一致。

| 编号 | 要你定的 | AI 建议 |
|---|---|---|
| E1 | §1 的 26 行类别 | 全部按建议确认 |
| E2 | R21：唯一的失败运行在 15,872 MiB 堆（出厂堆的一半），草稿却算作出厂堆下 OOM | 改为"没跑"，证据写"15,872 MiB 下 3/3 OOM（内存 ≤ 31 GiB 的机器上的出厂堆）"；不补跑 |
| E3 | B29：我在 D6 时说 A17 不重跑的理由对它成立，这是错的 | 改为"没跑"，A17 README 那句话也对 B29 撤回 |
| E4 | R1-V 归"按自身上界不 OOM"；另外要判断它是否满足 V6 | 归"按自身上界不 OOM"；V6 问题见 §2 |
| E5 | S2：原来"8 GiB 已存活、不跑"的依据不成立 | 记"没跑"；不补跑（约 24 节点小时，更可能只有 GC 停顿；combo 一格已按"没确认"写） |
| E6 | 五个案例文件里沿用 CMS 的数（15,872 MiB 堆 / 7,936 MiB direct） | 和 D6 一样加带日期的更正：U12、B29、B20、B21、U13 |

## 1. 26 行（E1）

把握：高 / 中高 / 中。"退一步"是 owner 不接受建议时的备选。

| 行 | 草稿 | 建议 | 把握 | 理由（出处在文件里） |
|---|---|---|---|---|
| Cassandra U3 | mixed / conditional | **not run at default** | 高 | 唯一一次 31,744 MiB 运行无效（JVM 一启动就被杀，客户端没跑；草稿的"在 31,744 MiB 跑过"出自这一次）；15,872 MiB 是手设的堆，0/3 OOM、只有 GC 停顿，但负载随堆放大，180 s 窗口截断了运行。[文件](step0/round2/cassandra-U3.md) |
| Cassandra R7 | not run at default | **no – by own bound (not run)** | 高 | 32 个写线程（`concurrent_writes`）× 2 份 16 MiB mutation 加各池 ≈ 1,210 MiB，算上临时拷贝 ≤ 1,722 MiB，≈ 11 % 出厂 direct，都不随堆放大；2 GiB 堆 / 出厂 direct 下 60 s 试跑存活，峰值 1,292 MiB。[文件](step0/round2/cassandra-R7.md) |
| Cassandra R13 | not run at default | **not run at default**（确认） | 高 | 只跑到 16 GiB 堆（OOM 1/3、GC 停顿 2/3，300 s）；准入请求数按 heap/10 增长，出厂堆需要更大的负载，没跑过；草稿找到的 "31,744" 是"节点会解析成"的一句话。[文件](step0/round2/cassandra-R13.md) |
| Cassandra U7 | not run at default | **not run at default**（确认） | 高 | 31,744 MiB 一步被设计自己的时间规则跳过；8、16 GiB 在 10 / 25 分钟上限内只有 GC 停顿（是时间上限，不是上界）；最大失败堆 4 GiB 3/3。[文件](step0/round2/cassandra-U7.md) |
| Cassandra U10 | no – survives | **boundary below default** | 中高 | 31,744 MiB 堆 / 15,872 MiB direct 下到 48 个并发查询都没 OOM（0/1，STW ≤ 6 %）；最大失败堆 16 GiB 3/3；挡住它的是 5 s 读超时（与硬件有关），只跑 1 次，和 C10 同一形状。[文件](step0/round2/cassandra-U10.md) |
| Cassandra B16 | yes | **yes**（确认） | 高 | 31,744 MiB 堆下 6 个并发读 3/3 堆 OOM（ms0611，aarch64，62 GiB 内存，它自己解析出的堆也是 31,744 MiB）。[文件](step0/round2/cassandra-B16.md) |
| Cassandra U12 | not run at default | **no – by own bound (not run)**（退一步：not run） | 中 | 单线程的临时缓冲受 Java 数组上限所限 ≤ ≈ 3,688 MiB，一个数据目录下 2 个压缩线程，合计 ≤ 7.4 GiB，≈ 47 % 出厂 direct；flush、streaming、建索引这几个调用点没跑，多数据目录不在此上界内。[文件](step0/round2/cassandra-U12.md) |
| Cassandra B29 | no – survives | **not run at default**（退一步：no – survives，加"只在 15,872 MiB"标签） | 中 | 15,872 MiB 是堆（低于出厂），只跑 1 次；负载随堆放大（Q 8 → 64），每次固定 96 个查询，5 s 读截止是时间上界，存活推不到 31,744 MiB（见 E3）。[文件](step0/round2/cassandra-B29.md) |
| Cassandra B21 | mixed / conditional | **boundary below default**（保留"15,872 MiB only"标签；退一步：no – survives） | 中高 | 2、4 GiB OOM，8 GiB 和 15,872 MiB 堆下不 OOM；32 个 ReadStage 线程加 10 s 超时把占用限在 ≈ 11 GiB，与堆无关；行大小由攻击者选，8 GiB 以上没试更大的行。[文件](step0/round2/cassandra-B21.md) |
| Cassandra B20 | not run at default | **not run at default**（确认） | 高 | 最大只跑到 5 GiB 堆；草稿的 15,872 MiB 是"会解析成"的一句话；占用随分区增长（最多 10,000 行 × 16 MiB），没有自身上界。[文件](step0/round2/cassandra-B20.md) |
| Cassandra U13 | mixed / conditional | **no – by own bound (not run)**（退一步：no – survives，加标签） | 中高 | 两个 15,872 MiB 读数都是堆；那次 OOM 用的是手设的 2 GiB direct；15,872 / 7,936 MiB 下存活（峰值 0.3 上限）；每个 trie 2 GiB 上限 × 2 个 flush 线程，任何堆下都约 4 GiB（≈ 26 % 出厂 direct，agent 对照了源码）；只在一个数据目录、默认 2 个 flush 线程时成立。[文件](step0/round2/cassandra-U13.md) |
| Cassandra R20、B23、U17 | no – service loss only | **no – service loss only**（确认） | 高 | A17 冻结结果（U17 是你 2026-12-10 的裁定） |
| Cassandra R22、U15、B25 | yes | **yes**（确认） | 高 | A17 冻结结果，3/3 |
| Cassandra R21 | yes | **not run at default**（E2） | 高 | 手工覆盖引用的是 R16 在 15,872 MiB 堆下的 3/3；31,744 MiB 没跑；A17 的教训是小堆结果不能外推（10 个里 6 个仍 OOM） |
| Cassandra B26 | mixed / conditional | **mixed / conditional**（确认） | 高 | 手工覆盖：全表 60 s 会话在 15,872 和 31,744 MiB 下都 OOM；单表 10 s 会话在 4、8 GiB 存活 |
| Hadoop U6 | yes | **yes**（2/2，第三次没跑，修订 A4） | 高 | 30.0 GiB 下两次都是 NameNode `GC overhead limit exceeded`；"service loss" 一词说的是 OOM 前后的 GC 抖动。[文件](step0/round2/hadoop-U6.md) |
| Hadoop B33 | mixed / conditional | **mixed / conditional**（2/3 OOM + 1/3 只有 GC 停顿；另一选择：yes 2/3） | 读数高、类别中 | 三次负载相同（137 个应用）；1、2 次 OOM 退出，第 3 次在 45 分钟上限内一直 Full GC、没有 OOM；A17/A11 的冻结规则把 1–2/3 记为混合。[文件](step0/round2/hadoop-B33.md) |
| Hadoop U3、U34 | no – process lost (VM limit) | **确认** | 高 | 你 2026-12-10 的 VM-limit 裁定（`vm-limit-cases.md`） |
| Hadoop B13 | not run at default | **not run at default**（确认） | 高 | 手工覆盖：尾部运行因 8 h 上限放弃；交接文件第 4 步也列为不跑 |
| HBase B4 | mixed / conditional | **mixed / conditional**（确认） | 中高 | RegionServer 6 次都没 OOM（GC 停顿后 ZooKeeper 过期退出）；HMaster 1/3 `Java heap space`，但在它自己的 ZooKeeper 过期退出之后 ≈ 228 s；只看 RegionServer 就是"只有 GC 停顿"。[文件](step0/round2/hbase-B4.md) |
| HBase B9 | no – service loss only | **no – service loss only**（确认） | 高 | 30.0 GiB 下 3/3 在 1,200 s 内没 OOM，≥ 96.9 % 时间在 GC，ZooKeeper 过期退出；证据里补上 4 GiB 的堆边界；更大的 D-2BIG 组没跑。[文件](step0/round2/hbase-B9.md) |

## 2. R1-V 和 S2（E4、E5）

- **R1-V：按自身上界不 OOM。** `memtable_offheap_space` = heap/4 = 7,936 MiB，是硬上限（写线程到上限阻塞）；`file_cache_size` = min(512, heap/4) = 512 MiB；
  原来的终点是容器的 memcg kill（容器只有堆的约两倍）。在 125 GiB 主机上合计最多 ≈ 52 % 内存（其中 4 GiB 的 JVM 基础开销是估的；小堆下实测 300–370 MiB）。
  2 GiB 的存活能推过去：两个池都是堆的固定比例，加大或延长负载撑不大。[文件](step0/round2/paper-check/R1-V.md)
  **要你看的 V6 问题：** 出厂设置下这两个池都没打开（`memtable_allocation_type: heap_buffers`、`file_cache_enabled: false`，`cassandra.yaml:825, 742`），
  所以这个案例必须改这两项才能触发。它们是开关，不是容量设置；如果你认为这违反"每个容量设置都在出厂默认"，R1-V 的真阳性判定本身要复查（不只是 A11 这一列）。
- **S2：记"没跑"。** 8 GiB 的存活只跑 1 次，负载是固定的 90 s 突发，案例自己写着"没试更长的突发"（B23 的形状）；`MutationStage` 的积压没有不随堆放大的上限，
  超时的本地写会作为 hint 回到同一个队列。要跑需 ≥ 55 分钟的突发、3 台节点（≈ 24 节点小时），可能性 2，更可能只有 GC 停顿。[文件](step0/round2/paper-check/S2.md)

## 3. 都接受后的数（模拟算出，未写入）

| | 现在 | 接受后 |
|---|---|---|
| 全部 85：OOM / 不 OOM / 混合 / 没跑 | 31 / 13 / 12 / 29 | **30 / 15 / 11 / 29**（其中按自身上界不 OOM 8） |
| check 行 | 26 | **0** |
| 无凭据 19：OOM / 不 OOM / 混合 / 没跑 | 16 / 1 / 1 / 1 | 16 / 1 / 1 / 1（不变） |
| Cassandra convergence 10：OOM / 不 OOM / 混合 / 没跑 | 2 / 3 / 1 / 4 | 2 / 4 / 1 / 3（R1-V） |
| Cassandra combo 2 | 0 / 1 / 0 / 1 | 不变 |

## 4. 更正（E3、E6）

- **E3**：A17 README 第 30 行下我在 D6 时加的注"B29 … the reason still holds"，改为对 B29 也撤回（理由见 §1 B29）。这是我只看 index 行就下的结论，读案例文件后不成立。
- **E6**：U12（`:389-391`）、B29（案例 `:342`、3-b `:47`）、B20、B21、U13 的案例文件把 CMS 分支的 15,872 MiB 堆 / 7,936 MiB direct 写成"`cassandra-env.sh` 解析出的值"；
  出厂 G1 下是 31,744 / 15,872 MiB。和 D6 一样加带日期的更正，结果不变（B21 自己的修订 A1 已更正过）。
- 草稿的两处提取错误（U3 的"在 31,744 MiB 跑过"、U10 漏掉边界）随 E1 写进 `OWNER` 表后消失。
