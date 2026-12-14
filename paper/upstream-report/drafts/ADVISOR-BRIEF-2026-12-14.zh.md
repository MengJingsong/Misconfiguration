# 上报讨论提纲（与导师，2026-12-14）

*依据 [`FIRST-WAVE.md`](FIRST-WAVE.md) 和各草稿 Notes（截至 2026-12-12 的补跑）。尚未发出任何报告。英文版：[`ADVISOR-BRIEF-2026-12-14.en.md`](ADVISOR-BRIEF-2026-12-14.en.md)。*

**测试版本：** Cassandra 5.0.9 · Hadoop 3.4.2 · HBase 2.6.7，所有容量设置为出厂默认值。
**出厂默认堆：** Cassandra 为 min(½ RAM, 31,744 MiB)；Hadoop、HBase 为 ¼ RAM，在 125 GiB 节点上约 30 GiB。

**渠道规则（O1，2026-12-10）：** 无凭证、开安全设置后仍成立 → security@ 私下报告；其余 → 公开 JIRA，按 OOM bug 报告。

---

## A. 需要导师拍板的问题

1. **公开 JIRA 要求真名，与双盲冲突。** ASF JIRA 已关闭自助注册，须由项目 PMC 审批，审批时长未写明；表单要求真名，不许匿名提交。
   选项：(a) 用真名注册，论文在双盲期只写"上报 N 个、M 个确认"，不写 issue 编号（是否符合 ATC '27 规定需核对 CFP）；
   (b) 公开 JIRA 推迟到投稿后（截稿前收不到这 7 份的回复）。security@ 不需要账号，不受影响。若选 (a)，应立即申请账号，以免审批拖到假期。
2. **是否在投稿前上报，论文怎么写。** security@ 报告有保密期（常见约 90 天）：投稿稿对审稿人保密，可以写机制；但 camera-ready 和
   artifact 不能公开未修复问题的可用复现。
3. **security@ 署名。** 目前统一用化名 JasonM。若 JIRA 用真名，是否改为一致？
4. **U12（HBase）的范围风险**，见 S5。
5. **新增候选 S6（Cassandra 范围删除 64K 边界）走哪个渠道。** 确认运行已做，结果成立。
6. **伪造 internode 对端（Cassandra B31+B30+U18）是否放进第一批**，见 D 节。
7. **一次发几份。** 6 份 security@（Cassandra 和 HBase 的 4 份都发到 security@apache.org）是一次全发还是分批？

---

## B. 私下报告（security@）

**S1. Cassandra B13 — v5 协议下不读 socket 的客户端撑爆直接内存**
- 情况：v5 响应帧直接写入 Netty 发送缓冲，从不检查 `isWritable()`；客户端只发不读，帧无限堆积，直接内存 OOM，节点被出厂的
  `kill -9` 结束。未认证连接上的错误帧也会堆积，所以**无需登录**。出厂堆 3/3；客户端证书 TLS 下，持证但无角色者 3/3 OOM，无证书被拒。
- 注意：只声称 5.0.9（4.x 没测）；CASSANDRA-11082（open）是"已认证的慢读者"，情况不同；发送当天核对 trunk。

**S2. Cassandra U2（合并 B9）— 认证前停在半帧的连接耗尽直接内存**
- 情况：无账号客户端开大量连接，每个发约 16 MiB 帧的绝大部分后停住；没有连接数上限和空闲超时，节点被 kill。
  CASSANDRA-21755/21756 已修，但**未发布、未回移**；B9 路径（STARTUP 之后）修复不覆盖。4.1.12 复现（被 kill）；4.0.21 直接内存
  同样耗尽，但节点不退出。
- 注意：请求是"发布 5.0.10 作为安全修复、回移 4.0/4.1、把小上限扩展到 READY 之前的所有 opcode"。发送当天确认 5.0.10 仍未发布，否则改请求。

**S3. Hadoop C1 — NameNode IPC 按客户端声明的帧长分配缓冲**
- 情况：Reader 读到 4 字节长度就分配最多 128 MiB 的堆数组，发生在 SASL 之前；只限单帧，不限总和和连接数。每个连接 11 字节就占
  128 MiB，Reader OOM 使 NameNode 退出。**Kerberos 下出厂堆也实测**：201–206 个连接后退出 3/3，与 simple 认证相同。
- 注意：HADOOP-9441（open）报过单个 4 GB 帧，HADOOP-9676 只限单帧，措辞保持中性。附缓解 diff。发送当天查 HADOOP-19922。

**S4. Hadoop B32 — DataNode 数据端口保留不完整的 op 头**
- 情况：op 头和 SASL 第一步消息的 varint 长度没有上限（protobuf 默认 2 GiB）。对端慢慢发、永不发完，DataNode 按 1:1 把字节留在堆里，
  发生在任何认证之前。**Kerberos + SASL 出厂堆实测**：186–196 个连接后 OOM（3 次有效运行 3/3，另 2 次无效），DataNode 丢失 block pool。
- 注意：HDFS-10312 只给 block 列表加了上限，措辞保持中性。远程主机下的 Kerberos 未跑（按代码相同）。

