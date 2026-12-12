# V4 复核：每个真阳性的干预组做了什么 / V4 audit: the intervention arm of every true positive

*2026-12-12。服务于 O10（论文 §1、§3、§8 里"干预移除故障"这句话到底对多少个案例成立）。*
*2026-12-12. For O10: how many true positives the sentence "an intervention removes the failure" holds for.*

## 为什么做 / Why

验证协议的 V4 写的是"因果干预在至少三次运行中移除终点，或说明为何没有可行的干预"。论文初稿因此写了 "where one is
feasible"，但当时没人数过有多少真阳性走的是后一条。`paper/fix-patterns/raw.jsonl` 的 `arms` 字段对这个问题不可靠
（有干预的案例也常为空），所以直接读案例文件。

## 做法 / Method

1. **总体**：`paper/results.py` 计入的全部 phase-2 真阳性，85 个（Cassandra 55、Hadoop 19、HBase 11；`_INDEX.md` 于 `2af5f745e`）。
2. **读**：五个独立的新 agent 各读一批案例文件（每批 17 个），对每个案例回答同一组问题：真阳性所依据的那个条件下，
   V4 用的是哪一组干预、是什么类型、几次运行、几次仍到达终点；并给出案例文件里的一行原文和行号作为依据。
   agent 只写仓库外的文件；本目录的文件由主会话合并写入。
3. **机器核对**：[`check.py`](check.py) 核对两件事：每个真阳性恰有一行（按案例文件路径匹配）；每行的引文确实在所
   引的行（±4 行）。`python3 paper/v4-interventions/check.py`，当前 85 行、0 个问题。
4. **没做的**：没有人工抽查；`v4`、`kind` 和 `note` 是 agent 读出来的判断，引文只证明那一行存在，不证明判断正确。
   三个 `partial` 案例的原文主会话逐个读过（见下）。**这是 AI 读的结果，论文引用前需要 owner 过目三个 partial。**

## 字段 / Fields of [`v4.jsonl`](v4.jsonl)

一行一个案例。`system`、`case`、`mech`（机制类别）；`v4`：`yes`（干预组至少三次运行、无一次到达终点）、`partial`
（跑了干预，但没有完全达到这个标准，见 `note`）；`kind`：`config`（未改动的构建上改一项设置）、`patch`（诊断构建）、
`client`（改客户端请求或标志）、`dose`（同一请求减小剂量）、`other`（改输入数据或模式）；`runs`：到达终点的次数/运行
次数；`what`：干预内容；`evidence`：案例文件路径和行号；`quote`：该行原文；`note`：限定条件。

## 结果 / Result

| 系统 | 真阳性 | yes | partial | 没有干预 |
|---|---|---|---|---|
| Cassandra | 55 | 53 | 2 | 0 |
| Hadoop | 19 | 19 | 0 | 0 |
| HBase | 11 | 10 | 1 | 0 |
| 合计 | 85 | 82 | 3 | 0 |

类型：patch 43、config 30、client 8、other 3、dose 1。**没有一个真阳性走的是"没有可行干预"那一条。**
数字由 `paper/draft/gen-numbers.py` 从 `v4.jsonl` 生成（`\AllVFourYes`、`\AllVFourPartial`；新增的真阳性没有复核行时计入
`\AllVFourUnread` 并给出警告）。

三个 partial：

- **Cassandra B21**：预先写定的干预（读大小阈值）仍 3/3 OOM；案例用剂量组 IL（LIMIT 250）0/3 来满足 V4，并注明请
  owner 确认；owner 若不接受 IL，判定改为 retry。**待 owner 裁定。**
- **Cassandra R7**：ONHEAP 干预移除了 direct buffer 终点（0/3），但其中 2/3 随后死于堆 OOM（案例预先声明的"终点
  转移"）；可选的 `concurrent_writes: 8` 组 0/3 失败。
- **HBase B9**：设计的干预只有 3/6 存活；V4 是靠 owner 对"去掉渲染"的诊断对照组的裁定接受的。

另外值得写进论文的限定：一些 `yes` 的干预是靠**拒绝负载**来移除 OOM 的（例如 Cassandra U4、U10、B16 的读阈值拒绝了
全部读；U2、U14 和 Hadoop C5、C7 拒绝了超过上限的合法请求），它们证明了因果关系，但不是修复。按 `note` 字段可查。

## 更新 / Keeping it current

新的真阳性（例如 wave 2）进入 `_INDEX.md` 后，`check.py` 会报"没有复核行"；按上面第 2 步读该案例、追加一行即可。
判定从真阳性改掉的案例，其行留着不影响计数（`gen-numbers.py` 只数当前的真阳性），`check.py` 会提示。
