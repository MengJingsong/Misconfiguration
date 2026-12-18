# 第一批上报名单（建议稿，待 owner 在 O2 确认）/ First-wave reports (proposal, for O2)

*整理于 2026-12-12，依据 [`README.md`](README.md) 末节 "Proposed first wave after both batches" 和各草稿正文。*
*本文件只是索引和简介；报告正文以各草稿 `---` 之后的部分为准。**尚未发出任何一份。***

> ## ⚠️ 待和导师决定：公开 JIRA 要求真名，与双盲冲突（2026-12-12）
>
> - **事实（2026-12-12 读 ASF 页面）：** ASF JIRA 已关闭自助注册（2022-11 起），须在
>   `https://selfserve.apache.org/jira-account.html` 申请，由所选项目的 PMC 审批，**未写审批时长**。表单要求
>   "Your real (public) name … This is your actual name, as it will appear on Jira tickets you submit"，并写明
>   "The ASF therefore does not permit submitting anonymous Jira tickets"。项目看得到用户名、公开名字和理由，看不到邮箱。
> - **冲突：** O1（2026-12-10）定的是"用不含真名的账号发公开 JIRA"。在真名栏填化名可能被拒，也违反 ASF 规则，
>   一旦被发现会损害报告的可信度（W3 的证据）。
> - **选项：** (a) 用真名注册，论文在双盲期间只写"上报 N 个、M 个确认"，不写 issue 编号和链接（是否符合 ATC '27
>   双盲规定需查 CFP 或问 PC chairs，未核实）；(b) 公开 JIRA 推迟到投稿后（双盲无碍，但截稿前收不到这 7 份的回复）。
> - **不受影响：** security@ 的 5 份不需要 JIRA 账号，可照计划先发（署名化名 JasonM）。
> - **2026-12-17 owner 决定：** security@ 从 owner 自己的学校邮箱发，署真名；先发 S1–S3（C1、B13、U2），纯文本版在 [`outbox/`](outbox/README.md)。
> - **建议：** 这几天和导师定；若用真名，立即申请账号（项目先选 HBASE），以免审批拖到假期。定了之后再看
>   security@ 邮件署名是否要与 JIRA 一致。

- 上报标准（[`../README.md`](../README.md) §0）：只报"在真实规格机器上用出厂默认配置能复现"的 case。
- 渠道（O1，2026-12-10）：无凭证、开安全设置后仍成立的走 security@ 私下报告，其余按 OOM 问题发公开 JIRA。
- 测试版本：Cassandra 5.0.9、Hadoop 3.4.2、HBase 2.6.7，所有容量设置都是出厂默认值。

## 总表

