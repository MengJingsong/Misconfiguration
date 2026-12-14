# 上报讨论提纲（与导师，2026-12-14）/ Upstream reporting: brief for the advisor meeting (2026-12-14)

*依据 [`FIRST-WAVE.md`](FIRST-WAVE.md) 和各草稿 Notes（截至 2026-12-12 的补跑）。尚未发出任何报告。单语版：[中文](ADVISOR-BRIEF-2026-12-14.zh.md)、[English](ADVISOR-BRIEF-2026-12-14.en.md)。*
*Based on `FIRST-WAVE.md` and each draft's Notes (supplementary runs up to 2026-12-12). Nothing has been sent yet.*

**测试版本 / Versions:** Cassandra 5.0.9 · Hadoop 3.4.2 · HBase 2.6.7. 所有容量设置为出厂默认值 / every capacity setting
at its shipped default. **出厂默认堆 / shipped heap:** Cassandra min(½ RAM, 31,744 MiB); Hadoop/HBase ¼ RAM ≈ 30 GiB on 125 GiB nodes.

**渠道规则 / Channel rule (O1, 2026-12-10):** 无凭证、开安全设置后仍成立 → security@ 私下报告；其余 → 公开 JIRA，按 OOM bug
报告。/ No credential needed and holds with security on → private security@ report; everything else → public JIRA as an OOM bug.

---

## A. 需要导师拍板的问题 / Decisions for the advisor

