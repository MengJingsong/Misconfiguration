# O7 抽查：两位作者人工复核 10 个真阳性 / Spot audit of 10 true positives by two authors

*2026-12-12 起。TODO 项 O7（整改项 7，回应 W6"作者兼裁定者"）。*
*Started 2026-12-12. TODO item O7 (remediation item 7, answers W6 "author as judge").*

## 做法 / Method

1. **总体**：`paper/results.py` 计入的全部 phase-2 真阳性（`experiments/OOM-exp/<system>/cases/_INDEX.md` 中 verdict 为 true positive 的行）。
2. **抽样**：[`draw.py`](draw.py)。10 个名额按各系统真阳性数的比例分配（最大余数法），系统内按固定种子做简单随机抽样；种子在第一次抽样前写定，之后不改，也不重抽。`python3 paper/spot-audit/draw.py` 随时重现下表。
3. **复核单**：每个案例一页，在 [`sheets/`](sheets/)。每份由一个独立的新 agent 按 [`sheet-brief.md`](sheet-brief.md) 写成：只陈述案例文件和日志里有什么（带文件和行号），把关键读数与仓库里的日志摘录逐个核对，用 git 查冻结设计与读数的先后；**不给出自己的判定**。
4. **复核**：Jingsong 和导师各自读复核单（需要时打开原文件），在每份第 6 节和下表填"同意 / 不同意 / 存疑"及理由。论文报告"两位作者独立复核 N 个，一致率 X"，并如实写出不同意和存疑的案例。

复核单是 AI 写的摘要，不是证据本身；有疑问以案例文件和日志为准。节点上的原始运行数据（`/mydata/...`）不在仓库里，复核单只核对了仓库内的日志摘录，这一点每份都写明了。

## 抽中的案例和复核结果 / The draw and the audit record

总体 85（Cassandra 55、Hadoop 19、HBase 11，`_INDEX.md` 于 `ef02dfdc1`）；抽 10（7、2、1）；种子 `O7 spot audit 2026-12-12`。

| # | 系统 | Case | 机制类别 | 复核单 | Jingsong | 导师 | 备注 |
|---|---|---|---|---|---|---|---|
| 1 | Cassandra | B15 | bypass | [sheet](sheets/01-cassandra-B15.md) | | | |
| 2 | Cassandra | B23 | bypass | [sheet](sheets/02-cassandra-B23.md) | | | |
| 3 | Cassandra | B25 | bypass | [sheet](sheets/03-cassandra-B25.md) | | | |
| 4 | Cassandra | C5 | convergence | [sheet](sheets/04-cassandra-C5.md) | | | |
| 5 | Cassandra | R20 | unprotected accumulation | [sheet](sheets/05-cassandra-R20.md) | | | |
| 6 | Cassandra | U8 | unprotected accumulation | [sheet](sheets/06-cassandra-U8.md) | | | |
| 7 | Cassandra | U9 | unprotected accumulation | [sheet](sheets/07-cassandra-U9.md) | | | |
| 8 | Hadoop | C7 | convergence | [sheet](sheets/08-hadoop-C7.md) | | | |
| 9 | Hadoop | U31 | unprotected accumulation | [sheet](sheets/09-hadoop-U31.md) | | | |
| 10 | HBase | B6 | bypass | [sheet](sheets/10-hbase-B6.md) | | | |

## 准备复核单时发现的跨案例问题 / Cross-case observations from preparing the sheets

这些是事实陈述，不是判定；怎么处理由 owner 定。细节和行号在各复核单第 2、5 节。

1. **"先冻结、后读数"能否由 git 证明。**
   - 能证明（设计的提交早于第一次计数运行，冻结哈希至今未变）：B25、C7、U31、B6（B6 的冻结提交比第一次校准运行晚约 3 分钟，早于所有测试、对照和干预运行）。
   - 不能证明（设计和结果在同一个提交里入库；冻结哈希自首次提交后未变，但先后只有文件自述的时间）：B15、B23、C5、R20、U8、U9。其中 B15、C5、R20、U8、U9 文件里自述的 stage 1 时间段与 stage 2 的第一次运行重叠。
2. **OOM 是否在出厂默认堆下成立。**
   - 在默认堆下实测 OOM：C7、U31、B6（JVM 默认 30 GiB，各 3/3）。
   - 在出厂默认堆（31,744 MiB）下补跑过、**没有 OOM、只有 GC 服务中断**：B23、R20（`experiments/OOM-exp/cassandra/default-heap/README.md`）。两者的案例文件和索引行没有提这次补跑，B23 仍把 15,872 MiB 称为默认堆。
   - 只在手工设定的较小堆下测过：B15（重放方 1 GiB，1,536 MiB 即可启动）、C5（堆 2 GiB、direct 896 MiB）、U8（最大 16 GiB）、U9（最大 8 GiB）、B25（最大 15,872 MiB）。
3. **读数之后改动判定或有效性规则的案例**：B15（放宽有效性门 G2，补跑 T1r）、U8（改 B 组停止规则，排除 4 次运行；2 GiB 各组不受影响）、U9（改端点行的量法）、C7（停止规则的读法）、U31（对照组停顿比例的读法）。
4. **预测的方向中了、数值或机制细节没中**：B15（堆在上限生效之前就耗尽）、C5（OOM 发生在写入结束后 16–21 s，不在预测的写入窗口内；有效运行规则要求每次写都确认，而每次运行有 1–4 次超时）、U8、U9、B23、B25、C7、U31、B6。
5. **记录不一致（不影响判定，需要更正）**：案例文件 §1 的 JIRA 结论仍是 `new` 而索引 3-a 标签已改（B15、B23、U9、B6）；B15 的索引行和案例文件仍写 "proposed / pending"。
