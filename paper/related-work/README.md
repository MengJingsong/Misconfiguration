# Related work — candidate list (TODO O8, W9)

*Written 2026-12-10 by the AI from one round of paper search, for the owner's choice of what to compare and how to
position the paper (TODO O8, second sub-item). Not paper text.* What the owner decides goes to PAPER-PLAN §6; what is
cited goes to the paper's bibliography once chosen.

## 0. How this list was made, and how far to trust it

- **Search (2026-12-10):** web search (standard and extended), SciSpace and OpenAlex. Queries covered: LLM agents finding
  bugs in distributed systems; LLM + CodeQL / static analysis; resource-exhaustion and memory-DoS detection; LLM
  configuration validation and constraint inference; OOM studies of data-parallel systems; agentic vulnerability
  discovery with execution-based validation; limit / unbounded-resource bugs in cloud systems.
- **No paper was read in full.** Each row's source column says where its facts come from:
  **S** = search-result abstract or snippet (numbers as the authors report them; not checked against the full text);
  **M** = the AI's own knowledge, not checked in this search. Before any row is used in the paper text, read the paper
  (§4 lists the ones that matter most).
- **Not yet searched:** the classic studies of distributed-system bugs (for example TaxDC, "What bugs live in the cloud",
  partial-failure and network-partition studies), overload control and admission control in data systems, and
  missing-check / input-validation detection in Java. A second round is in §4.
- **Threat** = how much the work weakens a claim of ours if a reviewer brings it up: **high** (could pre-empt a
  contribution), **medium** (raises the bar or forces a direct comparison), **low** (cite and distinguish in a phrase).

## 1. Must cite and compare (shortlist)