1. **公开 JIRA 要求真名，与双盲冲突 / Public JIRA requires a real name, conflicting with double-blind.**
   ASF JIRA 已关闭自助注册，须 PMC 审批，表单要求真名、不许匿名。选项：(a) 真名注册，论文双盲期只写"上报 N 个、M 个确认"，
   不写 issue 编号（需核对 ATC '27 CFP）；(b) 公开 JIRA 推迟到投稿后（截稿前收不到这 7 份的回复）。security@ 不需要账号，不受影响。
   ASF JIRA self-signup is closed; accounts need PMC approval, and the form requires a real name (no anonymous tickets).
   Options: (a) register with the real name, and during review the paper says only "we reported N, M acknowledged" with
   no issue keys (check the ATC '27 CFP); (b) file public JIRAs after submission (no replies before the deadline).
   security@ needs no account. If (a), request the account now (approval time is unstated; holidays are coming).
2. **是否在投稿前上报，论文怎么写 / Report before submission, and how the paper cites it.** security@ 报告有保密期（常见
   约 90 天）：投稿稿对审稿人保密，可以写机制；但 camera-ready 和 artifact 不能公开未修复问题的可用复现。
   Private reports carry an embargo (often ~90 days): the submission is confidential to reviewers, but the camera-ready
   and the artifact must not publish a working reproduction of an unfixed issue.
3. **security@ 署名 / Signature.** 目前统一化名 JasonM。若 JIRA 用真名，是否改为一致？/ All security@ emails are signed
   with the pseudonym JasonM; align with the JIRA name if (a)?
4. **U12（HBase）范围风险 / U12 scope risk**，见 S5。/ see S5.
5. **新增候选：Cassandra 范围删除 64K 边界（S6）走哪个渠道 / New candidate S6: channel.** 确认运行已做，结果成立。
   The confirm run is done and the lead is confirmed.
6. **伪造 internode 对端（Cassandra B31+B30+U18）是否放进第一批 / Forged internode peer: first wave or later?** 见 §D。/ See §D.
7. **一次发几份 / Pacing.** 6 份 security@（Cassandra 和 HBase 的 4 份都发到 security@apache.org）是一次全发还是分批？/ Send all six
   private reports at once, or stagger them (the four Cassandra and HBase ones all go to security@apache.org)?

---

## B. 私下报告（security@）/ Private reports (security@)

**S1. Cassandra B13 — v5 协议下不读 socket 的客户端撑爆直接内存 / a non-reading v5 client exhausts direct memory**
- 情况：v5 响应帧直接写入 Netty 发送缓冲，从不检查 `isWritable()`；客户端只发不读，帧无限堆积，直接内存 OOM，节点被出厂
  `kill -9` 结束。未认证连接上的错误帧也会堆积，所以**无需登录**。出厂堆 3/3；客户端证书 TLS 下，持证但无角色者 3/3 OOM，无证书被拒。
- Summary: v5 response frames go to Netty's outbound buffer without an `isWritable()` check; a client that sends but
  never reads makes them pile up until direct-memory OOM and the shipped `kill -9`. Error frames on unauthenticated
  connections pile up too, so **no login is needed**. Shipped heap 3/3; with client-cert TLS, a cert holder with no role
  still 3/3, no cert refused.
- 注意 / Notes: 只声称 5.0.9（4.x 没测）；CASSANDRA-11082（open）是"已认证的慢读者"，不同；发送当天核对 trunk。
  Claim 5.0.9 only (4.x not tested); CASSANDRA-11082 (open) is about authenticated slow readers, a different case;
  re-check trunk on the day of sending.

**S2. Cassandra U2（合并 B9）— 认证前停在半帧的连接耗尽直接内存 / stalled pre-auth frames exhaust direct memory**
- 情况：无账号客户端开大量连接，每个发约 16 MiB 帧的绝大部分后停住；无连接数上限、无空闲超时，节点被 kill。
  CASSANDRA-21755/21756 已修但**未发布、未回移**；B9 路径（STARTUP 之后）修复不覆盖。4.1.12 复现（被 kill）；4.0.21 直接内存
  同样耗尽但节点不退出。
- Summary: an unauthenticated client opens many connections, each stopping inside a ~16 MiB frame; with no connection cap
  or idle timeout the node is killed. CASSANDRA-21755/21756 fix it but are **unreleased and not backported**; the B9
  path (after STARTUP) is not covered. 4.1.12 reproduces (killed); 4.0.21 exhausts direct memory but stays up.
- 注意 / Notes: 请求是"发布 5.0.10 作为安全修复、回移 4.0/4.1、把小上限扩展到 READY 前所有 opcode"。发送当天确认 5.0.10 仍未发布，
  否则改请求。The ask: release 5.0.10 as a security fix, backport to 4.0/4.1, extend the small cap to every opcode until
  READY. Check that 5.0.10 is still unreleased on the day of sending.

**S3. Hadoop C1 — NameNode IPC 按客户端声明的帧长分配 / NameNode IPC allocates by the declared frame length**
- 情况：Reader 读到 4 字节长度就分配最多 128 MiB 的堆数组，在 SASL 之前；只限单帧、不限总和和连接数。每连接 11 字节占 128 MiB，
  Reader OOM 使 NameNode 退出。**Kerberos 下出厂堆也实测**：201–206 个连接后退出 3/3，与 simple 相同。
- Summary: the IPC Reader allocates up to 128 MiB per connection on the 4-byte length, before SASL; the limit is per frame,
  not per sum or connection count. 11 bytes per connection hold 128 MiB; the Reader OOM exits the NameNode. **Also run
  under Kerberos at the shipped heap:** exit after 201–206 connections, 3/3, the same as simple auth.
- 注意 / Notes: HADOOP-9441（open）报过单个 4 GB 帧，HADOOP-9676 只限单帧——措辞保持中性。附缓解 diff。发送当天查 HADOOP-19922。
  HADOOP-9441 (open) reported one 4 GB frame; HADOOP-9676 capped one frame; neutral wording. Mitigation diff attached.
  Check HADOOP-19922 on the day of sending.

**S4. Hadoop B32 — DataNode 数据端口保留不完整的 op 头 / DataNode keeps an incomplete op header**
- 情况：op 头和 SASL 第一步消息的 varint 长度无上限（protobuf 默认 2 GiB），对端慢慢发、永不发完，DataNode 按 1:1 留在堆里。
  在任何认证之前。**Kerberos + SASL 出厂堆实测**：186–196 个连接后 OOM（3 次有效运行 3/3，另 2 次无效），DataNode 丢失 block pool。
- Summary: the varint length of the op header and SASL step-1 message is unbounded (protobuf default 2 GiB); a peer that
  sends slowly and never finishes has its bytes kept 1:1 in heap, before any authentication. **Kerberos + SASL at the
  shipped heap:** OOM after 186–196 connections (3/3 readable runs, 2 invalid), block pool lost.
- 注意 / Notes: HDFS-10312 只给 block 列表加上限，中性措辞。远程主机下的 Kerberos 未跑（按代码相同）。
  HDFS-10312 bounded only the block list; neutral wording. Kerberos from a remote host not run (same by code).

**S5. HBase U12 — Kerberos RegionServer 在认证前缓冲最大 2 GiB 的 SASL 帧 / pre-auth SASL frame up to 2 GiB**
- 情况：第一个 SASL 帧解码上限为 `Integer.MAX_VALUE`；2.5 有 256 MiB 上限，2.6 重写（HBASE-27185）丢了，**属回归**。出厂堆下约
  1,270 个无凭证连接占满直接内存，其他用户的大写入 0%；RS 堆 ≤ 3 GiB 时 RS 被 kill。**RPC TLS 补跑**：出厂允许明文时照样打死 3/3；
  关明文 + 要求客户端证书时无证书被拒，但持有 CA 证书、无 Kerberos 的对端仍打死 3/3。一行修复已测。
- Summary: the first SASL frame is decoded with an `Integer.MAX_VALUE` cap; 2.5 had a 256 MiB cap that the 2.6 rewrite
  (HBASE-27185) dropped, **a regression**. At the shipped heap ~1,270 unauthenticated connections fill direct memory and
  other users' large writes fail 100 %; at RS heap ≤ 3 GiB the RS is killed. **RPC TLS:** with plaintext allowed (the
  default) the RS still dies 3/3; with plaintext off + client certs, no-cert peers are refused but any CA-cert holder
  without Kerberos still kills it 3/3. One-line fix tested.
