# A11 第 0 步：给 owner 确认的建议 / Step 0 proposals for the owner

**owner 2026-12-17：D1–D6 全部同意。** 已落实：D1、D2 写进 `default-heap.py` 的 `OWNER` 表（新类别 `no – by own bound (not run)`，宏 `DefNoOOMOwnBound`）；D6 的两处更正已改（B29 复查：它的 15,872 MiB 是堆，A17 的理由对它成立）；D3 的 C2（pc89）、C9（pc34）已开跑。D4、D5 按 §3 定稿。

*2026-12-17，AI 汇总。依据：10 个 A 批案例的纸面检查（`step0/paper-check/`，5 个新 agent，只读 pc89 上的 5.0.9 源码，
没跑任何东西）、5 个 check 行的核对（`step0/check/`，1 个新 agent）、A17 结果表（我自己核对）。agent 简报：
[`step0/BRIEF-paper-check.md`](step0/BRIEF-paper-check.md)。交接文件：[`HANDOFF-default-heap.md`](HANDOFF-default-heap.md) 第 0 步。*

**回复时按编号说"同意"或改哪条即可。**

| 编号 | 要你定的 | AI 建议 |
|---|---|---|
| D1 | §2 的 14 行 check 建议 | 全部按建议确认；其中 B9、C10、B11 改类别 |
| D2 | 纸面上挡得住、不跑的案例怎么记 | C1、S1、C8、R18 记"不 OOM（按案例自己的上界，未跑）"，归 NoOOM 类、单列标注（交接文件第 1 步已定的做法）；C5、B31 记"未测量" |
| D3 | A1 的运行顺序 | C2 → C9 → C7 → B27，出第一个 D-T 3/3 就停；C2（pc89）和 C9（pc34）**同时开跑**，多花至多约 2 节点小时，换截止日前的余量 |
| D4 | Cassandra combo 这一格 | 不跑，按 §3 的 (b)"没确认"写（S1 按自身上界挡住，S2 已在 8 GiB 存活） |
| D5 | Cassandra convergence 的两种措辞 | §3 的 (a)/(b)，定稿后再开跑 |
| D6 | 顺带发现的两处更正（§4） | C2 案例文件的一句错话改掉；A17 README 对 B9 的判断撤回，B29 同一行复查 |

## 1. A 批纸面检查 / Paper checks of batch A

可能性：1（很不可能）– 5（几乎确定）在冻结的 D-T 运行中到达堆或 direct OOM（不算只有 GC 停顿）。节点小时含搭建，D-T ×3 + D-C ×1。
**10 个案例都没有在 31,744 MiB 堆 / 15,872 MiB direct 下跑过**（各文件第 1 节有出处）。