| # | 草稿 | 系统 | 渠道 | 谁能触发 | 与已有 issue 的关系 | 出厂默认堆下 |
|---|---|---|---|---|---|---|
| S1 | [`cassandra-B13.md`](cassandra-B13.md) | Cassandra | security@apache.org | 无凭证（认证前） | CASSANDRA-11082（open，但描述为已认证的慢读者问题） | 直接内存 OOM，节点被 kill |
| S2 | [`cassandra-U2.md`](cassandra-U2.md)（含 B9） | Cassandra | security@apache.org | 无凭证（认证前） | CASSANDRA-21755/21756 已修但未发布、未回移到 4.0/4.1 | 节点被 kill 4/4 |
| S3 | [`hadoop-C1.md`](hadoop-C1.md) | Hadoop | security@hadoop.apache.org | 无凭证，Kerberos 下也成立 | HADOOP-9441（open）；HADOOP-9676 只限单帧 | OOM 3/3（Kerberos 下 2 GiB 和出厂堆都跑过） |
| S4 | [`hadoop-B32.md`](hadoop-B32.md) | Hadoop | security@hadoop.apache.org | 无凭证，Kerberos + SASL 下也成立 | HDFS-10312 只限 block 列表（修复不完整） | OOM 3/3（Kerberos 下 2 GiB 和出厂堆都跑过） |
| S5 | [`hbase-U12.md`](hbase-U12.md)（owner 已定发；范围风险待与导师复核） | HBase | security@apache.org | 无凭证，Kerberos 集群 | HBASE-15212 的上限被 HBASE-27185（2.6.0）撤掉，属回归 | 直接内存耗尽、服务受损；RS 被 kill 需堆 ≤ 3 GiB |
| P1 | [`hbase-B1.md`](hbase-B1.md) | HBase | 公开 JIRA HBASE | 对一列有写权限的用户 | new | OOM，RS 被 kill 3/3 |
| P2 | [`hbase-B3.md`](hbase-B3.md) | HBase | 公开 JIRA HBASE | 任何能建 RPC 连接的客户端 | new | OOM 3/3（8 个连接即可） |
| P3 | [`hadoop-C5.md`](hadoop-C5.md) | Hadoop | 公开 JIRA HDFS | 普通写客户端 | new | OOM 3/3 |
| P4 | [`hadoop-U4.md`](hadoop-U4.md) | Hadoop | 公开 JIRA HDFS | 拥有一个目录的普通用户 | new（relates to HDFS-7454、HDFS-4236） | OOM 3/3 |
| P5 | [`hadoop-S1.md`](hadoop-S1.md)（含 B30） | Hadoop | 公开 JIRA HDFS | 普通用户 | HDFS-5788 修复不完整 | OOM 3/3 |
| P6 | [`hadoop-U31.md`](hadoop-U31.md) | Hadoop | 公开 JIRA HADOOP | 任意用户名 | HADOOP-8986 的回归（由 HDFS-13665 引入） | OOM 3/3 |
| P7 | [`cassandra-B16.md`](cassandra-B16.md) | Cassandra | 公开 JIRA CASSANDRA | 对一张表有 MODIFY + SELECT 的角色 | new | OOM 3/3（31,744 MiB） |

"出厂默认堆"：Cassandra 为 min(½ RAM, 31,744 MiB)；Hadoop、HBase 为 JVM 默认的 ¼ RAM，在 125 GiB 节点上约 30 GiB。

## 私下报告（security@）

**S1. Cassandra B13：协议 v5 下不读 socket 的客户端撑爆直接内存**
v5 协议的每个响应帧都立刻写进 Netty 的发送缓冲区，没有任何代码检查 `Channel.isWritable()`。客户端只发请求、从不读 socket，响应帧就一直堆着；`networking_cache_size`（128 MiB）用完后改用不计入任何上限的直接内存，最后 `OutOfMemoryError: Direct buffer memory`，节点被出厂的 `kill -9` 结束。不需要登录：服务器对未认证连接上的每个 QUERY 也回一个错误帧，这些错误帧同样被堆积。开着 `PasswordAuthenticator` 也成立，所以没有补在公开的 CASSANDRA-11082 下面，而是私下报告。附件：`attachments/cassandra-B13/`。

**S2. Cassandra U2（附 B9）：认证前停在半帧的连接耗尽 Netty 直接内存**
无账号的客户端打开大量连接，每个连接发一个声明约 16 MiB 的 v4 帧头，再发除最后一字节外的全部内容，之后不发 `STARTUP`。每个连接因此占住 16 MiB 池化直接内存，Cassandra 的计数器都不计这部分；默认没有连接数上限和空闲超时，最终节点被 kill。CASSANDRA-21755/21756 已经修了，但不在任何已发布版本里，也没有回移到 4.0/4.1。这份报告请求把修复作为安全修复发布并回移。B9（v4 请求帧在 in-flight 检查之前就留在直接内存里）是同一线程里附带的另一条路径。附件：`attachments/cassandra-B9-U2/`。

**S3. Hadoop C1：NameNode IPC 按客户端声明的帧长分配缓冲**
IPC Reader 一收到 4 字节长度，就按客户端声明的长度分配堆数组，此时还没有经过 SASL 或用户检查。`ipc.maximum.data.length`（128 MiB）只限单帧，不限各连接的总和，默认也不限连接数。客户端每个连接只发 11 字节，就能占住 128 MiB 堆；堆满后 Reader 线程的 OOM 让 NameNode 直接退出（`ExitUtil.terminate`）。开 Kerberos 时同样成立。Kerberos 下出厂堆（30 GiB）也实测：201–206 个连接后 NameNode 退出（3/3），与 simple 认证相同。附件：`attachments/hadoop-C1/`。