- **风险（请导师判断）/ Risk (advisor call):** HBase 安全模型不把 DoS 列为漏洞，可能被转去公开 JIRA；出厂堆下是服务受损而非进程退出。
  HBase's security model lists DoS in neither category, so a "file it in JIRA" redirect is likely; at the shipped heap the
  effect is service loss, not a process exit.

**S6（新）Cassandra 范围删除 64K 边界 — flush 失败，节点每次重启都起不来 / 64K range-delete bound: flush fails, every restart fails**
- 情况：只有 `MODIFY` 权限的角色发一条边界 65,536 B 的范围删除，被接受、无警告（INSERT 同值会被拒）。出厂
  `storage_compatibility_mode: CASSANDRA_4` 下该表 flush 断言失败；**drain 后重启 2/2 次都 exit 3**（commit-log 重放）。
  出路只有删 commit log（丢数据）或改为 `UPGRADING`（单向升级）。`UPGRADING`/`NONE` 对照正常。2016 年 INSERT 版本（CASSANDRA-11882）
  修过，范围删除路径漏了；公开 JIRA 无此记录。
- Summary: a role with only `MODIFY` sends one range delete with a 65,536-B bound; it is accepted with no warning (the
  same value in an INSERT is rejected). Under the shipped `storage_compatibility_mode: CASSANDRA_4` the table's flush
  asserts, and **after a drain both restarts exited 3** in commit-log replay. The way out is deleting the commit log
  (data loss) or switching to `UPGRADING` (one-way). `UPGRADING`/`NONE` controls are fine. The INSERT form was fixed in
  2016 (CASSANDRA-11882); the range-delete path was missed; no public issue.
- 注意 / Notes: 不是 OOM，是"重启后仍失败"——按 README 的重启标准建议走 security@；草稿未写。trunk 默认 `NONE` 不受影响；4.x 按代码受影响。
  **在决定前不得写进任何公开报告（包括 B16）。** Not an OOM but a failure that survives restart, so security@ is
  recommended; no draft yet. Trunk defaults (`NONE`) are not affected; 4.x is by code. **Never in any public report
  (B16 included) until decided.**

---

## C. 公开 JIRA / Public JIRA (all wait on decision A1)