| Case | 格子 | 结论 | 可能性 | 节点小时 | 决定性的上界或放大量 | 文件 |
|---|---|---|---|---|---|---|
| C2 | convergence | 要跑 | 5 | ≈ 2（一台） | direct 终点：积压响应 × ≈ 4.5 MB，服务器端无上限；要 ≈ 3,670 个积压响应（stage 2 的 4–5 倍，例如 64 × 80） | [C2](step0/paper-check/C2.md) |
| C9 | convergence | 要跑 | 4 | ≈ 2（一台） | sstable 数无上限、由攻击者造；N 从 2,000 放到 4,000、40 并发，与 3/3 的 T8 同倍数；预计 ≤ 60 s OOM | [C9](step0/paper-check/C9.md) |
| C7 | convergence | 要跑 | 4 | ≈ 4（一台放 4 个实例） | 表数无 guardrail、总量上限出厂为 0；T 从 106 放到 ≈ 815；超时要从 1,200 s 调高；未知：积压树能否撑 ≈ 20 分钟、x86 上 3:1 倾斜是否还在 | [C7](step0/paper-check/C7.md) |
| B27 | convergence | 要跑 | 4 | ≈ 12（1 台被测 + 2–3 台客户端） | 每连接 1 MiB 额度固定、不计入 heap/10、heap/40；连接数要按堆放大到 ≈ 54,250；主要风险是只有 GC 停顿 | [B27](step0/paper-check/B27.md) |
| C1 | convergence | 按自身上界不 OOM | 1 | 不跑 | 4 MiB / 128 MiB / 512 MiB 都是固定默认值（`Config.java:256-261`，我已核对）；8 个 peer 最多 ≈ 757 MiB；占满 15,872 MiB 要 ≈ 3,790 个加载中的 peer | [C1](step0/paper-check/C1.md) |
| C8 | convergence | 按自身上界不 OOM | 1 | 不跑 | SAI 构建全局上限 ≈ 1 GiB（yaml 设置，攻击者改不了）；各项合计 ≈ 29 % 堆；同一算法复现 1.5 GiB OOM / 2 GiB 存活的边界，只在 RAM ≤ 3 GiB 的机器上成立 | [C8](step0/paper-check/C8.md) |
| R18 | convergence | 按自身上界不 OOM | 1 | 不跑 | 占用在 JNA native malloc，不在堆也不在 direct；原来的终点都是 2,560 MiB 容器的 memcg kill；主机级 kill 要 ≈ 95 GiB native、≥ 3.2 TiB `Index.db`，磁盘只有 753 GiB | [R18](step0/paper-check/R18.md) |
| C5 | convergence | 案例自己的拓扑下不 OOM；放大要 ≈ 1,045 个节点同时宕机 | 4（放大后） | ≈ 6–8 | 每个宕机目标一个 ≤ 16 MiB 压缩缓冲；64 个宕机只占 ≈ 7 % direct；放大到 ≈ 1,045 个是一次远程机房级故障，不推荐 | [C5](step0/paper-check/C5.md) |
| S1 | combo | 按自身上界不 OOM | 1 | 不跑 | 每一块都有固定上限，合计 ≈ 2.1–2.6 GiB（13–17 % direct）；32 个 MutationStage 许可和 16 MiB `max_mutation_size` 挡住负载放大 | [S1](step0/paper-check/S1.md) |
| B31 | bypass（无凭据） | 时间上限内跑不到 | 1 | ≈ 215（到 OOM）；4 h 上限下预计只到 25 % 堆 | 每次握手对所有 peer 做 `Collections.min`，速率 ∝ 1/N；实测每 peer 14,149 B，要 ≈ 235 万个 peer，≈ 65 h；GC 停顿会先到 | [B31](step0/paper-check/B31.md) |

两点限制（写在各文件里）：C1 的 4 MiB 按连接计、不按 peer 计，伪造大量 peer 地址（B31 的模型）可以每条连接多拿一份，这是另一种
威胁模型，没查；pc34 有 251 GiB 内存，但 `cassandra-env.sh` 解析出的堆和 direct 上限相同（31,744 / 15,872 MiB），也能用。
另：R1-V（convergence）和 S2（combo）按交接文件不跑、直接归"不 OOM"，这次没有 agent 复核，依据要在运行前补一句（R1-V 的终点是容器
的 memcg kill，出厂没有容器；S2 在 8 GiB 已存活）。

## 2. check 行建议（D1） / Proposed categories for the rows marked "check"

范围：无凭据的 19 个、convergence 的 14 个、A 批里标 check 的行；其余 26 个 check 行以后再核对。