| Work | Why it must be compared |
|---|---|
| AnyPoC (2026) | Same shape as stage 5 → phase 2 (LLM report, then execution as the oracle); 108 developer-confirmed bugs set the bar for W3 |
| KNighter (SOSP '25) | LLM-for-bug-finding at a SIGOPS venue; 77 confirmed bugs |
| Anthropic Frontier Red Team zero-days (2026) | Makes "an AI agent found N new bugs" not new by itself |
| IRIS (ICLR '25) | LLM + CodeQL on Java: our stage 1–2 design has a direct precedent |
| gigiprofiler (OSDI '26) and Atropos (SOSP '25) | LLM + static analysis to find application-defined resources: the closest systems work |
| ScaleLens (2026) | An "unbound" fault category on Cassandra and HDFS overlaps our unprotected-accumulation class |
| SPEX (SOSP '13) | Constraints inferred from source; the contrast "do not blame users — even the defaults do not bound memory" |
| Xu et al., OOM study (ISSRE '15, JSS '18) | The only empirical OOM studies of data-parallel systems found (application OOMs, not daemon OOMs) |

## 2. Candidates by group

### A. LLM agents that find bugs and validate them by execution

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **AnyPoC** — Zhao, C. Yang, W. Wang et al. (UIUC) | arXiv 2604.11950, 2026 | Multi-agent generation of executable proof-of-concept tests to validate LLM bug reports; 12 systems (Firefox, Chromium, LLVM, OpenSSL, SQLite, FFmpeg, Redis, …); 121 new bugs, 108 confirmed, 92 fixed; reporter modelled on KNighter | Same pipeline shape. Its oracle is binary (crash, assertion, sanitizer). An OOM depends on the budget: the same input kills a 2 GiB heap and not a 30 GiB one, so validation needs matched controls, an intervention and the shipped budget (V1–V7) | medium | S |
| **KNighter** — C. Yang et al. | SOSP '25 | LLM synthesizes Clang Static Analyzer checkers from historical patches; Linux: 92 new bugs, 77 confirmed, 57 fixed, 16 CVEs | Learns variants of patched bug patterns in C. Our defects are semantic enforcement gaps with no patch pattern to learn from | medium | S |
| **Anthropic Frontier Red Team** — Claude Opus 4.6 zero-days; Claude Mythos Preview | report, Feb 2026; press, May 2026 | > 500 validated high-severity vulnerabilities in 25 open-source projects; Mythos: 23,019 flagged (severity a projection) | Not a paper; cite as context. Supports PAPER-PLAN §6.0: the pipeline cannot be the headline | medium | S |
| **RepoAudit** | arXiv 2501.18160 (venue M: ICML '25) | Repository-level auditing agent (initiator, explorer, validator on path conditions), Claude 3.5 Sonnet; NPD, memory leak, UAF in 15 projects; 19 new bugs, precision 78.43 % | C memory-safety bug classes; validation by path-condition reasoning, not runs | low | S |
| **Code-Augur** — Luo, Zafar, Wolff et al. | 2026 | Agent states its security assumptions as in-source assertions, then falsifies them at runtime by guided fuzzing; 22 new vulnerabilities | Closest in spirit to frozen predictions falsified by runs; its predictions are input assumptions in C, ours are quantities (usage U against capacity K) checked on a multi-daemon cluster | low–medium | S |
| **Revelio** | 2026 | Agentic memory-safety detection; proof-of-vulnerability checked by a sanitizer; 19 new vulnerabilities | Sanitizer oracle; no analogue for resource exhaustion | low | S |
| **FuzzingBrain V2** | 2026 | Multi-agent discovery and reproduction; 29 zero-days | Same as above | low | S |
| **SAILOR** — Shafiuzzaman et al. | 2026 | Static analysis + LLM-built symbolic-execution harnesses; 379 memory-safety vulnerabilities | Same as above | low | S |
| **AgentFlow** ("Synthesizing Multi-Agent Harnesses for Vulnerability Discovery") | 2026 | DSL for multi-agent harnesses; 10 Chrome zero-days; harness choice alone changes success several-fold | Useful for the portability claim: one harness design carried across three systems | low | S |
| **Agora** — X. Liu et al. | 2026 | Multi-agent, hypothesis-driven testing of consensus implementations; 15 new bugs (Raft, EPaxos, HotStuff, BullShark) | The only agent paper found that finds new bugs in distributed systems; protocol logic, not resources | low | S |
| Agentic fuzzing (Park, Yun), Agentic Concolic Execution, FM-Agent | 2026 | Agents as the reasoning engine of fuzzing, concolic execution, Hoare-style verification | Background only | low | S |
| CVE-Genie, PAGENT, DrillAgent, Cve2PoC | 2025–26 | Agents that reproduce known CVEs or generate proofs of vulnerability | Reproduce known defects; at most one sentence | low | S |

### B. LLM + static analysis (our stage 1–2 design)

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **IRIS** — Z. Li, Naik et al. | ICLR '25 (arXiv 2405.17238) | LLM infers taint specifications for CodeQL on Java; CWE-Bench-Java: CodeQL 27 of 120 vs IRIS + GPT-4 55 (v1 said 69) | Direct precedent for "CodeQL + LLM on Java". Low only if CodeQL is presented as an implementation choice (an enumerable search space), with the ablation reported as measured (TODO A12) | low (medium if CodeQL is claimed) | S |
| **LLift** — H. Li et al. | OOPSLA '24 | Static analysis + LLM for use-before-initialization bugs in Linux | Same family | low | M |
| **OpenAnt** | arXiv 2606.19149, 2026 | Static analysis narrows the surface (−97 %), LLM reasoning, adversarial verification, dynamic tests | Same family | low | S |

### C. Resources, configuration and distributed systems

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **gigiprofiler** — Y. Hu, Y.-L. Huang, …, B. Kasikci ("Diagnosing Performance Issues in Application-Defined Resources") | OSDI '26 | LLM semantic inference + static analysis identify application-defined resources (buffer pools, …) and track each request's use of them | Closest systems work: also uses an LLM to find resources in source. It diagnoses performance contention on resources whose limits work; we show the limits do not bound memory and drive nodes to OOM. Snippet text was garbled: read the paper | medium | S |
| **Atropos** — same group | SOSP '25 | Overload control for application-defined resources | Assumes enforceable limits; complementary | low–medium | S (slides) |
| **ScaleLens** — H.-N. Zhu, Ayinmode, Stuardo, Gunawi, Rubio-González ("Understanding and Detecting Scalability Faults in Large-Scale Distributed Systems") | arXiv 2606.11815, 2026 | Study of 444 scalability faults in 10 systems, including an "unbound" category; static + dynamic tool flags 334 fragments with confirmed problematic behaviour in Cassandra, HDFS, Ignite | Overlaps our unprotected-accumulation class. Its faults appear as a scale dimension grows; many of ours are triggered at fixed scale by one client and defeat a limit that exists. Expect "how many of yours would ScaleLens find?" | medium–low | S |
| ScaleCheck — Stuardo et al. | FAST '19 | Scale-dependent loops in cloud systems | Background to ScaleLens | low | S (title) |
| **SPEX** — T. Xu et al. ("Do Not Blame Users for Misconfigurations") | SOSP '13 | Infers configuration constraints from source; 3,800 constraints, 743 misconfiguration vulnerabilities | Our scope is the opposite case: defaults unchanged, the limit is not enforced | low | S |
| ctest ("Testing configuration changes in context") | OSDI '20 | Tests run against configuration changes; 14 unknown bugs | Configuration-change testing; not resource bounds | low | S/M |
| Violet | OSDI '20 | Symbolic execution for specious (slow) configurations | Performance, not memory bounds | low | S |
| PCheck | OSDI '16 | Early detection of configuration errors | Background | low | M |
| **Ciri** ("Configuration Validation with Large Language Models") — Lian et al. | arXiv 2310.09690 | Few-shot LLM configuration validation | Validates user configurations; we never change them | low | S |
| **ConfLogger** | arXiv 2508.20977, 2025 | LLM analysis of configuration-sensitive code in 8 Java systems incl. Hadoop and HBase; infers constraints, adds diagnostic logging | Same systems, LLM on config code; goal is diagnosability, not enforcement | low | S |
| LogConfigLocalizer | arXiv 2404.00640 | LLM localizes configuration errors from logs (Hadoop) | Background | low | S |
| SlsDetector (TOSEM 2026), GenKubeSec | arXiv 2411.00642, 2405.19954 | LLM misconfiguration detection for serverless and Kubernetes | Background | low | S |
| "Rethinking Software Misconfigurations in the Real World" | arXiv 2412.11121 | Empirical study incl. Hadoop and HBase cases | Background for the misconfiguration framing | low | S |

### D. OOM and resource exhaustion

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **Xu et al.**, characteristic study of OOM errors | ISSRE '15 | 276 OOM cases in Hadoop/Spark applications from forums, 123 root-caused | Application (job) OOMs from configuration, skew or user code; ours are daemon OOMs reachable by a client under shipped defaults | low | S |
| **Xu et al.**, MapReduce OOM study + Mprof | JSS '18 | 56 MapReduce OOMs; Mprof diagnoses 23 of 28 | Same as above | low | S |
| **MemLock** | ICSE '20 | Memory-consumption-guided fuzzing of C programs; 15 CVEs | A later fuzzing SoK (arXiv 2405.10220) reports its crashes appear only with an artificially lowered memory limit: the same objection as W1, and the reason we report results at the shipped default heap | low | S |
| SlowFuzz, PerfFuzz | CCS '17, ISSTA '18 | Fuzzing for algorithmic-complexity and performance problems | Background | low | M |
| **AgentDoS** — Luo et al. ("Autonomy Comes with Costs") | USENIX Security '26 | DoS by resource abuse in LLM agents; 36 zero-days, 15 CVEs | Different target (LLM agents); one phrase | low | S |
| Metastable failures — Bronson et al.; Huang et al. | HotOS '21; OSDI '22 | Overload that sustains itself after the trigger is gone | Some of our cases leave the daemon wedged after the trigger stops (for example Hadoop U2: heap pinned for the NameNode's life; U6: RPC service dead afterwards); possible discussion link | low | M |
| Crix (missing-check bugs) | USENIX Security '19 | Detects missing security checks in the Linux kernel | Background for "missing or misplaced checks" | low | M |

### E. Benchmarks and other

| Work | Venue / year | What it does | Relation to us | Threat | Src |
|---|---|---|---|---|---|
| DistDebug-Bench | NeurIPS '26 D&B (arXiv 2611.03523) | 120 real bugs in 11 distributed systems (incl. HBase); agents diagnose known bugs | Shows agents are evaluated on diagnosis, not discovery, in this domain | low | S |
| DDBench | arXiv 2608.14863 | Agentic debugging on 13 distributed systems | Same | low | S |
| CloudRaid | — | Log mining to trigger concurrency bugs in Hadoop, HBase, Cassandra; 8 new bugs | Non-LLM bug finding on the same systems | low | S |

## 3. Positioning suggestions (AI's suggestions; the owner decides)

1. **Make V1–V7 an explicit contribution**: an execution oracle for resource-exhaustion defects (matched controls,
   intervention, shipped budget, heap boundary), set against the crash/sanitizer PoC oracles of AnyPoC, Revelio and the
   like. It is the methodological part no concurrent work has.
2. **Lead with the mechanisms and the lessons, not the count.** 2026 papers report 100+ bugs; ours stand out by the
   finding "limits exist but do not bound memory" and the reasons (per-unit limits never summed, the wrong quantity
   counted, incomplete or regressed fixes). The generic solution decided on 2026-12-10 (TODO A18: fix patterns and a
   node-wide memory accountant) further separates the paper from bug-finding papers.
3. **CodeQL as an implementation detail**: cite IRIS, call it an enumerable search space, report the ablation as
   measured (TODO A12, A13).
4. **Main text favours careless-client cases** (legal workloads), with malicious and forged-input cases grouped: it
   blunts "this is a security issue under an insecure default". Ties to A11's grouping; owner's call.
5. **Prepare an answer to "why not ask a coding agent directly?"** Option: one subsystem, the same model and budget, an
   unguided prompt, then count candidates that pass V1–V7. Owner's call: it costs node time, and the result may favour
   the unguided agent (the framing in point 2 survives that outcome).
6. **Expect reviewers to look for confirmed and fixed counts** (KNighter, AnyPoC report them): covered by O1/O2.

## 4. Open work

- [ ] Read in full and correct the rows of: gigiprofiler, ScaleLens, AnyPoC, IRIS, KNighter (snippet-level facts so far).
- [ ] Second search round: classic distributed-system bug studies; overload and admission control in data systems; Java
      input-validation and missing-check detection; any 2026 work on resource limits in JVM systems.
- [ ] Owner: choose the comparison set and the positioning (TODO O8, second sub-item); then the AI produces BibTeX for
      the chosen works.

## 5. Sources (links used for this list)

- A: [AnyPoC](https://arxiv.org/pdf/2604.11950) · [KNighter](https://yangchenyuan.github.io/files/SOSP25-KNighter.pdf) ·
  [Anthropic zero-days](https://red.anthropic.com/2026/zero-days/) · [Claude Mythos (eWeek)](https://www.eweek.com/news/claude-mythos-vulnerabilities-may-2026/) ·
  [RepoAudit](https://arxiv.org/pdf/2501.18160) ·
  [Code-Augur](https://scispace.com/papers/code-augur-agentic-vulnerability-detection-via-specification-vi8znpdy89mf) ·
  [Revelio](https://scispace.com/papers/revelio-cost-efficient-agentic-memory-safety-vulnerability-wjlirr4sdprz) ·
  [FuzzingBrain V2](https://scispace.com/papers/fuzzingbrain-v2-a-multi-agent-llm-system-for-automated-ct0aw5gqhofv) ·
  [SAILOR](https://scispace.com/papers/guiding-symbolic-execution-with-static-analysis-and-llms-for-bwgy84hth81n) ·
  [AgentFlow](https://scispace.com/papers/synthesizing-multi-agent-harnesses-for-vulnerability-fy33mjwekscd) ·
  [Agora](https://scispace.com/papers/agora-toward-autonomous-bug-detection-in-production-level-1ms6mo4uwtvp) ·
  [CVE-Genie](https://arxiv.org/pdf/2509.01835) · [PAGENT](https://arxiv.org/pdf/2604.07624) · [DrillAgent](https://arxiv.org/html/2602.13574v1) · [Cve2PoC](https://arxiv.org/pdf/2602.05721)
- B: [IRIS](https://arxiv.org/abs/2405.17238v3) · [OpenAnt](https://arxiv.org/pdf/2606.19149)
- C: [gigiprofiler](https://www.usenix.org/system/files/osdi26-hu-yigong.pdf) · [Atropos slides](https://web.eecs.umich.edu/~ryanph/slides/atropos_sosp25_slides.pdf) ·
  [ScaleLens](https://arxiv.org/pdf/2606.11815) · [ScaleCheck](https://ucare.cs.uchicago.edu/pdf/fast19-scaleCheck.pdf) ·
  [SPEX](https://www.eecg.utoronto.ca/~yuan/papers/sosp13-misconfig.pdf) · [ctest](https://arxiv.org/pdf/1905.12195) ·
  [Violet](https://www.usenix.org/node/258903) · [Ciri](https://arxiv.org/pdf/2310.09690) · [ConfLogger](https://arxiv.org/pdf/2508.20977) ·
  [LogConfigLocalizer](https://arxiv.org/pdf/2404.00640) · [SlsDetector](https://arxiv.org/pdf/2411.00642) · [GenKubeSec](https://arxiv.org/pdf/2405.19954) ·
  [Rethinking misconfigurations](https://arxiv.org/pdf/2412.11121)
- D: [Xu et al. ISSRE '15](https://wsdou.github.io/papers/2015-issre-oom.pdf) · [Xu et al. JSS '18](https://wsdou.github.io/papers/2018-jss-oom.pdf) ·
  [MemLock](https://icse2020-memlock.github.io) · [Fuzzing SoK](https://arxiv.org/pdf/2405.10220) ·
  [AgentDoS](https://www.usenix.org/conference/usenixsecurity26/presentation/luo)
- E: [DistDebug-Bench](https://arxiv.org/abs/2611.03523) · [DDBench](https://arxiv.org/pdf/2608.14863) · [CloudRaid](https://lujie.ac.cn/files/papers/CloudRaid.pdf)
