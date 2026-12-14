# Related work — candidate list (TODO O8, W9)

*Written 2026-12-10 by the AI from one round of paper search; revised the same day after a second round (five closest
papers read in full, three new search topics) and a third (four more papers read in full); round 4 on 2026-12-12. For the owner's choice of what to compare and how to position the paper
(TODO O8, second sub-item). Not paper text.* What the owner decides goes to PAPER-PLAN §6; what is cited goes to the
paper's bibliography once chosen.

## 0. How this list was made, and how far to trust it

- **Round 1 (2026-12-10):** web search (standard and extended), SciSpace and OpenAlex. Queries: LLM agents finding bugs
  in distributed systems; LLM + CodeQL / static analysis; resource-exhaustion and memory-DoS detection; LLM configuration
  validation and constraint inference; OOM studies of data-parallel systems; agentic vulnerability discovery with
  execution-based validation; limit / unbounded-resource bugs in cloud systems.
- **Round 2 (2026-12-10):** (a) gigiprofiler, ScaleLens, AnyPoC, IRIS and KNighter read in full, each by a fresh agent
  (page-cited reports; rows corrected below); (b) three new searches: classic empirical studies of distributed-system
  bugs; overload, admission control and memory accounting; missing-check detection and resource-exhaustion DoS in
  Java. Venues and authors of new rows were checked against OpenAlex or the publisher's page.
- **Round 3 (2026-12-10):** DR.D, VulCloud, Retro and SafeLoad read in full, each by a fresh agent; SmartConf's HB3813
  experiment setup and the year of Xu et al.'s JSS paper checked.
- **Round 4 (2026-12-12):** a gap check against the shortlist and the §8 draft; cDep, "Too many knobs" and FaultLine
  read in full by fresh agents (cDep from the author-hosted copy); industry sources (Big Sleep, AIxCC, HTTP/2
  advisories, Rapid Reset, JEP 290) checked against primary pages; other new rows checked against OpenAlex or Crossref.
- **Source column:** **F** = full text read (rounds 2–4; for Atropos, ITask, SmartConf, CBS, Yuan et al., Xu et al. ISSRE '15,
  Ghanavati et al., COS and OmegaGen only the relevant sections) · **S** = abstract, snippet or program page (numbers as
  the authors report them; not checked against the full text) · **D** = vendor documentation, JIRA or project blog ·
  **M** = the AI's own knowledge, not checked. Before an S or M row is used in the paper text, read the paper.
- **Threat** = how much the work weakens a claim of ours if a reviewer brings it up: **high** (could pre-empt a
  contribution), **medium** (raises the bar or forces a direct comparison), **low** (cite and distinguish in a phrase).