**S4. Hadoop B32：DataNode 数据传输端口上不完整的 op 头被整个保留**
每个 DataTransferProtocol 操作，以及 SASL 握手的第一条消息，都用 `vintPrefixed` 读一个 varint 长度，长度没有上限；Hadoop 打包的 protobuf 3.25.5 默认允许 2³¹−1 字节。对端声明一个约 2 GiB 的字段，然后慢慢发、永远不发完，DataNode 就把已收到的字节全部留在堆里，内存按约 1:1 随发送量增长，直到 OOM。解析发生在任何认证之前，所以开 Kerberos、SASL 数据传输保护和 block token 时也成立。HDFS-10312 只给 block 列表加了上限。Kerberos 下出厂堆也实测：186–196 个连接后 SASL 第一步 OOM（3 次可读运行 3/3），DataNode 丢失 block pool。附件：`attachments/hadoop-B32/`。

**S5. HBase U12：Kerberos RegionServer 在认证前缓冲最大 2 GiB 的 SASL 帧**（owner 已定发）
连接前导帧通过后，第一个 SASL 帧用 `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, …)` 解码；`hbase.ipc.max.request.size` 只作用于 SASL 之后的解码器。2.5.x 之前这个帧还受 HBASE-15212 的上限约束，2.6 重写解码（HBASE-27185）时丢了这个上限，属于回归。出厂堆下，约 1,270 个无凭证连接会把直接内存占满，其他已认证用户需要新直接内存的操作全部失败；RS 堆 ≤ 3 GiB 时 RegionServer 会被 kill。修复（限制认证前的帧长）已测试。RPC TLS 补跑（2026-12-12）：出厂允许明文时照样打死 RS（3/3）；关明文 + 要求客户端证书时，无证书被拒（3/3），但持有任一 CA 签发证书、无 Kerberos 的对端仍打死 RS（3/3）。owner 已定发 security@，范围风险留待与导师复核。

## 公开 JIRA

**P1. HBase B1：一次 Append 重复同一列，构造多份合并副本**
`hbase.server.keyvalue.maxsize` 文档说是"保护服务器免于 OOM"的设置，但它只限每个合并后的 cell，不限一次 Append 构造多少个合并 cell。先 Put 一个约 10 MiB 的 cell，再发一个对同一列 `addColumn` k 次的 Append（请求只有几 KB 到约 100 KB），服务器就构造 k 份 10 MiB 的合并副本。默认堆（30 GiB）下 k = 6,000 时 RS 被 kill 3/3。开 AccessController 时，只有该表 WRITE 权限的用户也能触发。一行修复已测试。

**P2. HBase B3：客户端压缩的 cell block 解压时没有大小上限**
压缩器类由客户端在连接头里指定；服务器在分派请求之前，在 event loop 上把整个 cell block 解压进一个不断翻倍的堆缓冲。`hbase.ipc.max.request.size` 和 call queue 上限都只按压缩后的大小计算。一个约 2 MB 的请求能占约 3.5 GiB 堆：2 GiB 堆下一个请求就让 RS 被 kill；默认 30 GiB 堆下 8 个连接就够。HMaster 运行同一段代码，在 2 GiB 下同样被打挂。解压发生在权限检查之前。限制解压后大小的修复已测试。

**P3. Hadoop C5：每条慢写 pipeline 预先分配满额 PacketReceiver 缓冲**
DataNode 收到包的长度前缀后，立即按声明长度分配缓冲，最大为 `dfs.data.transfer.max.packet.size` = 16 MiB，然后等待包体。写入方声明大包后比读超时（60 s）还慢地发送，每条 pipeline 就占住 16 MiB 堆。单包上限有效，但没有总量上限：唯一的总量限制是 4,096 个对端，即最多 64 GiB。默认堆下约 1,280 条 pipeline 就 OOM 3/3；Kerberos 下的普通 principal 也能触发（2 GiB 下实测）。