| 行 | 草稿 | 建议 | 把握 | 理由（出处在文件里） |
|---|---|---|---|---|
| Cassandra U2 | yes | **yes** | 高 | 31,744 MiB 堆 / 15,872 MiB direct 下 direct OOM，接着强制堆 OOM 和出厂 `kill -9`，3/3（AT1–3），另 AU1 1/1、3-b T-A-1 1/1。[文件](step0/check/cassandra-U2.md) |
| Cassandra B9 | no – survives | **mixed / conditional**（退一步：not run at default） | 中 | 草稿里的 15,872 MiB 是 direct 上限，不是堆（两次都是 4 GiB 堆，我已核对 `cal128` 一行）。出厂 direct 上限下：按 1,280 MiB direct 设计、没放大的 128 连接突发存活 1/1；半发帧变体（≈ 1,000 连接，3-b `HS-auto`）direct OOM 1/1。[文件](step0/check/cassandra-B9.md) |
| Cassandra C10 | mixed / conditional | **boundary below default** | 中高 | 31,744 MiB 下到 120 个读者都没 OOM（0/1），GC 停顿 ≤ 20 %，不是只有 GC 停顿；最大失败堆 8 GiB；案例自己写的是"边界，不是阴性"。注意：只有 1 次，且是一台主机上 3 个实例的替身拓扑。[文件](step0/check/cassandra-C10.md) |
| Cassandra B13 | yes | **yes**（确认） | 高 | A17 冻结结果：3/3 direct OOM；direct 上限在两种堆下都是 15,872 MiB。被标 check 是因为脚本把"A17 重跑"本身算作理由 |
| Cassandra B19 | no – survives | **no – survives**（确认） | 高 | A17 冻结结果 0/3（单帧最多 2³¹−3 B，只到 2 GiB 级）；旧文件写的 yes 是 15,872 MiB 堆下的 |
| Cassandra U18 | yes | **yes**（确认） | 高 | A17 冻结结果 3/3 堆 OOM，没有 VM-limit 行 |
| Cassandra B30 | yes | **yes**（确认） | 高 | 同上，3/3 |
| Cassandra C1、C2、C5、C9、S1 | not run at default | **not run at default**（确认，再按 D2 归类） | 高 | 纸面检查确认都没有在出厂预算下跑过；被标 check 只因为是 direct 终点 |
| Hadoop C5 | yes | **yes** | 高 | 30.0 GiB 下 xceiver 线程 "Java heap space" OOM 3/3（k = 1,277 / 1,297 / 1,278）；"service loss" 一词说的是 OOM 之后的 Full GC 抖动。[文件](step0/check/hadoop-C5.md) |
| HBase B11 | mixed / conditional | **yes**（3/3，带条件） | 读数高、类别中高 | 30.0 GiB 下 RegionServer OOM 并退出 3/3，前提是 memstore 和 block cache 先填到出厂容量；不填时同样的突发 0/1。案例标签 "Mixed" 说的是机制，不是 A11 类别。"无授权"只在 RS 堆 ≲ 5 GiB 或 memstore 阻塞时成立，30 GiB 下安全配置的最低级别是"建表者"（那条路没跑）。[文件](step0/check/hbase-B11.md) |

**都接受后无凭据 19 个的数**：OOM 15 → 16（+B11）、不 OOM 2 → 1（B19）、混合 1 → 1（B9 进、B11 出）、没跑 1（B31，按 D2 记"未测量"）。
**Cassandra convergence 10 个**：混合 1（C10，改为边界）；按自身上界不 OOM 4（C1、C8、R18；R1-V 已有读数）；要跑 4（C2、C9、C7、B27）；未测量 1（C5）。

## 3. 两格的措辞（D5；论文用英文，宏来自 `gen-numbers.py` 的 `Def*`）

Two cells of Finding 1 ("each mechanism appears at the shipped default heap in all three systems") are open:
Cassandra convergence and Cassandra combo. Each gets two wordings now; the runs only choose between them. The
mechanism claim (the limit does not bound the memory it names: measured *U* above the committed *C*, V3) does not
depend on the heap and is stated the same way in both. Numbers are macros (`Def*` from `gen-numbers.py`); X is the
largest heap at which the case is verified, read from the case files, not typed.