- **What round 2 changed** (details in the rows):
  - KNighter reports **30** CVEs, not 16. AnyPoC's oracle is not a fixed crash/sanitizer check: an LLM picks a binary
    signal per report. IRIS's "v1 said 69" is a v1-abstract figure only; cite v3 / ICLR numbers.
  - ScaleLens is **accepted to IEEE TSE** (arXiv comment; DOI 10.1109/tse.2026.3710096). Its "334 confirmed" are code
    fragments the authors inspected, not runtime failures; developers confirmed 5 of 27 reports.
  - gigiprofiler drops to **low**: C/C++ only, diagnoses already-reproduced slowdowns, no OOM, configuration or JVM.
  - New **high**-threat rows: **SmartConf** (ASPLOS '18; HBase's count-based RPC queue limit OOMs at both its old and
    patched default), **DR.D** (USENIX Security '25; client-driven OOM DoS in Java web containers), and, for the fix
    proposal (TODO A18), **ITask** (SOSP '15) and the production byte accountants (Elasticsearch parent circuit
    breaker, Kafka KIP-72, Cassandra native-protocol bytes-in-flight limit). **Atropos** rises to medium–high.
  - No paper was found that treats "a documented limit that does not bound memory" as a defect class, in a study or a
    tool. Recheck ScaleLens for a newer version before submission.
- **What round 3 changed:**
  - **DR.D** drops from high to **medium–high**: it overlaps our accumulation class, but its model assumes a capacity
    check prevents exhaustion, it validates at a 2 GB heap with hand-enabled handlers, and it is malicious-client only.
  - **VulCloud** drops to **low**: a security study (rejected preprint) with only 4 OOM cases; its "Memory" category is
    memory corruption.
  - **Retro** does **not** track memory (it rate-limits CPU, disk, network, locks, thread pools, queues; memory is a
    stated limitation): it does not pre-empt a byte accountant. **SafeLoad** is ML prediction and rerouting in a C++
    OLAP engine: low.
  - SmartConf's HB3813 OOM is against a 495 MB memory constraint on an old HBase (JVM 1.7); Xu et al.'s JSS paper is
    2017.
- **What round 4 added:**
  - **cDep** (medium): the closest work on multi-parameter constraints, but it only finds dependencies written in docs
    or code, 517 of 521 are pairwise, and it excludes memory and other resource constraints by design (§4.5.2). Our
    convergence is an unwritten sum against the heap, which is not a parameter.
  - **"Too many knobs"**: support for "deployments run defaults" (most parameters are kept at default by most users;
    17.5–53.3 % of configuration errors come from keeping a default), with limits: no Hadoop usage data, no breakdown
    for memory parameters.
  - **FaultLine** (low) and **PoC-Gym** (abstract only): LLM proof-of-vulnerability generation for Java; FaultLine's
    oracle is one non-zero exit and it does not check the fixed version; PoC-Gym finds many "runtime-valid" PoCs
    invalid on inspection. Both support V1–V7.
  - Industry precedents of limits that count the wrong quantity (group I): the 2019 HTTP/2 advisories, Rapid Reset,
    JEP 290 filters off by default, Thrift CVE-2020-13949. Context for "AI finds bugs": Big Sleep, AIxCC.
  - Apache Thrift's memory CVE is **CVE-2020-13949**, not CVE-2019-0205 (an endless loop).

## 1. Must cite and compare (shortlist)

| Work | Why it must be compared |
|---|---|
| SmartConf (ASPLOS '18) | Already shows, in HBase, that a count-based queue limit at its shipped default does not prevent OOM. Must be addressed head-on: theirs is a tuning trade-off fixed by a controller; ours is client-reachable OOM through three mechanisms across three systems, run-verified |
| ScaleLens (IEEE TSE 2026) | Same systems; its "unbound-persistent" category (queues and caches growing to OOM) overlaps our unprotected accumulation. Separate scale-driven faults from fixed-scale, client-driven defects that defeat a limit that exists |
| DR.D (USENIX Security '25) | Same threat shape (a client drives a Java server to OOM by accumulation), in web containers; 17 CVEs. Its model assumes a capacity check prevents exhaustion ("Context-Constrained"), the opposite of our finding |
| AnyPoC (2026) | Same shape as stage 5 → phase 2 (LLM report, then execution); 108 developer-confirmed bugs set the bar for W3; its binary LLM-chosen oracle is the contrast for V1–V7 |
| KNighter (SOSP '25) | LLM-for-bug-finding at a SIGOPS venue; 77 confirmed bugs, 30 CVEs; needs a prior fix of the same pattern |
| Anthropic Frontier Red Team zero-days (2026) | Makes "an AI agent found N new bugs" not new by itself |
| IRIS (ICLR '25) | LLM + CodeQL on Java: our stage 1–2 design has a direct precedent |
| Atropos (SOSP '25) | Newest overload work; covers memory pools and one heap-exhaustion case; assumes the resources it traces are bounded |
| ITask (SOSP '15) + Elasticsearch circuit breakers, Kafka KIP-72, CASSANDRA-15013; JRes (OOPSLA '98) and the JDK direct-memory budget (added 2026-12-11) | Only if the paper proposes the node-wide memory accountant (TODO A18): node-wide or byte-based admission already exists in research and in production; JRes already charges at allocation and credits on GC (§2 G, round 4) |
| CBS (SoCC '14) and Yuan et al. (OSDI '14) | The canonical bug studies of our exact systems; CBS already advises "know your limits and reject requests", and Yuan et al. count exhaustion as rare and never catastrophic |
| cDep (ESEC/FSE '20) | Multi-parameter configuration constraints in the Hadoop stack; a reviewer may ask whether convergence is a "configuration dependency". It is not: cDep only finds stated dependencies and excludes memory constraints (§4.5.2) |
| SPEX (SOSP '13) | Constraints inferred from source; the contrast "do not blame users — even the defaults do not bound memory" |
| Xu et al., OOM study (ISSRE '15, JSS) | The only OOM-specific study in the Hadoop ecosystem (application OOMs, not daemon OOMs) |

gigiprofiler (OSDI '26), on the round-1 shortlist, is now a one-phrase citation (row C).

## 2. Candidates by group

### A. LLM agents that find bugs and validate them by execution

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **AnyPoC** — Z. Zhao, C. Yang, W. Wang, Y. Yang, Z. Zhang, L. Zhang (UIUC) ("AnyPoC: Universal Proof-of-Concept Test Generation for Scalable LLM-Based Bug Detection") | arXiv 2604.11950 (v2, Jul 2026; no venue named) | Analyzer, PoC generator, and an independent evidence checker that re-runs the PoC in a fresh workspace without the generator's context, plus a self-evolving knowledge base. The checker (an LLM) picks the signal per report, e.g. a sanitizer crash or a trace difference; verdict valid / invalid. Reports come from a commit-pattern reporter "following KNighter" (same group). 12 C/C++/Rust/JS systems (Chromium, Firefox, LLVM, Hermes, OpenSSL, FFmpeg, Wasmtime, Redis, SQLite, FreeType, QuickJS, Memcached), one Docker image each. ~2,700 candidate reports → 121 new bugs, 108 confirmed, 92 fixed, 46 PoCs adopted as regression tests. On 192 labelled reports it rejects 85–96 % of false reports (plain agents 4–15 %) but also ~30 % of true ones; $2.61–5.02 per report | Closest "LLM report → execution validation" pipeline. Its oracle is binary and chosen by the LLM, judged once on one host: no frozen prediction of usage against capacity, no matched controls or intervention, no shipped-default heap. No OOM or capacity bugs (its 13 "resource leaks" are not explained), no Java, no multi-daemon cluster. An OOM verdict that changes with heap size does not fit a valid/invalid PoC | medium | F |
| **FaultLine** — V. Nitin, B. Ray, R. Zilouchian Moghaddam ("FaultLine: Automated Proof-of-Vulnerability Generation Using LLM Agents") | arXiv 2507.15241, 2025 (no venue found; artifact repo named icse-26) | Three-stage agent (Claude 3.7 Sonnet): source-to-sink data-flow reasoning, branch and input-condition reasoning, then a PoV test with a Docker build/run feedback loop. Reproduces **known** CVEs: 100 (70 from CWE-Bench-Java, 30 PrimeVul C/C++), CWE-22/78/79/94 only; 16/100 correct vs 9 for CodeAct 2.1; caps of $5 and 40 min per CVE. Success = one run exiting non-zero on the vulnerable commit, a fix-method coverage hit, and manual CWE criteria; it does not check that the test passes on the fix (§7) | Also agents for flow and path reasoning with execution, in Java. But known bugs, single process, no resource-exhaustion CWEs, and a one-run oracle; an OOM verdict depends on the budget | low | F |
| **PoC-Gym** — D. Gezgin, A. Das, S. Kim, Z. Huang, N. Stojkovic, C. Wang ("PoC-Gym: Towards More Reliable LLM-Assisted Proof-of-Concept Exploit Generation") | arXiv 2602.04165 (v3, Sep 2026; no venue named) | An agent (Claude Code with Sonnet 4; Codex with GPT-5 or gpt-oss-20b) writes one Java PoC per run for 20 CVEs from CWE-Bench-Java (CWE-22/78/79/89/94), optionally guided by IRIS-style CodeQL taint traces and AspectJ trace-coverage feedback (up to 10 iterations). "Runtime-valid" = exit code 0, prints `[VULN]`, and (with traces) hits the trace's sink (Eq. 3, p. 3); "post-hoc valid" = the trace also reaches the ground-truth vulnerable method (Eq. 4). 116 runtime-valid of 338 runs → 65 post-hoc valid, "44% … do not reach the real vulnerability sink" (p. 8); 12 of 20 CVEs covered. Argues that "printed markers, generated files, or runtime side effects" may not imply triggering (p. 1). One run per configuration, no controls, never runs the PoC on the fixed version; post-hoc-valid PoCs were not inspected by hand | Independent evidence that a run's success signal is not enough: supports matched controls and interventions in V1–V7. A reviewer may say it already separates runtime from ground-truth validation; ours adds frozen predictions, repeated runs, controls and interventions. No resource-exhaustion CWEs. §8 sentence corrected after the full read (atc27-paper `5040cc9`): its check needs a successful exit, not FaultLine's error exit | low–medium | F |
| **KNighter** — C. Yang, Z. Zhao, Z. Xie, H. Li, L. Zhang ("KNighter: Transforming Static Analysis with LLM-Synthesized Checkers") | SOSP '25 | An LLM (o3-mini) turns one Linux bug-fix patch into a Clang Static Analyzer checker: pattern analysis → plan → implementation with compile repair → static validation (flags the pre-patch code, not the post-patch code) → kernel-wide scan with LLM triage and refinement. 61 commits in 10 classes (memory safety, concurrency, API misuse) → 37 plausible checkers; FP rate 32.2 %; ~$0.24 per commit. 92 new Linux bugs, 77 confirmed, 57 fixed, **30 CVEs**; none found by Smatch | Carries a syntactic pattern from one earlier patch to new call sites; C / Linux only; no resource-exhaustion or limit-check class; validation static or by developers. Our defects are semantic enforcement gaps in Java with no earlier patch of the same pattern, verified by runs. Its own limit: "static analysis inherently struggles with precise value determination" (p. 9) | low–medium | F |
| **Anthropic Frontier Red Team** — Claude Opus 4.6 zero-days; Claude Mythos Preview | report, Feb 2026; press, May 2026 | > 500 validated high-severity vulnerabilities in 25 open-source projects; Mythos: 23,019 flagged (severity a projection) | Not a paper; cite as context. Supports PAPER-PLAN §6.0: the pipeline cannot be the headline | medium | S |
| Google **Big Sleep**; DARPA **AIxCC** | Project Zero blog, Nov 2024; DARPA news, Aug 2025 | Big Sleep (Project Zero + DeepMind): an exploitable SQLite stack-buffer underflow, "the first public example of an AI agent finding a previously unknown exploitable memory-safety issue"; a later count of 20 bugs is press-only. AIxCC finals: 54 of 63 planted vulnerabilities found, 43 patched; 18 real zero-days (6 C, 12 Java); winner Team Atlanta | Same role as the Red Team report: AI bug finding is not new by itself; targets are memory safety and injection, not limits | low | D |
| **RepoAudit** | arXiv 2501.18160 (venue M: ICML '25) | Repository-level auditing agent (initiator, explorer, validator on path conditions), Claude 3.5 Sonnet; NPD, memory leak, UAF in 15 projects; 19 new bugs, precision 78.43 % | C memory-safety bug classes; validation by path-condition reasoning, not runs | low | S |
| **Code-Augur** — Luo, Zafar, Wolff et al. | 2026 | Agent states its security assumptions as in-source assertions, then falsifies them at runtime by guided fuzzing; 22 new vulnerabilities | Closest in spirit to frozen predictions falsified by runs; its predictions are input assumptions in C, ours are quantities (usage U against capacity K) checked on a multi-daemon cluster | low–medium | S |
| **Revelio** | 2026 | Agentic memory-safety detection; proof-of-vulnerability checked by a sanitizer; 19 new vulnerabilities | Sanitizer oracle; no analogue for resource exhaustion | low | S |
| **FuzzingBrain V2** | 2026 | Multi-agent discovery and reproduction; 29 zero-days | Same as above | low | S |
| **SAILOR** — Shafiuzzaman et al. | 2026 | Static analysis + LLM-built symbolic-execution harnesses; 379 memory-safety vulnerabilities | Same as above | low | S |
| **AgentFlow** ("Synthesizing Multi-Agent Harnesses for Vulnerability Discovery") | 2026 | DSL for multi-agent harnesses; 10 Chrome zero-days; harness choice alone changes success several-fold | Useful for the portability claim: one harness design carried across three systems | low | S |
| **Agora** — X. Liu et al. | 2026 | Multi-agent, hypothesis-driven testing of consensus implementations; 15 new bugs (Raft, EPaxos, HotStuff, BullShark) | The only agent paper found that finds new bugs in distributed systems; protocol logic, not resources | low | S |
| **WASABI** — Stoica et al. | SOSP '24 | Retry bugs in distributed systems, found with LLM-informed tooling | Relevant to the method (LLM in a systems bug-finding tool), not to the findings | low | S |
| Agentic fuzzing (Park, Yun), Agentic Concolic Execution, FM-Agent | 2026 | Agents as the reasoning engine of fuzzing, concolic execution, Hoare-style verification | Background only | low | S |
| CVE-Genie, PAGENT, DrillAgent, Cve2PoC | 2025–26 | Agents that reproduce known CVEs or generate proofs of vulnerability | Reproduce known defects; at most one sentence | low | S |
| Libro — Kang, Yoon, Yoo ("Large Language Models are Few-shot Testers"); Mu et al. ("Understanding the Reproducibility of Crowd-Reported Security Vulnerabilities") | ICSE '23; USENIX Security '18 | LLM reproduction of bug reports as tests; most crowd-reported vulnerabilities are hard to reproduce from their reports | Background for why we reproduce every case under a fixed protocol | low | S |

### B. LLM + static analysis (our stage 1–2 design)

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **IRIS** — Z. Li, S. Dutta, M. Naik ("IRIS: LLM-Assisted Static Analysis for Detecting Security Vulnerabilities") | ICLR '25 (arXiv 2405.17238v3) | CodeQL lists candidate APIs; an LLM labels CWE-specific taint sources and sinks, which become predicates in a custom CodeQL taint query; a second LLM pass classifies each reported path as true or false positive. CWE-Bench-Java: 120 validated CVEs in Java libraries, CWE-22/78/79/94, avg. 300 KLOC. CodeQL detects 27, IRIS + GPT-4 55 (avg. FDR 84.8 % vs 90.0 %); 4 new vulnerabilities in 30 latest-version projects. "Detected" = a reported path passes the fix location; nothing is executed | Closest in mechanics: LLM + CodeQL over a whole Java repository; it claims to be "among the first" to combine LLMs with static analysis for whole-project detection (p. 10), so we should not claim CodeQL + LLM as new. It targets taint-flow CWEs (no CWE-400/770/789, no Hadoop / Cassandra / HBase) and checks statically; capacity defects "cannot be modeled by simple taint dataflows" (its own phrase for its misses, p. 22) | low (medium if CodeQL + LLM is claimed) | F |
| **LLift** — H. Li et al. | OOPSLA '24 | Static analysis + LLM for use-before-initialization bugs in Linux | Same family | low | M |
| **OpenAnt** | arXiv 2606.19149, 2026 | Static analysis narrows the surface (−97 %), LLM reasoning, adversarial verification, dynamic tests | Same family | low | S |
| Argus; VulnLLM-R | arXiv 2604.06633; 2512.07533 | LLM agents with CodeQL; some zero-days | Same family | low | S |
| LLMDFA — C. Wang et al. | NeurIPS '24 | LLM-driven dataflow analysis | Same family as IRIS | low | S |
| CodeQL standard Java suite | docs | Has `uncontrolled-allocation-size` queries for C/C++, Go and Rust but **none for Java**; Java has only thread-resource-abuse, resource-leak and ReDoS queries | Off-the-shelf static analysis does not cover our class in Java (supports building our own queries) | — | D |

### C. Resources, configuration and distributed systems

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **SmartConf** — S. Wang, C. Li, H. Hoffmann, S. Lu et al. ("Understanding and Auto-Adjusting Performance-Sensitive Configurations") | ASPLOS '18 | Study of 80 patches and 54 user posts on performance-sensitive configurations in Cassandra, HBase, HDFS, MapReduce: about half guard hard limits such as OOM, and almost half of the patches fix bad defaults. Case HB3813: HBase's `ipc.server.max.queue.size` (a count) OOMs at its old default 1000 and still at the patched 100. Then a control-theoretic runtime that adjusts such configurations | The clearest prior evidence, in our own systems, that a count-based limit at its shipped default does not bound memory. Their frame is a throughput-vs-OOM tuning trade-off fixed by a controller, not a client-reachable defect; one example, not a study of enforcement. We show convergence, bypass and accumulation across three systems, find new cases, and verify by runs. Their HB3813 run is an old HBase on JVM 1.7 in small VMs against a 495 MB "hard memory-consumption constraint" (no `-Xmx` stated; their default goal is "the JVM heap size"), so the W1 objection applies to them too | **high** | F |
| **ScaleLens** — H.-N. Zhu, G. Ayinmode, C. A. Stuardo, H. S. Gunawi, C. Rubio-González ("Understanding and Detecting Scalability Faults in Large-Scale Distributed Systems") | IEEE TSE 2026 (arXiv 2606.11815) | Manual study of 444 JIRA scalability faults (latent at small scale, appear as load, data, cluster size or failures grow) in 10 Java systems incl. Cassandra 67, HDFS 105, HBase 36, YARN 20. 4 root-cause categories / 11 anti-patterns; **unbound** 103 (23.2 %): temporary 38 and persistent 44 (memory growth → OOM or GC), OS resources 21. Tool: bytecode instrumentation under hand-written scaling workloads finds loops whose iteration count grows with a dimension; CodeQL slicing checkers match anti-patterns. 36 of 55 known faults (4.2× SFind); on Cassandra 4.1, HDFS 3.4, Ignite 2.16 flags 334 fragments with anti-patterns (author-inspected iteration-count plots; 35 set aside as necessary serialization cost); 27 reported, 5 developer-confirmed, none fixed | Closest taxonomy to our unprotected accumulation (e.g. CASSANDRA-15013 response queue). But it is defined by scale dependence, measures iteration counts not memory, flags any growing container whether or not a limit exists, ignores configuration and defaults, and verifies by inspection, not cluster runs. It calls scale-independent design flaws "orthogonal" (p. 11). We study documented limits that fail to bound memory at fixed scale under shipped defaults | **medium–high** | F |
| **gigiprofiler** — Y. Hu, Y.-L. Huang, H. Zheng, Y. Liu, D. Xie, B. Kasikci ("Diagnosing Performance Issues in Application-Defined Resources") | OSDI '26 | Profiler for slowdowns caused by app-managed resources (buffer pools, caches, UNDO/WAL logs, queues, thread pools). An LLM (GPT-4o) proposes resources and WAIT/ACQUIRE/USE/RELEASE events from names, comments and docs; LLVM taint checks validate them; an LLVM pass instruments them; a reproducing workload is traced and six pathologies classified (contention, inefficient policy, insufficient allocation, inconsistent state, unbounded growth, leak). Root cause ranked 1st in 15/15 reproduced issues (perf 5, PCatch 5, Perspect 4) in MySQL, MariaDB, PostgreSQL, Apache, llama.cpp; 2 new MariaDB bugs; 13.6 % event FP; 3.7 % overhead | Closest in method (LLM + static analysis to find app-level buffers and queues). But it diagnoses an already-reproduced performance symptom, treats pools as fixed-capacity, and never asks whether a configured limit bounds memory; no OOM, configuration, JVM or distributed data systems | low | F |
| **Atropos** — Y. Hu, Z. Zhang, …, B. Kasikci, P. Huang ("Mitigating Application Resource Overload with Targeted Task Cancellation") | SOSP '25 | Traces application resources (locks, queues, memory pools and caches) per request through get/free/wait APIs and cancels the culprit request. 6 apps (MySQL, PostgreSQL, Apache, Elasticsearch, Solr, etcd); 16 real cases, one an Elasticsearch nested aggregation that exhausts the heap; ~50 LOC to integrate per app | Its goal is latency SLOs under contention, not crash-freedom; memory is counted per pool, not node-wide bytes; it assumes the resources it traces are bounded and does not ask whether configured limits hold. None of our systems. Same group as gigiprofiler | medium–high | F |
| **pBox** — Y. Hu, G. Huang, P. Huang | SOSP '23 | Intra-application performance isolation for virtual resources; mitigates 15 of 16 cases (MySQL, PostgreSQL, Apache, Memcached, Varnish) | Interference, not exhaustion; "does not enforce resource quotas" | low–medium | S |
| ScaleCheck — Stuardo et al.; "Scalability Bugs" (HotOS '17) | FAST '19 | Scale-dependent loops in cloud systems, reproduced at up to 512 nodes on one machine; 4 new bugs in Cassandra and HDFS | Background to ScaleLens; scale-driven | low | S |
| **SPEX** — T. Xu et al. ("Do Not Blame Users for Misconfigurations") | SOSP '13 | Infers configuration constraints from source; 3,800 constraints, 743 misconfiguration vulnerabilities | Our scope is the opposite case: defaults unchanged, the limit is not enforced | low | S |
| **cDep** — Q. Chen, T. Wang, O. Legunsen, S. Li, T. Xu ("Understanding and Discovering Software Configuration Dependencies in Cloud and Datacenter Systems") | ESEC/FSE '20 | Manual study of 521 dependencies stated in docs, in 16 Hadoop-stack and OpenStack systems (control 263, value relationship 163, default value 56, behavioral 23, overwrite 16); 517 of 521 involve one other parameter. cDep: static taint "coloring" over Java bytecode (Soot) plus code patterns on 8 Hadoop-stack systems: 723 true dependencies, 448 new, recall 87.9 %, 6.0 % FP. Resource constraints against memory, CPU, ports are excluded ("Resource competition is difficult to capture … we do not consider them", §4.5.2, p. 7); no check of shipped defaults; no OOM | Closest work on multi-parameter constraints (even a three-term sum bound, Fig. 1c). Our convergence is a sum that neither code nor docs state, against the heap, which is not a parameter; cDep cannot express it, and it has no bypass notion | medium | F |
| **Too many knobs** — T. Xu, L. Jin, X. Fan, Y. Zhou, S. Pasupathy, R. Talwadker ("Hey, You Have Given Me Too Many Knobs! …") | ESEC/FSE '15 | Real settings of many thousands of customers of a commercial storage system plus 168 Apache and 260 MySQL files: only 6.1–16.7 % of parameters are changed from default by most users, 23–33 % by no user, up to 54.1 % by fewer than 1 %; 17.5–53.3 % of configuration errors (Hadoop 30 %) come from keeping a default that does not fit the environment | Supports "deployments run shipped defaults, and defaults cause failures". Limits: Hadoop excluded from the settings data (too little), no breakdown for memory parameters, and default-caused errors involved knobs some users do tune | low (supporting) | F |
| Yin et al. ("An Empirical Study on Configuration Errors in Commercial and Open Source Systems"); Xu & Zhou ("Systems Approaches to Tackling Configuration Errors: A Survey") | SOSP '11; ACM CSUR '15 | Classic configuration-error study; survey of the field | Cite with SPEX: our defects need no configuration error | low | S |
| Configuration evolution — Zhang, He, Legunsen, Li, Dong, Xu ("An Evolutionary Study of Configuration Design and Implementation in Cloud Systems") | ICSE '21 | 10 of 32 numeric default changes were made to fix production failures | Supports "defaults matter" | low–medium | S |
| "How Do Fixes Become Bugs?" — Z. Yin, D. Yuan, Y. Zhou, S. Pasupathy, L. Bairavasundaram | ESEC/FSE '11 | Study of incorrect fixes in OS and open-source code | Context for our lesson of incomplete or regressed fixes (§4, not §8) | low | S |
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
| **DR.D** — K. Lian, L. Zhang, H. Zhao, Y. Cao, Y. Liu, F. Sun, Y. Zhang, M. Yang ("Careless Retention and Management: Understanding and Detecting Data Retention Denial-of-Service Vulnerabilities in Java Web Containers") | USENIX Security '25 | Static taint analysis (Soot) plus a random-forest classifier of long-lived classes finds attacker request data retained in long-lived collections; exploitability rated statically by value space, size checks and lifespan. Tomcat, Jetty, Undertow, Resin: 145 candidates, 63 validated by hand, 28 verified → 25 zero-days, 17 CVEs, 55.6 % FP. 14 of the 25 have a per-request size cap (4–200 KB) that does not bound the retained total; 5 of 7 time-limited ones retain forever by default. OOM shown on 4 clouds from one desktop, with the heap **set to 2 GB**; handlers deployed and configured by hand (many are off by default); ~1.5 M IPs run a potentially vulnerable version (Shodan, version match only) | Closest prior work on remotely triggered heap exhaustion in Java servers; "per-request cap, unbounded count" overlaps our unprotected accumulation. Differs: web containers, not distributed data systems; malicious clients only; no convergence class, and bypass only anecdotal; its model treats a capacity check as preventing exhaustion ("When capacity limits are in place for data retention operations, attackers cannot exhaust the web container's memory resources", p. 9), the opposite of our finding; validated at 2 GB, not the shipped heap, without controls or interventions | medium–high | F |
| **Xu et al.**, "Experience Report: A Characteristic Study on Out of Memory Errors in Distributed Data-Parallel Applications" | ISSRE '15 | 276 OOM cases in Hadoop/Spark applications from forums, 123 root-caused: 12 % from data buffered by the framework ("hard to configure the right memory quota"), 37 % unexpectedly large runtime data, 64 % user code (causes overlap) | The only OOM-specific study in this ecosystem; application (job) OOMs from configuration, skew or user code. Ours are daemon OOMs reachable by a client under shipped defaults | medium | F |
| **Xu et al.**, "Characterizing and diagnosing out of memory errors in MapReduce applications" + Mprof | JSS 2017 (DOI 10.1016/j.jss.2017.03.013) | 56 MapReduce OOMs; Mprof diagnoses 23 of 28 | Same as above | low | S |
| **VulCloud** — J. Lu, L. Li ("Understanding Real-World Vulnerabilities in Distributed Cloud Systems") | ChinaXiv 202505.00096, 2025 (not peer-reviewed; ChinaXiv lists it as rejected by a conference; references end 2021) | 243 security vulnerabilities (168 CVEs since 2012 + 75 issues found by security keywords) in 16 systems, 39 of them in HDFS, HBase, YARN, MapReduce; no Cassandra. Root causes: input validation 83, information flow 70, authorization 47, authentication 22, fault tolerance 21. 47 (19.5 %) cause DoS, "commonly due to insufficient input validation", with no further breakdown. OOM: only 4 cases (large input files); its "Memory" input category (30) is memory corruption, not exhaustion. 49 of 109 reproduced cases need "specific configurations" (default vs non-default not distinguished). No tool, no new bugs | Security study (confidentiality, integrity, access control); DoS is only an impact count; no limits or defaults. Same group as MPChecker | low | F |
| **LeakHunter** — Zhan, He, Ming, Peng, Fu ("Exposing Resource-Exhaustion DoS Vulnerabilities with Leak-Oriented Minimum Path Covers") | USENIX Security '26 | LLM + static detection of resource leaks in Java; 67 leaks, 15 confirmed | Non-heap handles (file descriptors, sockets), not heap OOM | medium | S |
| **HotFuzz** — Blair, Mambretti, …, Egele | NDSS '20; TOPS '22 | Micro-fuzzing of Java methods for algorithmic-complexity DoS; the TOPS version adds spatial (memory) DoS | Library-method level; ours is whole-daemon, protocol-reachable, run on clusters | medium | S |
| Badger (ISSTA '18), Kelinci (CCS '17 poster), Zest/JQF (ISSTA '19), PerfFuzz (ISSTA '18), Singularity (FSE '18), WISE (ICSE '09), SPF-WCA (ICST '17), SlowFuzz (CCS '17) | as listed | Worst-case and complexity input generation, mostly Java | CPU or path cost on small programs, not heap growth across daemons | low | S |
| **MemLock** | ICSE '20 | Memory-consumption-guided fuzzing of C programs; 15 CVEs | A fuzzing SoK (arXiv 2405.10220) reports its crashes appear only with an artificially lowered memory limit: the same objection as W1, and the reason we report results at the shipped default heap | low | S |
| Evil Pickles — Dietrich et al.; ODDFuzz (S&P '23); JDD | ECOOP '17; 2023– | Java deserialization bombs (heap, stack, CPU); gadget-chain finding (mostly RCE) | Java memory DoS via crafted input, library level | low–medium | S |
| **Ghanavati et al.** ("Memory and resource leak defects and their repairs in Java projects") | EMSE '20 | 491 leak defects in 15 Java projects incl. Cassandra, Hadoop, HBase; memory leaks 54.3 % of Cassandra's | Leaks are lost references; ours are live, retained allocations that limits fail to bound | low | F |
| Resource Leak Checker (ESEC/FSE '21; OOPSLA '23); LeakChecker (CGO '14); low-utility data structures (PLDI '10); Cachetor (FSE '13); Toddler (ICSE '13); JVM bloat (Nguyen et al., TOSEM '17) | as listed | Leak and bloat detection in Java | Benign-run inefficiency, not client-driven growth past a limit; Nguyen et al. is context for "the wrong quantity is counted" (object overhead vs payload) | low | S |
| PerfBlower — L. Fang, L. Dou, G. Xu | ECOOP '15 | Amplifies memory-related performance problems in Java tests so they become visible | Testing aid for memory problems; not limits | low | S |
| **AgentDoS** — Luo et al. ("Autonomy Comes with Costs") | USENIX Security '26 | DoS by resource abuse in LLM agents; 36 zero-days, 15 CVEs | Different target (LLM agents); one phrase | low | S |
| **Metastable failures** — Bronson et al.; L. Huang et al. ("Metastable Failures in the Wild") | HotOS '21; OSDI '22 | Overload that sustains itself after the trigger is gone; 22 incidents from 11 organizations; GC as an amplifier | Some of our cases leave the daemon wedged after the trigger stops (for example Hadoop U2: heap pinned for the NameNode's life; U6: RPC service dead afterwards); possible discussion link | low–medium | S |
| Gray failure — P. Huang et al. | HotOS '17 | Failures seen differently by the system and its clients | Our wedged-but-alive daemons after an OOM are a case; one phrase in the discussion | low | S |

### E. Benchmarks and other

| Work | Venue / year | What it does | Relation to us | Threat | Src |
|---|---|---|---|---|---|
| DistDebug-Bench | NeurIPS '26 D&B (arXiv 2611.03523) | 120 real bugs in 11 distributed systems (incl. HBase); agents diagnose known bugs | Shows agents are evaluated on diagnosis, not discovery, in this domain | low | S |
| DDBench | arXiv 2608.14863 | Agentic debugging on 13 distributed systems | Same | low | S |
| CloudRaid | — | Log mining to trigger concurrency bugs in Hadoop, HBase, Cassandra; 8 new bugs | Non-LLM bug finding on the same systems | low | S |
| Mallory (CCS '23); Legolas (NSDI '24) | as listed | Greybox fuzzing of distributed systems (22 bugs, 6 CVEs); fault injection on HDFS, HBase, Cassandra (20 bugs) | Consensus and partial-failure bugs, not memory | low | S |

### F. Empirical studies of distributed-system bugs (round 2)

| Work | Venue / year | What it finds | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **CBS** — Gunawi, Hao, Leesatapornwongsa et al. ("What Bugs Live in the Cloud? A Study of 3000+ Issues in Cloud Systems") | SoCC '14 | 21,399 issues reviewed, 3,655 vital, in Hadoop MapReduce, HDFS, HBase, Cassandra, ZooKeeper, Flume. Space and load issues 4 % each. Mentions large user queries causing server OOM ("users must break large queries") and a "beyond limit" pattern; advises systems to "know their limits and reject requests" | The canonical study of our systems; names client-caused server OOM as anecdote and advice. We show that the limits exist, are documented, and still fail, and why | medium | F |
| **Yuan et al.** ("Simple Testing Can Prevent Most Critical Failures") | OSDI '14 | 198 user-reported failures in Cassandra, HBase, HDFS, MapReduce, Redis; resource leak / exhaustion 5 of 198, none catastrophic | Prior studies see exhaustion as rare and benign; ours are client-reachable defects that kill daemons. Frames the gap | low–medium | F |
| **COS** — Gunawi et al. ("Why Does the Cloud Stop Computing?") | SoCC '16 | 597 outages of 32 services; load 9 %, configuration 10 %; memory leaks under heavy load, "memory overflow caused by backlogged threads" | Service-level, no code-level cause; motivation | low–medium | F |
| TaxPerf — Li, Zhang, Lu, Gunawi, Gu et al. ("Performance Bug Analysis and Detection for Distributed Storage and Computing Systems") | ACM TOS '23 | 99 performance bugs in Cassandra, HBase, HDFS, MapReduce, ZooKeeper, with a resource root-cause category | Performance, not OOM; check its resource share before citing | low–medium | S |
| OmegaGen — Lou, Huang, Smith ("Understanding, Detecting and Localizing Partial Failures in Large System Software") | NSDI '20 | 100 partial failures in ZooKeeper, Cassandra, HDFS, Apache, Mesos; 71 % triggered by production-only conditions; has a resource-leak category | Watchdogs could detect our OOMs, not prevent them | low | F |
| eBugs — Chen, Dou, Jiang, Qin | ASE '19 | 210 exception-related bugs in cloud systems, incl. "out of resource" | Adjacent | low | S |
| Limplock — Do et al. | SoCC '13 | Slow hardware ("limpware") in scale-out systems; unbounded queues in HDFS, HBase, Cassandra | Hardware trigger, not client | low | S |
| Orthogonal bug classes: TaxDC (ASPLOS '16), network partitions (Alquraan et al., OSDI '18, 136 failures), crash recovery (Gao et al., ESEC/FSE '18), upgrade failures (Zhang et al., SOSP '21), timeouts (Dai et al., IC2E '18, 156 bugs), fail-slow (Gunawi et al., FAST '18), cross-system failures (Tang et al., EuroSys '23), vicious cycles (Qian et al., ASE '23), Azure incidents (Liu et al., HotOS '19; Ghosh et al., SoCC '22) | as listed | Other failure classes; no OOM share reported in the incident studies | One sentence placing our study among them | low | S |
| CrashTuner — J. Lu, C. Liu, L. Li et al. | SOSP '19 | Crash-recovery bugs in cloud systems via meta-info analysis (same group as VulCloud and MPChecker) | Orthogonal class | low | S |

### G. Overload control, admission control and memory accounting (round 2)

Matters most for the fix proposal (TODO A18). Round 2 found no academic paper on memory backpressure in Cassandra or
HBase; the only sources there are JIRA and the project blog.

**Round 4 (A18 session, 2026-12-11; owner asked the A18 session to apply it).** Prior-art check for the prototype
(direction 1: charge actually allocated bytes at analysis-found holders with GC-backed release, one node-wide budget;
direction 4: refuse the largest holder). Sources, with a status mark per claim, in
[`../fix-patterns/prototype/prior-art.md`](../fix-patterns/prototype/prior-art.md). Src **X** below = full-text extract
with quotes (SciSpace) or the HTML version, not the whole PDF; read JRes §4–5 before citing its details. Outcome: the
mechanisms (node-wide byte budget, charge at allocation, GC-backed release, per-connection attribution, refusing the
largest holder) are **not new**; what A18 can claim is charge placement derived from the bug-finding analysis at holders
the existing accounting points miss, counting bytes held (not wire size, estimates or bytes allocated), and one summed
budget shown to close the three classes in three systems.

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **ITask** — L. Fang, K. Nguyen, G. Xu, B. Demsky, S. Lu ("Interruptible Tasks: Treating Memory Pressure as Interrupts for Highly Scalable Data-Parallel Programs") | SOSP '15 | Runtime monitor, scheduler and partition manager: a "long useless GC" signal interrupts tasks until heap use falls under a threshold; interrupted inputs are serialized or spilled. Hadoop and Hyracks; 13 StackOverflow OOMs survived; 1.5–3× faster, 3–24× larger data | A node-wide heap governor on Hadoop. Differs from a node-wide accountant: reactive (GC-triggered), batch tasks only (restartable, restructured), driven by sampled heap occupancy, not byte reservations at admission; does not apply to RPC/request paths in storage daemons | **high** (for the fix) | F |
| **Production byte accountants** — Elasticsearch circuit breakers; Kafka KIP-72; Cassandra 4.0 native-protocol limits (CASSANDRA-15013 / 15519); CockroachDB `BytesMonitor`; Presto memory pools | docs, KIPs, JIRA, blog | ES: a parent breaker sums child breakers (fielddata, request, in-flight, accounting) and rejects by bytes, optionally on real heap (default 95 % of heap with real memory, 70 % without); its docs say breakers "do not track all memory usage". Round 4 (2026-12-11): in real-memory mode the parent breaker reads total used heap, garbage included, and induces a G1 GC before tripping; child breakers use estimates. KIP-72 ships disabled (−1) and overshoots by `socket.request.max.bytes`. Cassandra charges `bodySizeInBytes` (wire), defaults heap/10 global and heap/40 per IP. HBase has a node-wide queued-call byte limit (`hbase.ipc.server.max.callqueue.size`, 1 GiB, checked after the whole request is read), and `ByteBuffAllocator` falls back to unbounded heap when its pool is empty. KIP-72: `queued.max.request.bytes` because count limits are indirect. Cassandra 4.0: bytes in flight per node and per IP on the native protocol only. CockroachDB: hierarchical byte monitors for SQL memory | Byte-based and even node-wide admission is known and shipped. KIP-72 already makes our "a count is not bytes" argument. A defensible claim is narrower: in our systems the byte limits that exist are partial, per subsystem, never summed, or off by default; and which existing per-unit limits must feed one accountant | **high** (for the fix) | D |
| **Retro** — J. Mace, P. Bodík, R. Fonseca, M. Musuvathi ("Retro: Targeted Resource Management in Multi-tenant Distributed Systems") | NSDI '15 | Propagates per-workflow IDs (AspectJ; 50–200 LOC per system) through HDFS, YARN, MapReduce, HBase, ZooKeeper; attributes CPU, disk, network, thread-pool, lock and RPC-queue use as unitless load and slowdown; central policies (BFAIR, RDRF, LATENCYSLO; ~20 LOC each) set per-workflow token-bucket **rates** at RPC queues, DataNode BlockSender/Receiver, NodeManager and mapper output; 0.3–2 % overhead; 200 VMs. **Memory is not tracked**: §7 names it as a non-revocable resource it does not handle | Closest per-tenant accounting inside HDFS/HBase/YARN daemons, but rate control of time-shared resources; a rate limit does not bound bytes already admitted and retained. No OOM, no failing limits; notes "HDFS, ZooKeeper, and HBase do not contain any admission control policies" (p. 3). Position a byte accountant as the memory-side complement it defers ("this applies to memory, sockets, or disk space", p. 13) | medium | F |
| **SafeLoad** — Y. Wu, Y. Li, Z. Wang, …, H. Li, G. Chen ("SafeLoad: Efficient Admission Control Framework for Identifying Memory-Overloading Queries in Cloud Data Warehouses") | PVLDB 19(4), 2025 (VLDB '26; arXiv 2601.01888) | Alibaba AnalyticDB (C++ OLAP): rule filter → global and per-cluster XGBoost → FAISS index of past false negatives → per-cluster offload quota; predicts before execution whether a SQL query will OOM and reroutes it to a serverless cluster. 150 M production queries, > 800 clusters; F1 0.84–0.85 vs 0.51 for the best baseline; wasted CPU cut up to 8.09×; OOM queries waste ~2,000 CPU-hours a day | Industrial evidence that OOM is common and costly, and that per-query reserved pools do not stop cluster-level OOM (queries killed "even if those queries have not individually exceeded their limits", p. 3). But prediction and rerouting per query, not byte accounting; no analysis of why the limits fail. It argues that admitting by estimated peak vs free memory is unreliable (p. 4): a byte accountant must charge actual allocations, not predict peaks | low | F |
| **JRes** — G. Czajkowski, T. von Eicken ("JRes: A Resource Accounting Interface for Java") | OOPSLA '98 | Bytecode rewriting charges every allocation site to the allocating thread at allocation (admission) and credits it on GC (finalizers; weak pointers scanned when a limit is hit); per-thread limits with callbacks | **Closest prior mechanism for A18 direction 1** (charge at allocation, GC-backed release), per thread, 1998. Differs: per-thread principals, every allocation instrumented (reported 3–6 % overhead), no node-wide budget across subsystems, no derivation of where to charge from bug analysis. Round 2 described it wrongly as GC-time, after-the-fact accounting (corrected 2026-12-11) | **high** (for the fix) | X |
| **KaffeOS** (OSDI '00); MVM / Isolates (OOPSLA '01, JSR-121); JSR 284; Wick & Flatt (ISMM '04); Price, Rudys, Wallach (S&P '03) | as listed | KaffeOS: per-process heaps debited at allocation and credited on collection; MVM/JSR-121/JSR-284: isolates and a resource-consumption API; Wick & Flatt, Price et al.: GC-time attribution of reachable bytes | Never shipped in HotSpot, which is why application-level accounting is needed. Only Wick & Flatt and Price et al. are GC-time, after-the-fact accounting; KaffeOS charges at allocation (corrected 2026-12-11) | medium | X (KaffeOS HTML); S |
| Resource Containers — G. Banga, P. Druschel, J. C. Mogul | OSDI '99 | Separates the unit of resource accounting from the process: charge server resources to the activity they serve | The classic per-activity accounting abstraction; cite with JRes for TODO A18 | medium (for the fix) | S |
| **JDK direct-memory budget** — `java.nio.Bits.reserveMemory` / `DirectByteBuffer` / `Cleaner` (OpenJDK 8, 11, 17) | shipped JDK | A node-wide byte budget (`MaxDirectMemorySize`): charge before allocating, release by a phantom-reference Cleaner; when full, process pending references, `System.gc()`, retry with backoff, then OOM. Counts buffer capacity | The shipped precedent for direction 1's mechanism (charge at allocation, GC-backed release, one budget, GC-then-retry when full), for direct buffers only | high (for the fix) | source read |
| **Netty no-cleaner direct buffers** (4.1.118 / 4.1.130 / 4.1.131) | shipped library | With `io.netty.maxDirectMemory=-1` and reflection access, buffers are built without a Cleaner and bypass `Bits`, charged only to Netty's counter (fails at once, no GC retry); the code puts the practical direct limit at 2 × `MaxDirectMemorySize`. Cassandra 5.0.9 and HBase 2.6.7 run in this mode on JDK 11+; Hadoop 3.4.2's core RPC does not use Netty | A library-level **bypass** of the JDK's own byte budget: an example for the paper's bypass class and a caution for any direct-memory charge point | medium | source read |
| **Refuse or kill the largest holder** — Trino low-memory killer; OpenSearch search backpressure; Spark spill-largest-consumer; CockroachDB per-connection `BytesMonitor` under a node pool | docs, source | Trino (default policy) kills the query using the most memory on an out-of-memory node; OpenSearch cancels the top tasks by bytes **allocated**; Spark spills the biggest consumer; CockroachDB keeps one byte monitor per connection that draws on a node-wide pool | Precedents for A18 direction 4 (attribute held bytes to a connection/client, refuse or pause the largest); direction 4 is cited as standard practice, not claimed | medium–high (for the fix) | D |
| SEDA (SOSP '01); Breakwater (OSDI '20); Protego (NSDI '23); DAGOR (SoCC '18); TopFull (SIGCOMM '24); Rajomon (NSDI '25) | as listed | Admission and overload control driven by queueing delay, latency or throughput; bounded queues per stage (SEDA) | The lineage that assumes the limits it sets hold; signals are CPU or latency, memory not modelled. Cite SEDA or Breakwater as the representative | low | S |
| Pisces (OSDI '12), Libra (EuroSys '14), Cake (SoCC '12, HBase/HDFS), 2DFQ (SIGCOMM '16) | as listed | Multi-tenant fairness, IO-based or latency-SLO scheduling | Fairness, not memory safety | low | S |
| Facade (ASPLOS '15), Yak (OSDI '16), Broom (HotOS '15) | as listed | Bounded object counts, region/epoch GC for big-data JVMs | Lower GC cost; do not touch admission or configured limits | low | S |

### H. Missing-check detection (round 2)

| Work | Venue / year | What it does | Relation to us, and how we differ | Threat | Src |
|---|---|---|---|---|---|
| **MPChecker** — Lu, Li et al. ("Detecting Missing-Permission-Check Vulnerabilities in Distributed Cloud Systems") | CCS '22 | Missing permission checks in Java distributed systems; 95 of 152 studied access-control vulnerabilities are missing checks | Missing checks in the same kind of code, for permissions, not capacity | medium | S |
| **Crix** — Lu, Pakki, Wu | USENIX Security '19 | Missing checks inferred by comparing peer code slices; 278 Linux bugs, 151 accepted | The classic missing-check baseline; needs a deviant peer. Our bypasses skip a check another path applies, measured against a documented limit, not code consensus | medium | S |
| LRSan ("Check It Again", CCS '18); PeX (USENIX Security '19) | as listed | Lacking re-checks; missing permission checks in the kernel | LRSan is close to "a single capacity check bypassed"; both C / kernel | low | S |

### I. Practice: limits that count the wrong quantity (round 4)

| Item | Source | What happened | Relation to us | Src |
|---|---|---|---|---|
| **HTTP/2 DoS advisories** (CVE-2019-9511 to 9518) | Netflix NFLX-2019-002 (Aug 2019); CERT/CC VU#605641 | Six of the eight exhaust memory (alone or with CPU): the peer queues replies (pings, settings, resets, data) that the client never reads; flow-control windows and stream limits do not cap those queues. 18 of 236 vendors affected, including Netty (fixed in 4.1.39.Final) | A protocol-stack instance of our bypass: a limit on one quantity while memory grows through another | D |
| **HTTP/2 Rapid Reset** (CVE-2023-44487) | NVD; Google Cloud blog (Oct 2023) | "The attacker never exceeds the limit on the number of concurrent open streams", yet each connection keeps an unbounded amount of work in flight; peak > 398 M requests/s; Netty 4.1.100.Final added an RST rate limit; Tomcat and Jetty fixed too | The clearest public case of a limit that holds and still does not bound the work and memory | D |
| **JEP 290** serialization filters | OpenJDK JEP 290; Oracle docs | `maxbytes`, `maxarray`, `maxdepth`, `maxrefs` exist since JDK 9 / 8u121, but "a serialization filter is not enabled or configured by default" | The JDK's own byte limits are off unless set: like our shipped defaults | D |
| **Apache Thrift CVE-2020-13949** | NVD | Versions 0.9.3–0.13.0: "short messages … result in a large memory allocation" (a client-supplied size trusted before allocating). Thrift is used by Cassandra and HBase | A single-check size bug in an RPC library our systems use | D |
| Netty direct-memory cap; gRPC-Java message size | Netty `PlatformDependent`; gRPC `GrpcUtil` | Unset `io.netty.maxDirectMemory` counts against the JVM direct-memory limit, which defaults to the heap size; gRPC-Java default max message 4 MiB (no advisory of it failing found) | Defaults of byte limits in the libraries our systems embed | D |
| Bufferbloat — Gettys, Nichols | CACM '12 | Network buffers sized in packets, not time or bytes, hold huge queues | Optional analogy for count-based queue limits | S |

## 3. Positioning suggestions (AI's suggestions; the owner decides)

Owner, 2026-12-10 (in chat): OK with points 3 and 4, added in round 2. Not yet carried into PAPER-PLAN §6.

1. **Make V1–V7 an explicit contribution**: an execution oracle for resource-exhaustion defects (matched controls,
   intervention, shipped budget, heap boundary). Round 2 sharpened the contrast: AnyPoC's oracle is a binary signal an
   LLM picks per report, KNighter and IRIS validate statically, ScaleLens by inspecting iteration counts. None measures
   usage against a budget. Round 4: FaultLine accepts one non-zero exit and never checks the fixed version, and
   PoC-Gym finds many runtime-valid PoCs invalid, independent support for controls and interventions.
2. **Lead with the mechanisms and the lessons, not the count.** 2026 papers report 100+ bugs; ours stand out by the
   finding "limits exist but do not bound memory" and the reasons (per-unit limits never summed, the wrong quantity
   counted, incomplete or regressed fixes).
3. **Meet SmartConf and ScaleLens head-on.** SmartConf already has one HBase example of a count limit at its default
   that OOMs; ScaleLens has an "unbound" category in our systems. Suggested line: those are one tuning example and
   scale-driven growth; we show, across three systems at fixed scale under shipped defaults, that documented limits
   fail through three mechanisms, with new cases verified by runs. Yuan et al. (exhaustion rare and never catastrophic)
   and CBS ("know your limits") set up the gap. Round 4: add cDep for convergence (it excludes memory constraints and
   only finds stated dependencies) and "Too many knobs" for why shipped defaults are what runs.
4. **Scope the fix claim (TODO A18) narrowly.** A node-wide byte accountant is not new as an idea (Elasticsearch's
   parent breaker; ITask; KIP-72 for "count ≠ bytes"). If kept, claim the analysis of which per-unit limits in these
   systems must feed one accountant and the fix patterns; cite these as prior designs; avoid "we propose a novel
   accountant". Round 3: Retro, the per-tenant accounting inside HDFS/HBase/YARN, controls rates and leaves memory out
   (its §7), so the accountant can be placed as the memory-side complement; SafeLoad's argument that admitting by
   estimated peak memory is unreliable (p. 4) needs one sentence: the accountant charges actual allocations.
5. **CodeQL as an implementation detail**: cite IRIS (its own priority claim, p. 10), call CodeQL an enumerable search
   space, report the ablation as measured (TODO A12, A13). Note that CodeQL's Java suite has no uncontrolled-allocation
   query.
6. **Main text favours careless-client cases** (legal workloads), with malicious and forged-input cases grouped: it
   blunts "this is a security issue under an insecure default" and separates us from DR.D-style DoS work (DR.D is
   malicious-client only and assumes "when capacity limits are in place … attackers cannot exhaust" memory, p. 9: a
   ready-made contrast). Ties to A11's grouping; owner's call.
7. **Prepare an answer to "why not ask a coding agent directly?"** Option: one subsystem, the same model and budget, an
   unguided prompt, then count candidates that pass V1–V7. Owner's call: it costs node time, and the result may favour
   the unguided agent (the framing in point 2 survives that outcome).
8. **Expect reviewers to look for confirmed and fixed counts** (KNighter, AnyPoC report them; ScaleLens reports 5 of 27
   confirmed): covered by O1/O2.

## 4. Open work

- [x] Read in full and correct the rows of gigiprofiler, ScaleLens, AnyPoC, IRIS, KNighter (2026-12-10, round 2).
- [x] Second search round: classic distributed-system bug studies; overload and admission control; Java missing-check
      and resource-exhaustion detection (2026-12-10, round 2).
- [x] Read in full DR.D, VulCloud, Retro, SafeLoad; check SmartConf's HB3813 setup and the JSS year of Xu et al.
      (2026-12-10, round 3).
- [x] Gap check; read cDep, "Too many knobs", FaultLine; verify industry sources; BibTeX for the new entries in
      atc27-paper `refs.bib` (2026-12-12, round 4).
- [x] §8 revised with the round-4 additions (owner agreed), citations in §2, §4, §7 (atc27-paper `10608b5`, 2026-12-12).
- [x] Read PoC-Gym in full; §8 sentence corrected (2026-12-14, atc27-paper `5040cc9`).
- [ ] Recheck ScaleLens for a newer version shortly before submission.
- [ ] Owner: choose the comparison set and the positioning (TODO O8, second sub-item), including how far the fix
      claim goes (point 4 above, with TODO A18); then the AI produces BibTeX for the chosen works.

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
- B: [IRIS](https://arxiv.org/abs/2405.17238v3) · [OpenAnt](https://arxiv.org/pdf/2606.19149) · [Argus](https://arxiv.org/pdf/2604.06633) ·
  [VulnLLM-R](https://arxiv.org/abs/2512.07533) · [CodeQL Java queries](https://codeql.github.com/codeql-query-help/java-cwe/) ·
  [CodeQL C/C++ uncontrolled allocation](https://codeql.github.com/codeql-query-help/cpp/cpp-uncontrolled-allocation-size)
- C: [SmartConf](https://arxiv.org/pdf/1710.07628) · [gigiprofiler](https://www.usenix.org/system/files/osdi26-hu-yigong.pdf) ·
  [Atropos](https://yigonghu.github.io/paper/sosp25-atropos.pdf) · [pBox](https://web.eecs.umich.edu/~ryanph/paper/pbox-sosp23.pdf) ·
  [ScaleLens](https://arxiv.org/abs/2606.11815) · [ScaleCheck](https://ucare.cs.uchicago.edu/pdf/fast19-scaleCheck.pdf) ·
  [SPEX](https://www.eecg.utoronto.ca/~yuan/papers/sosp13-misconfig.pdf) · [ctest](https://arxiv.org/pdf/1905.12195) ·
  [Violet](https://www.usenix.org/node/258903) · [Ciri](https://arxiv.org/pdf/2310.09690) · [ConfLogger](https://arxiv.org/pdf/2508.20977) ·
  [LogConfigLocalizer](https://arxiv.org/pdf/2404.00640) · [SlsDetector](https://arxiv.org/pdf/2411.00642) · [GenKubeSec](https://arxiv.org/pdf/2405.19954) ·
  [Rethinking misconfigurations](https://arxiv.org/pdf/2412.11121)
- D: [DR.D](https://www.usenix.org/conference/usenixsecurity25/presentation/lian) · [Xu et al. ISSRE '15](https://wsdou.github.io/papers/2015-issre-oom.pdf) ·
  [Xu et al. JSS](https://wsdou.github.io/papers/2018-jss-oom.pdf) · [VulCloud](https://chinarxiv.org/items/chinaxiv-202505.00096) ·
  [LeakHunter](https://www.usenix.org/conference/usenixsecurity26/presentation/zhan) ·
  [HotFuzz](https://www.ndss-symposium.org/ndss-paper/hotfuzz-discovering-algorithmic-denial-of-service-vulnerabilities-through-guided-micro-fuzzing) ·
  [HotFuzz TOPS](https://seclab.bu.edu/papers/hotfuzz-tops22.pdf) · [Ghanavati et al.](https://arxiv.org/pdf/1810.00101) ·
  [Resource Leak Checker](https://homes.cs.washington.edu/~mernst/pubs/resource-leak-esecfse2021-abstract.html) ·
  [MemLock](https://icse2020-memlock.github.io) · [Fuzzing SoK](https://arxiv.org/pdf/2405.10220) ·
  [AgentDoS](https://www.usenix.org/conference/usenixsecurity26/presentation/luo) ·
  [Metastable failures (OSDI '22)](https://usenix.org/conference/osdi22/presentation/huang-lexiang)
- E: [DistDebug-Bench](https://arxiv.org/abs/2611.03523) · [DDBench](https://arxiv.org/pdf/2608.14863) · [CloudRaid](https://lujie.ac.cn/files/papers/CloudRaid.pdf) ·
  [Mallory](https://arxiv.org/abs/2305.02601) · [Legolas](https://www.usenix.org/conference/nsdi24/presentation/wu-haoze)
- F: [CBS](https://ucare.cs.uchicago.edu/pdf/socc14-cbs.pdf) · [Yuan et al.](https://www.eecg.utoronto.ca/~stumm/Papers/Yuan-OSDI-14.pdf) ·
  [COS](https://ucare.cs.uchicago.edu/pdf/socc16-cos.pdf) · [OmegaGen](https://www.cs.jhu.edu/~chlou/paper/omegagen-nsdi20.pdf) ·
  [TaxPerf](https://dl.acm.org/doi/10.1145/3580281) · [Vicious cycles](https://www.cs.purdue.edu/homes/lintan/publications/vc-ase23.pdf) ·
  [Network partitions](https://www.usenix.org/conference/osdi18/presentation/alquraan) ·
  [Azure incidents (summary)](https://blog.acolyer.org/2019/06/21/what-bugs-cause-cloud-production-incidents/)
- G: [ITask](https://web.cs.ucla.edu/~harryxu/papers/fang-sosp15.pdf) ·
  [Elasticsearch circuit breakers](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings) ·
  [Kafka KIP-72](https://cwiki.apache.org/confluence/display/KAFKA/KIP-72:+Allow+putting+a+bound+on+memory+consumed+by+Incoming+requests) ·
  [Cassandra front-door blog](https://cassandra.apache.org/_/blog/Improving-Apache-Cassandras-Front-Door-and-Backpressure.html) ·
  [CASSANDRA-9318](https://issues.apache.org/jira/browse/CASSANDRA-9318) · [Presto memory tracking](https://prestodb.io/blog/2019/08/19/memory-tracking/) ·
  [Retro](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/mace) · [SafeLoad](https://arxiv.org/abs/2601.01888) ·
  [Breakwater](https://www.usenix.org/conference/osdi20/presentation/cho) · [Protego](https://www.usenix.org/conference/nsdi23/presentation/cho) ·
  [DAGOR](https://arxiv.org/abs/1806.04075) · [Rajomon](https://www.usenix.org/conference/nsdi25/presentation/xing) ·
  [Yak](https://www.usenix.org/conference/osdi16/technical-sessions/presentation/nguyen)
- Round 4: [cDep (author copy)](https://tianyin.github.io/pub/cdep.pdf) · [Too many knobs](https://cseweb.ucsd.edu/~tixu/papers/fse15.pdf) ·
  [FaultLine](https://arxiv.org/abs/2507.15241) · [PoC-Gym](https://arxiv.org/abs/2602.04165) ·
  [Big Sleep](https://googleprojectzero.blogspot.com/2024/10/from-naptime-to-big-sleep.html) ·
  [Big Sleep, summer 2025](https://blog.google/technology/safety-security/cybersecurity-updates-summer-2025/) ·
  [AIxCC results](https://www.darpa.mil/news/2025/aixcc-results) ·
  [Netflix HTTP/2 advisory](https://github.com/Netflix/security-bulletins/blob/master/advisories/third-party/2019-002.md) ·
  [CERT/CC VU#605641](https://kb.cert.org/vuls/id/605641/) · [CVE-2023-44487](https://nvd.nist.gov/vuln/detail/CVE-2023-44487) ·
  [Rapid Reset (Google)](https://cloud.google.com/blog/products/identity-security/how-it-works-the-novel-http2-rapid-reset-ddos-attack) ·
  [JEP 290](https://openjdk.org/jeps/290) · [CVE-2020-13949](https://nvd.nist.gov/vuln/detail/CVE-2020-13949)
- H: [Crix](https://www.usenix.org/conference/usenixsecurity19/presentation/lu) ·
  [PeX](https://www.usenix.org/conference/usenixsecurity19/presentation/zhang-tong)
- Venues and authors of Pisces, Cake, Libra, KaffeOS, JRes, MVM, Wick–Flatt, Price et al., Facade, Broom, MPChecker and
  Evil Pickles were resolved through OpenAlex (no link kept).