**P4. Hadoop U4：ACL 条目名长度无上限，且从不释放**
文档说一个 ACL 最多 32 个 access 加 32 个 default 条目，但条目的名字既不限长度，也不限寿命：每个名字都进入 NameNode 全局的 `SerialNumberManager` 表，直到进程退出才释放，removeAcl 或删除文件后也不释放。拥有一个目录（比如自己的 home）的普通用户反复 `setAcl` 长名字条目，默认 30 GiB 堆下约 280–310 次调用后 OOM 3/3。重启后重放 edit log 会把这些名字重新载入。名字限长 255 字符的修复已测试。

**P5. Hadoop S1（含 B30）：getBatchedListing 每个路径重置位置预算**
HDFS-5788 用 `dfs.ls.limit` 给一次 listing 的 block 位置设了预算，但 `getBatchedListing` 对每个路径重新计算这份预算，对文件路径则完全不检查；`dfs.batched.ls.limit` 只限 100 个路径。普通用户的一次调用就能让 NameNode 构造几百万个 `LocatedBlock`，在默认 30 GiB 堆下 OOM 3/3。按整次调用共用一份预算的修复已测试，0/3 OOM。B30 是同一根因的变体。

**P6. Hadoop U31：IPC Responder 在每个连接上保留最后一次响应对象**
HADOOP-8986 修过这个问题：部分写出后挂在 write selector key 上的 call 会保留整个响应。HDFS-13665 之后，call 又通过 `rv` 字段持有响应对象，而且 `rv` 从不清空，问题重新出现。默认不限连接数，任意用户名的客户端保持大量读完但不关闭的连接，每个连接约留 7 MiB；默认堆下约 3,210 个连接后 OOM 3/3，期间其他用户的调用超时。一行修复（`call.rv = null`）已测试，0/3 OOM。

**P7. Cassandra B16：range tombstone 的边界值不计入任何读取上限**
`tombstone_failure_threshold` 和 `local_read_size_fail_threshold` 在文档里都是用来防止读取撑爆堆的，但 range tombstone marker 的 clustering 边界两者都不计入。一个只有 MODIFY + SELECT 权限的角色在一个分区写入 49,999 个带 12,000 字节边界的范围删除（marker 数低于阈值），再读这个分区：2 GiB 堆下第一次读就 OOM 3/3；在出厂 31,744 MiB 堆下，6 个超时后重试的客户端也能耗尽堆，3/3。打开读大小追踪器后照样 OOM，而且不会有 tombstone 警告。开着认证和授权。两行修复已测试。

## 不在第一批、但待 owner 决定的（O14）

- **Cassandra 范围删除 65,536 B 边界（私有线索，2026-12-12 确认运行成立）：** 只有 MODIFY 的角色一条语句使该表 flush 失败、节点每次重启 exit 3。建议走 security@，草稿未写；渠道待与导师定（[`ADVISOR-BRIEF-2026-12-14.zh.md`](ADVISOR-BRIEF-2026-12-14.zh.md) S6）。**不得写进任何公开报告。**

- [`cassandra-B31-B30-U18.md`](cassandra-B31-B30-U18.md)：伪造 internode 对端（无凭证，默认 `AllowAll` internode 认证）。A17 补跑后 U18、B30 在出厂堆下 3/3 OOM，已符合上报标准；是否提前到第一批、走哪个渠道，待定。
- 只有服务中断、没有 OOM 的 case（R20、U17、B23）：是否作为第二批的可用性问题上报，待定。
- 已撤出第一批：[`cassandra-B19.md`](cassandra-B19.md)（出厂堆下不 OOM，且已公开为 CASSANDRA-14997）。
- 第二批：Hadoop U2、C7、U11；HBase U5；Cassandra U17、R13、B12、B28（见 [`README.md`](README.md)）。

## 发送前检查（每份）

- [ ] 复现步骤能照做；措辞不夸大；不泄露身份（O2）
- [ ] 重新核对引用的 issue 状态和 trunk 代码没有变化（[`README.md`](README.md) 共性问题第 7 条）
- [ ] security@ 报告只附 `attachments/` 下的清理版，不附 `SCRUB-NOTES.md`；**逐个附文件，不附文件夹或以文件夹命名的 zip**（文件夹名带内部 case 编号）
- [ ] 发出后在 [`../README.md`](../README.md) §6 跟踪表记下链接和日期