**S5. HBase U12 — Kerberos RegionServer 在认证前缓冲最大 2 GiB 的 SASL 帧**
- 情况：第一个 SASL 帧的解码上限为 `Integer.MAX_VALUE`；2.5 有 256 MiB 上限，2.6 重写（HBASE-27185）时丢了，**属回归**。出厂堆下约
  1,270 个无凭证连接占满直接内存，其他用户的大写入 0% 成功；RS 堆 ≤ 3 GiB 时 RS 被 kill。**RPC TLS 补跑**：出厂允许明文时照样打死
  3/3；关明文并要求客户端证书时，无证书被拒，但持有 CA 证书、无 Kerberos 的对端仍打死 3/3。一行修复已测试。
- **风险（请导师判断）：** HBase 安全模型不把 DoS 列为漏洞，可能被转去公开 JIRA；出厂堆下是服务受损，而非进程退出。

**S6（新）Cassandra 范围删除 64K 边界 — flush 失败，节点每次重启都起不来**
- 情况：只有 `MODIFY` 权限的角色发一条边界为 65,536 B 的范围删除，被接受、无警告（INSERT 同样的值会被拒）。在出厂
  `storage_compatibility_mode: CASSANDRA_4` 下，该表 flush 断言失败；**drain 后重启 2/2 次都 exit 3**（commit-log 重放时）。
  恢复办法只有删掉 commit log（丢数据）或改为 `UPGRADING`（单向升级）。`UPGRADING`/`NONE` 对照正常。2016 年 INSERT 版本
  （CASSANDRA-11882）修过，范围删除路径漏了；公开 JIRA 没有相关记录。
- 注意：不是 OOM，而是"重启后仍失败"，按 README 的重启标准建议走 security@；草稿未写。trunk 默认 `NONE`，不受影响；4.x 按代码受影响。
  **在决定前不得写进任何公开报告（包括 B16）。**

---

## C. 公开 JIRA（都等 A 节第 1 项的决定）

| # | Case | 一句话情况 | 谁能触发 | 注意 |
|---|---|---|---|---|
| P1 | HBase B1 | 一次 Append 对同一列 `addColumn` k 次，构造 k 份 10 MiB 合并副本；出厂堆 k = 6,000 时 RS 被 kill 3/3 | 有 WRITE 权限的用户 | 仅有 WRITE 权限者能在 Append 结果里看到旧值：**信息泄露线索，绝不写入公开 JIRA** |
| P2 | HBase B3 | 客户端指定压缩方式的 cell block 解压无上限；约 2 MB 请求占 3.5 GiB 堆，出厂堆下 8 个连接 OOM 3/3 | 任何能建 RPC 连接的客户端（simple 认证） | 关联 HBASE-30672（Patch Available）；`Class.forName` 实例化和 `GetServerInfo` 回显两条旁支发现**不写入公开 JIRA**；不附代码 |
| P3 | Hadoop C5 | 每条慢写 pipeline 占满额 16 MiB 包缓冲，没有总量上限；约 1,280 条后 OOM 3/3 | 普通写客户端（Kerberos 下普通 principal 也可） | 附标准 API 复现（编译过，未以此形式运行） |
| P4 | Hadoop U4 | ACL 条目名不限长，且进全局表后永不释放；约 280–310 次 `setAcl` 后 OOM 3/3，重启重放会再载入 | 拥有一个目录的用户 | 文档的 32 条上限是弱约束，靠"永不释放"立住 |
| P5 | Hadoop S1+B30 | `getBatchedListing` 对每个路径重置位置预算；一次调用 OOM 3/3 | 普通用户 | 出厂堆 OOM 需要 `concat` 生成的文件，合法文件只到约 69% GC，正文已写明 |
| P6 | Hadoop U31 | IPC Responder 的 `rv` 不清空，是 HADOOP-8986 的回归；约 3,210 个连接后 OOM 3/3 | 任意用户名 | 标准客户端触发不了，不附代码，给出 heap dump 确认法 |
| P7 | Cassandra B16 | range tombstone 的边界不计入读取上限；出厂堆下 6 个重试客户端 OOM 3/3 | 有 MODIFY + SELECT 的角色 | **不得提 65,536 B 导致 flush 失败（S6）** |

共性注意：发送当天核对 trunk 和引用 issue 的状态，转成 JIRA wiki 格式；附件逐个上传，不用带内部编号的文件夹名。

---

## D. 尚未进入第一批

- **Cassandra B31+B30+U18（伪造 internode 对端）：** 无凭证，出厂 internode 认证为 AllowAll；U18、B30 在出厂堆下 3/3 OOM，B31 出厂堆未跑。
  Cassandra 安全模型的基线包含 internode mTLS，所以草稿按公开 JIRA 写；开 mTLS 后不成立（仅代码推断）。
- **只有服务中断、没有 OOM 的 case（R20、U17、B23）：** 是否作为第二批上报，待定。
- **已撤出：** Cassandra B19（出厂堆下不 OOM，且已公开为 CASSANDRA-14997）。
- **第二批：** Hadoop U2、C7、U11、B9（`concat`）；HBase U5；Cassandra U17、R13、B12、B28。

## E. 发送流程

- **AI 不发送任何东西**，全部由你从自己的账号发出。
- security@：纯文本邮件，附 `attachments/` 下的清理版（不附 `SCRUB-NOTES.md`）。
- 发出后在 `../README.md` §6 跟踪表记下日期和回复。