| # | Case | 一句话 / One line | 谁能触发 / Who | 注意 / Notes |
|---|---|---|---|---|
| P1 | HBase B1 | 一次 Append 对同一列 `addColumn` k 次，构造 k 份 10 MiB 合并副本；出厂堆 k=6,000 RS 被 kill 3/3 / one Append repeating a column builds k merged 10 MiB copies; RS killed 3/3 at the shipped heap | 有 WRITE 权限的用户 / a user with WRITE | 仅 WRITE 权限者能在 Append 结果里看到旧值——**信息泄露线索，绝不写入公开 JIRA** / the WRITE-only user sees the old value: **an information-exposure lead, never public** |
| P2 | HBase B3 | 客户端指定的压缩 cell block 解压无上限；约 2 MB 请求占 3.5 GiB，出厂堆 8 个连接 OOM 3/3 / client-compressed cell block decompressed without a cap; 8 connections OOM 3/3 at the shipped heap | 任何能建 RPC 连接者（simple）/ any RPC client (simple auth) | 关联 HBASE-30672（Patch Available）；`Class.forName` 实例化与 `GetServerInfo` 回显**不写入公开 JIRA**；不附代码 / related HBASE-30672; the two side findings **stay private**; no code attached |
| P3 | Hadoop C5 | 慢写 pipeline 各占满额 16 MiB 包缓冲，无总量上限；约 1,280 条 OOM 3/3 / each slow write pipeline holds a full 16 MiB buffer; ~1,280 OOM 3/3 | 普通写客户端（Kerberos 下普通 principal 也可）/ any writer | 附标准 API 复现（编译过，未以此形式运行）/ stock-API snippet (compiles, not run in this form) |
| P4 | Hadoop U4 | ACL 条目名不限长且进全局表永不释放；约 280–310 次 `setAcl` OOM 3/3，重启重放会再载入 / ACL names unbounded and never freed; OOM 3/3 after ~280–310 calls, reloaded on restart | 拥有一个目录的用户 / owner of any directory | 文档的 32 条上限是弱约束，靠"永不释放"立住 / the documented 32-entry bound is weak; retention carries it |
| P5 | Hadoop S1+B30 | `getBatchedListing` 每个路径重置位置预算；一次调用 OOM 3/3 / per-path location budget reset; one call OOMs 3/3 | 普通用户 / any user | 出厂堆 OOM 需要 `concat` 生成的文件，合法文件只到 69% GC——正文已写明 / the default-heap OOM needs a `concat` file; legal files reach ~69 % GC only — stated |
| P6 | Hadoop U31 | IPC Responder 的 `rv` 不清空，HADOOP-8986 的回归；约 3,210 个连接 OOM 3/3 / `rv` never cleared, regression of HADOOP-8986; ~3,210 connections OOM 3/3 | 任意用户名 / any user name | 标准客户端触发不了，不附代码，给 heap dump 确认法 / stock client cannot trigger; no code, heap-dump check given |
| P7 | Cassandra B16 | range tombstone 边界不计入读取上限；出厂堆 6 个重试客户端 OOM 3/3 / range-tombstone bounds escape read limits; 6 retrying clients OOM 3/3 at the shipped heap | MODIFY+SELECT 角色 / a role with MODIFY+SELECT | **不得提 65,536 B flush 失败（S6）** / **never mention the 65,536-B flush failure (S6)** |

公开 JIRA 共性注意 / Common notes: 发送当天核对 trunk 与引用 issue 状态、转成 JIRA wiki 格式；附件逐个上传，不用带内部编号的文件夹名。
Re-check trunk and cited issues on the day, convert to JIRA wiki markup, attach files one by one (folder names carry internal IDs).

---

## D. 尚未进入第一批 / Not yet in the first wave

- **Cassandra B31+B30+U18（伪造 internode 对端）/ forged internode peer:** 无凭证，出厂 internode 认证为 AllowAll；U18、B30 出厂堆
  3/3 OOM，B31 出厂堆未跑。Cassandra 安全模型的基线含 internode mTLS，故草稿按公开 JIRA 写；开 mTLS 后不成立（仅代码推断）。
  No credential under the shipped AllowAll internode auth; U18 and B30 OOM 3/3 at the shipped heap, B31 not run at it.
  Cassandra's model assumes internode mTLS, so the draft targets public JIRA; with mTLS it should not hold (code only).
- **只有服务中断、没有 OOM 的 case（R20、U17、B23）/ availability-only cases:** 是否作为第二批上报待定。/ second wave or not.
- 已撤出：Cassandra B19（出厂堆下不 OOM，且已公开为 CASSANDRA-14997）。/ Withdrawn: B19 (no OOM at the shipped heap; already public).
- 第二批 / Second wave: Hadoop U2、C7、U11、B9 (`concat`); HBase U5; Cassandra U17、R13、B12、B28.

## E. 发送流程 / Sending

- **AI 不发送任何东西**，全部由你从自己的账号发出。/ **The AI sends nothing**; you send everything from your own accounts.
- security@：纯文本邮件，附 `attachments/` 下清理版（不附 `SCRUB-NOTES.md`）。/ plain-text email with the scrubbed attachments.
- 发出后在 `../README.md` §6 跟踪表记下日期和回复。/ Log date and replies in the tracking table.