Background that both versions state once, in §3 or §4.5: Cassandra's shipped heap is min(½ RAM, 31,744 MiB) and its
direct-memory limit half of that; Hadoop's and HBase's is ¼ RAM. A defect verified at heap *h* therefore fails as
shipped on every machine whose shipped heap is at most *h* (RAM ≤ 2*h* for Cassandra, ≤ 4*h* for Hadoop and HBase).

### Cassandra convergence

**(a) confirmed** (at least one Cassandra convergence case reaches an OOM at 31,744 MiB, D-T 3/3):

> Convergence exhausts memory at the shipped default heap of a 125 GiB machine in all three systems
> (\HadoopDefOOMMechConv{} Hadoop, \HBaseDefOOMMechConv{} HBase and \CassDefOOMMechConv{} Cassandra defects).

**(b) not confirmed** (no Cassandra convergence case reaches an OOM at 31,744 MiB, or none could be run by the cut-off):

> Convergence exhausts memory at the shipped default heap of a 125 GiB machine in Hadoop and HBase
> (\HadoopDefOOMMechConv{} and \HBaseDefOOMMechConv{} defects). In Cassandra, whose shipped heap grows with the
> machine up to 31,744 MiB, the \CassMechConv{} convergence defects over-commit memory as measured at every heap we
> ran, and exhaust it as shipped on machines with up to X GiB of RAM; [none of the N we ran at 31,744 MiB reached an
> OOM | they were not run at 31,744 MiB].

Main answer unchanged in (b): the limits exist and fail in all three systems; what (b) qualifies is the severity
(at which machine size a Cassandra node dies as shipped), not the mechanism.

### Cassandra combo

**(a) confirmed** (S1 reaches a direct-memory OOM at 15,872 MiB direct, D-T 3/3):

> Combinations exhaust memory at the shipped default heap in all three systems.

**(b) not confirmed** (expected: S1 survives at 832–2048 MiB direct already; S2 survives at 8 GiB):

> In Hadoop and HBase a combination exhausts memory at the shipped default heap (\HadoopDefOOMMechCombo{} and
> \HBaseDefOOMMechCombo{} defects); Cassandra's two combinations need a heap or direct limit of at most X GiB
> (machines with up to 2X GiB of RAM).

If (b) holds for both cells, Finding 1 says "in all three systems the shipped limits fail to bound memory, in both
ways" (mechanism, true as measured) and Finding 5 carries the severity split by system and machine size.

## 4. 顺带发现的更正（D6） / Corrections found on the way

- **C2 案例文件**（`experiments/OOM-exp/cassandra/cases/convergence/coordinator_read_size_fail_threshold-concurrent-reads/coordinator_read_size_fail_threshold--concurrent-reads.md:31`，另见 `:110`、`:216-217` 和 3-b 文件 `:35`）
  说 7,936 MiB 是"`cassandra-env.sh` 能解析出的最大 direct 上限"，并说"每种预算都跑过"。这只在 CMS 下成立；出厂用 G1，
  `cassandra-env.sh:52-62` 解析出堆 31,744 MiB、direct 15,872 MiB（我已核对），是它测过的最大值的两倍。建议改成"最大测到 7,936 MiB direct"。
- **A17 README 第 30 行**说 B9、B29"在 15,872 MiB 存活，大堆不会更快 OOM，不重跑"。B9 的 15,872 MiB 是 direct 上限、堆是 4 GiB，而且漏了 `HS-auto`
  的 direct OOM（见 §2）。建议在 README 这一行加注撤回 B9 的理由；B29 是同一行，没有复核，要再查。

## 5. owner 确认之后 AI 做的事

1. 确认的类别写进 `default-heap.py`（新表：owner 确认的行，不再标 check），重新生成草稿和宏；`DefCheck` 随之下降。
2. 按 D3 给 C2、C9 各派一个没参与过它们 stage 2 的新 agent 写 `DESIGN.md`，冻结后在 pc89 / pc34 运行（做法同 A17）。
3. D6 的两处更正单独提交。
