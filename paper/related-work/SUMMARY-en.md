# Related work: what is covered, how close it is, and how we defend

*Written 2026-12-14 by the AI at the owner's request (TODO O8); split from a bilingual version the same day. Chinese
version: [`SUMMARY-zh.md`](SUMMARY-zh.md). Source: [`README.md`](README.md) (rounds 1–4, the full tables and links)
and the paper text in atc27-paper as of `10608b5` (§8 Related Work, plus one sentence in §2). Not paper text. When this
file and the README disagree, the README wins; update the README and both summaries together.*

---

## 0. How to read this file

- **Similarity**: how close the work is to our topic (same systems, same defect class, same method).
- **Threat**: how much the work weakens one of our claims if a reviewer raises it. **High**: could pre-empt a
  contribution. **Medium**: forces a direct comparison. **Low**: cite and distinguish in a phrase. "(fix)" means the
  threat is to the fix proposal (TODO A18, §5), not to the study.
- **Read**: F = full text read; S = abstract or snippet only; D = docs, JIRA or advisories; X = full-text extract.
- **Defended in**: §8 ¶1–¶4 = the four paragraphs of §8 (¶1 limits that exist but fail, ¶2 memory that no limit
  guards, ¶3 LLM agents, ¶4 overload control and accounting). "README only" = the argument is in our notes but not yet
  in the paper.

**Our claims being defended** (PAPER-PLAN §6.0: the findings are the core, the pipeline supports):

1. **C-study**: documented capacity limits in Cassandra, HDFS/YARN and HBase do not bound memory under shipped
   defaults; three mechanisms (convergence, bypass, unprotected accumulation; plus unprotected configuration and
   combinations).
2. **C-verify**: every reported defect is confirmed by runs under protocol V1–V7 (frozen prediction of usage U vs.
   capacity K, ≥3 failing runs, matched controls, an intervention, the shipped default heap).
3. **C-pipeline**: an LLM-agent pipeline over CodeQL-preprocessed source found them (supporting, not the headline).
4. **C-fix**: fix patterns and, possibly, a node-wide memory accountant (TODO A18).

---

## 1. Overview table

| # | Work | Venue | Similarity | Threat | Claim hit | Read | Defended in |
|---|---|---|---|---|---|---|---|
| 1 | SmartConf | ASPLOS '18 | high | **high** | C-study | F | §8 ¶1 |
| 2 | ScaleLens | IEEE TSE '26 | high | **medium–high** | C-study (accumulation) | F | §8 ¶2 |
| 3 | DR.D | USENIX Sec '25 | high | **medium–high** | C-study (accumulation) | F | §8 ¶2 |
| 4 | cDep | ESEC/FSE '20 | medium | medium | C-study (convergence) | F | §8 ¶1 |
| 5 | CBS | SoCC '14 | medium | medium | C-study (gap) | F | §8 ¶1 |
| 6 | Yuan et al. | OSDI '14 | medium | low–medium | C-study (gap) | F | §8 ¶1 |
| 7 | Xu et al. OOM study (+JSS '17) | ISSRE '15 | medium | medium | C-study | F | §8 ¶2 |
| 8 | SPEX; Yin et al. | SOSP '13; SOSP '11 | low–medium | low | C-study (framing) | S | §8 ¶1 |
| 9 | Too many knobs | ESEC/FSE '15 | low | supporting | — | F | §2 |
| 10 | Atropos | SOSP '25 | medium | medium–high | C-study, C-fix | F | §8 ¶4 |
| 11 | gigiprofiler | OSDI '26 | low–medium | low | C-pipeline | F | not cited |
| 12 | Anthropic Red Team; Big Sleep; AIxCC | 2024–26 | medium | medium (high for a pipeline headline) | C-pipeline | S/D | §8 ¶3 |
| 13 | KNighter | SOSP '25 | medium | low–medium | C-pipeline | F | §8 ¶3 |
| 14 | AnyPoC | arXiv '26 | medium | medium | C-pipeline, C-verify | F | §8 ¶3 |
| 15 | IRIS (+ CodeQL Java suite) | ICLR '25 | medium | low (medium if we claimed LLM + CodeQL) | C-pipeline | F | §8 ¶3 |
| 16 | FaultLine | arXiv '25 | low–medium | low (supports V1–V7) | C-verify | F | §8 ¶3 |
| 17 | PoC-Gym | arXiv '26 | low–medium | low–medium (supports V1–V7) | C-verify | F | §8 ¶3 |
| 18 | Code-Augur | 2026 | low–medium | low–medium | C-verify | S | README only |
| 19 | ITask | SOSP '15 | medium | **high (fix)** | C-fix | F | §8 ¶4 |
| 20 | Production byte accountants (ES, KIP-72, Cassandra 4.0, HBase, CockroachDB, Presto) | docs | medium | **high (fix)** | C-fix; "count ≠ bytes" | D | §8 ¶4 |
| 21 | JRes; KaffeOS/MVM/JSR-284; Resource Containers | OOPSLA '98; OSDI '00/'99 | low–medium | **high (fix)** (JRes) | C-fix | X/S | §8 ¶4 |
| 22 | JDK direct-memory budget; Netty no-cleaner bypass | shipped code | medium | high (fix) / supporting | C-fix; bypass example | source | §8 ¶4 (JDK); README only (Netty) |
| 23 | Refuse/kill the largest holder (Trino, OpenSearch, Spark, CockroachDB) | docs | low–medium | medium–high (fix) | C-fix | D | README only |
| 24 | Retro | NSDI '15 | medium | medium | C-fix | F | §8 ¶4 |
| 25 | SafeLoad | PVLDB '25 | low | low | C-fix | F | §8 ¶4 |
| 26 | LeakHunter | USENIX Sec '26 | medium | medium | C-study, C-pipeline | S | **not cited** |
| 27 | HotFuzz | NDSS '20; TOPS '22 | medium | medium | C-study | S | **not cited** |
| 28 | MPChecker; Crix; LRSan/PeX | CCS '22; Sec '19; CCS '18 | medium | medium | C-study (bypass) | S | **not cited** |
| 29 | VulCloud | ChinaXiv '25 | medium | low | C-study | F | not cited (by choice) |
| 30 | Industry: HTTP/2 2019, Rapid Reset, JEP 290, Thrift CVE-2020-13949 | advisories | medium | low–medium (supporting) | C-study (bypass) | D | §7 TODO |
| 31 | Metastable failures; gray failure | OSDI '22; HotOS '17 | low | low–medium | discussion | S | README only |
| — | ~60 further works (§3 below) | — | low | low | — | mostly S | README only |

Count: 32 entries are in `refs.bib` and all are cited in the paper; the README lists about 120 works in total.

---

## 2. The main works, one by one

### Group 1. The defect class itself (hits C-study)

#### 1. SmartConf — Wang, Li, Hoffmann, Lu et al., ASPLOS '18 · similarity high · **threat high** · F

- **What it does:** Studies 80 patches and 54 user posts on performance-sensitive configurations in Cassandra, HBase,
  HDFS and MapReduce: about half guard hard limits such as OOM, and almost half of the patches fix bad defaults. In
  case HB3813, HBase's count-based `ipc.server.max.queue.size` OOMs at its old default of 1000 and again at the
  patched 100. It then builds a control-theoretic runtime that tunes such settings.
- **Overlap:** In our own systems, it already shows that a count-based limit at its shipped default does not prevent
  OOM: the closest precedent for our core finding.
- **How we defend (§8 ¶1):** (1) It frames the problem as a throughput-versus-memory tuning trade-off fixed by a
  controller; we study the limit as an enforcement mechanism and find limits that are enforced as written yet still
  let a client exhaust memory. (2) It has one example; we cover three systems and three mechanisms, each confirmed by
  runs. (3) Retuning cannot fix bypass (the charged quantity is not the memory held) or convergence (limits that each
  hold are never summed). (4) Its run used an old HBase with a 495 MB budget, so the "budget too small" objection (W1)
  applies to it too.
- **Residual risk:** A reviewer may say "SmartConf already found this". Our answer rests on the taxonomy and the
  cross-system evidence, so the paper should lead with convergence and bypass, not with "a count is not bytes".

#### 2. ScaleLens — Zhu, Ayinmode, Stuardo, Gunawi, Rubio-González, IEEE TSE 2026 · similarity high · **threat medium–high** · F

- **What it does:** A manual study of 444 scalability faults from JIRA in 10 Java systems (Cassandra 67, HDFS 105,
  HBase 36, YARN 20): 4 root-cause categories and 11 anti-patterns. Its "unbound" category has 103 faults; 44
  "persistent" ones are memory growth to OOM or GC thrashing. The tool instruments bytecode under hand-written scaling
  workloads to find loops whose iteration count grows with scale, and uses CodeQL slicing to match anti-patterns. It
  flags 334 fragments in Cassandra 4.1, HDFS 3.4 and Ignite 2.16 (inspected by the authors); of 27 reports, developers
  confirmed 5.
- **Overlap:** Same systems, also uses CodeQL; its "unbound-persistent" faults overlap our unprotected accumulation
  (e.g. the CASSANDRA-15013 response queue).
- **How we defend (§8 ¶2):** ScaleLens defines its faults by scale dependence, measures iteration counts rather than
  memory, flags any growing container whether or not a limit exists, verifies by inspection, and calls
  scale-independent design flaws "orthogonal" (p. 11). Our defects occur at fixed scale under shipped defaults and are
  confirmed by runs that measure the memory held. Convergence and bypass lie entirely outside its scope.
- **Residual risk:** If one of our accumulation cases grows with client count or data size, a reviewer may place it
  inside ScaleLens's scope. Recheck ScaleLens for a newer version before submission (README §4).

#### 3. DR.D — Lian, Zhang, Zhao, Cao, Liu, Sun, Zhang, Yang, USENIX Security '25 · similarity high · **threat medium–high** · F

- **What it does:** Static taint analysis (Soot) plus a random-forest classifier finds request data that Java web
  containers (Tomcat, Jetty, Undertow, Resin) retain in long-lived collections, then rates exploitability statically.
  145 candidates, 28 verified: 25 zero-days and 17 CVEs; in 14 of them a per-request cap (4–200 KB) does not bound the
  retained total. OOM is shown with the heap set to 2 GB and handlers enabled by hand.
- **Overlap:** Same threat shape: a client drives a Java server's heap to OOM; "per-request cap, unbounded count" is
  our unprotected accumulation.
- **How we defend (§8 ¶2):** (1) Web containers, not distributed data systems; (2) malicious clients only; (3) shown
  at a 2 GB heap with hand-enabled handlers, not shipped defaults, without controls or interventions; (4) above all,
  its model assumes that "when capacity limits are in place … attackers cannot exhaust" memory (p. 9), the assumption
  our convergence and bypass families contradict.
- **Residual risk:** On accumulation it does come first. Leading with careless (legal-workload) clients and grouping
  malicious cases (README §3 point 6, owner's call) widens the gap.

#### 4. cDep — Chen, Wang, Legunsen, Li, Xu, ESEC/FSE '20 · similarity medium · threat medium · F

- **What it does:** A manual study of 521 configuration dependencies stated in the documentation of 16 Hadoop-stack
  and OpenStack systems (517 involve only one other parameter). The cDep tool colours Java bytecode with static taint
  and finds 723 true dependencies (448 new) in 8 systems. It explicitly excludes resource constraints against memory,
  CPU and ports (§4.5.2).
- **Overlap:** A reviewer may ask whether convergence is just a multi-parameter configuration dependency.
- **How we defend (§8 ¶1):** cDep only finds dependencies that documentation or code states, almost all pairwise, and
  leaves memory constraints out of scope; the sum that convergence exceeds is stated nowhere, and the heap is not a
  parameter.

#### 5. CBS ("What Bugs Live in the Cloud?") — Gunawi et al., SoCC '14 · similarity medium · threat medium · F

- **What it does:** Reviews 21,399 issues (3,655 vital) in six cloud systems including ours; space and load issues
  are 4 % each. Mentions large user queries that exhaust server memory and advises systems to "know their limits and
  reject requests".
- **Overlap:** The canonical bug study of our systems; mentions client-caused server OOM as an anecdote.
- **How we defend (§8 ¶1):** Used to set up the gap: CBS advises systems to know their limits; we show that the limits
  exist, are documented, and still fail, and why.

#### 6. Yuan et al. ("Simple Testing Can Prevent Most Critical Failures") — OSDI '14 · similarity medium · threat low–medium · F

- **What it does:** 198 user-reported failures in Cassandra, HBase, HDFS, MapReduce and Redis; resource leaks or
  exhaustion are 5 of 198, none catastrophic.
- **Overlap:** Same systems; its conclusion (exhaustion is rare and benign) is the opposite of ours.
- **How we defend (§8 ¶1):** Also sets up the gap: earlier studies saw exhaustion as rare and benign; ours are
  client-reachable defects that kill daemons.

#### 7. Xu et al., OOM study — ISSRE '15 (and JSS 2017 with Mprof) · similarity medium · threat medium · F

- **What it does:** 276 OOM cases in Hadoop/Spark applications from forums, 123 root-caused: 12 % from data buffered
  by the framework ("hard to configure the right memory quota"), 37 % from unexpectedly large runtime data, 64 % from
  user code (causes overlap). The JSS version studies 56 MapReduce OOMs; Mprof diagnoses 23 of 28.
- **Overlap:** The only OOM-specific study in this ecosystem.
- **How we defend (§8 ¶2):** It concerns jobs (applications) that OOM from configuration, skew or user code; ours
  concerns daemons that a client can drive out of memory.

#### 8. SPEX (SOSP '13) and Yin et al. (SOSP '11) · similarity low–medium · threat low · S

- **What they do:** SPEX infers configuration constraints from source (3,800 constraints, 743 misconfiguration
  vulnerabilities); Yin et al. is the classic study of configuration errors.
- **How we defend (§8 ¶1):** Both start from a wrong setting; our defects need none and occur under shipped defaults
  ("do not blame users: even the defaults do not bound memory").

#### 9. "Hey, You Have Given Me Too Many Knobs!" — Xu et al., ESEC/FSE '15 · supporting · F

- **What it does:** Real settings from thousands of customers of a commercial storage system plus Apache and MySQL
  files: most users change only 6.1–16.7 % of parameters, 23–33 % are never changed; 17.5–53.3 % of configuration
  errors come from keeping a default.
- **How we use it (§2):** Evidence that deployments run shipped defaults, which justifies studying each system as it
  ships. Limits: no Hadoop settings data, no breakdown for memory parameters.

#### 10. Atropos — Hu, Zhang, …, Kasikci, Huang, SOSP '25 · similarity medium · threat medium–high · F

- **What it does:** Traces application resources (locks, queues, memory pools, caches) per request and cancels the
  culprit request under overload; 6 applications (MySQL, PostgreSQL, Apache, Elasticsearch, Solr, etcd), 16 real
  cases, one an Elasticsearch nested aggregation that exhausts the heap.
- **How we defend (§8 ¶4):** It targets latency objectives, not crash-freedom; it counts memory per pool, not
  node-wide bytes; it assumes the traced resources are bounded, and we ask whether the bounds hold. None of our
  systems.

#### 11. gigiprofiler — Hu, Huang, Zheng, Liu, Xie, Kasikci, OSDI '26 · similarity low–medium · threat low · F

- **What it does:** An LLM plus LLVM taint checks identify and instrument application-defined resources (buffer
  pools, caches, logs, queues, thread pools) to diagnose already-reproduced slowdowns in C/C++ systems (MySQL,
  MariaDB, PostgreSQL, Apache, llama.cpp).
- **How we defend (README only; left out of §8 as low):** Similar method (LLM + static analysis to find application
  buffers), but it diagnoses an already-reproduced performance symptom, treats pools as fixed-capacity, and never asks
  whether a configured limit bounds memory; no OOM, configuration, JVM or distributed data systems.

### Group 2. LLM agents and verification (hits C-pipeline, C-verify)

#### 12. Anthropic Frontier Red Team (2026), Google Big Sleep (2024), DARPA AIxCC (2025) · similarity medium · threat medium · S/D

- **What they do:** The Red Team reports more than 500 validated high-severity vulnerabilities found with Claude in
  25 open-source projects; Big Sleep found an exploitable SQLite stack-buffer underflow; AIxCC finals found 54 of 63
  planted vulnerabilities plus 18 real zero-days (12 in Java).
- **Threat:** High if the paper headlined "an AI agent found N new bugs".
- **How we defend (§8 ¶3):** §8 concedes it openly ("that an AI agent finds many new bugs is no longer a result by
  itself") and states "our contribution here is the findings and the verification protocol, not the use of an
  agent", in line with PAPER-PLAN §6.0.

#### 13. KNighter — Yang, Zhao, Xie, Li, Zhang, SOSP '25 · similarity medium · threat low–medium · F

- **What it does:** An LLM (o3-mini) turns one Linux bug-fix patch into a Clang Static Analyzer checker and scans the
  whole kernel: 92 new bugs, 77 confirmed, 57 fixed, 30 CVEs.
- **How we defend (§8 ¶3):** It needs an earlier fix of the same pattern and validates statically; C/Linux only, no
  resource-exhaustion or limit-check class. Our defects are semantic enforcement gaps in Java with no earlier patch of
  the same pattern, verified by runs.
- **Residual risk:** Reviewers will compare our confirmed count with its 77 and 30 CVEs; this depends on O1/O2
  (upstream reports).

#### 14. AnyPoC — Zhao, Yang, Wang, Yang, Zhang, Zhang (UIUC), arXiv 2026 · similarity medium · threat medium · F

- **What it does:** An analyzer, a PoC generator and an independent evidence checker that re-runs the PoC in a fresh
  workspace without the generator's context; an LLM picks a binary signal per report (e.g. a sanitizer crash). 12
  C/C++/Rust/JS systems, ~2,700 candidate reports, 121 new bugs, 108 confirmed, 92 fixed.
- **Overlap:** The closest pipeline shape to ours (LLM report, then execution).
- **How we defend (§8 ¶3):** Its verdict is a binary signal chosen by an LLM and judged once on one host; an OOM
  verdict changes with the heap size, so one valid-or-invalid run does not settle it. We require at least three
  failing runs, matched controls, and an intervention that removes the failure. It has no OOM or capacity bugs, no
  Java and no multi-daemon cluster.

#### 15. IRIS — Li, Dutta, Naik, ICLR '25 (and the CodeQL Java suite) · similarity medium · threat low (medium if we claimed LLM + CodeQL) · F

- **What it does:** CodeQL lists candidate APIs, an LLM labels CWE-specific taint sources and sinks, which become a
  custom CodeQL query; a second LLM pass filters false positives. On 120 Java CVEs (path traversal, command injection,
  XSS, code injection), CodeQL detects 27 and IRIS + GPT-4 55; nothing is executed.
- **Overlap:** Mechanically the closest to our stages 1–2 (LLM + CodeQL over whole Java repositories).
- **How we defend (§8 ¶3):** We explicitly do not claim the combination; capacity defects are not taint flows, and
  CodeQL's Java suite has no uncontrolled-allocation query (C/C++, Go and Rust have one).

#### 16. FaultLine — Nitin, Ray, Zilouchian Moghaddam, arXiv 2025 · similarity low–medium · threat low (supporting) · F

- **What it does:** A three-stage agent (data-flow reasoning, branch-condition reasoning, a PoV test with Docker
  feedback) reproduces **known** CVEs: 16 of 100 (70 in Java). Success is one non-zero exit on the vulnerable commit;
  it does not check that the test passes on the fixed version.
- **How we use it (§8 ¶3):** A contrast that supports V1–V7: it accepts one run that exits with an error; we require
  repeated runs, controls and an intervention.

#### 17. PoC-Gym — Gezgin, Das, Kim, Huang, Stojkovic, Wang, arXiv 2026 · similarity low–medium · threat low–medium (supporting) · F (read 2026-12-14)

- **What it does:** An agent writes Java PoCs for 20 CVEs (injection and path-traversal CWEs). Its own check needs a
  successful exit, a printed `[VULN]` marker and a reached sink. Of 116 runs that pass this check (out of 338), only 65
  reach the real vulnerable method: 44 % do not. It argues that printed markers, generated files or side effects do
  not prove the vulnerability was triggered. One run per configuration, no controls, never run on the fixed version.
- **How we use it (§8 ¶3):** Independent evidence that a run's success signal is not enough, supporting matched
  controls and interventions. Read in full on 2026-12-14; the §8 sentence was corrected (atc27-paper `5040cc9`): it
  said PoC-Gym's PoCs passed FaultLine-style checks, but PoC-Gym's check needs a successful exit.

#### 18. Code-Augur — Luo, Zafar, Wolff et al., 2026 · similarity low–medium · threat low–medium · S

- **What it does:** The agent states its security assumptions as in-source assertions and falsifies them at runtime
  by guided fuzzing; 22 new vulnerabilities.
- **How we defend (README only):** Closest in spirit to frozen predictions falsified by runs, but its predictions are
  input assumptions in C; ours are quantities (usage U against capacity K) checked on a multi-daemon cluster. Not
  cited yet; this sentence is the answer if a reviewer raises it.

### Group 3. Overload control and memory accounting (hits C-fix)

The common defense for this group (§8 ¶4, last sentences): §8 states that "node-wide, byte-based admission is
therefore not new" and limits our contribution to "evidence about where charging must happen": in our three systems
the byte limits that exist are partial, per subsystem, never summed, or off by default, and memory accumulates at
holders none of them sees; §5 turns this into fix patterns. This follows point 4 the owner agreed on 2026-12-10 (scope
the fix claim narrowly).

#### 19. ITask — Fang, Nguyen, Xu, Demsky, Lu, SOSP '15 · similarity medium · **threat high (fix)** · F

- **What it does:** A runtime monitor interrupts tasks when "long useless GC" signals memory pressure, until heap use
  falls under a threshold, spilling interrupted inputs; on Hadoop and Hyracks, 13 StackOverflow OOMs are survived.
- **How we defend (§8 ¶4):** A reactive (GC-triggered) governor for restartable batch tasks, not an admission check on
  request paths.

#### 20. Production byte accountants · similarity medium · **threat high (fix)** · D

- **What they do:** Elasticsearch's parent breaker sums its child breakers and rejects by bytes (its docs say breakers
  "do not track all memory usage"); Kafka KIP-72 bounds queued request bytes precisely because a count bounds memory
  only indirectly, and it is off by default; Cassandra 4.0 limits native-protocol bytes in flight per node and per
  client IP (wire size); HBase has a node-wide queued-call byte limit (1 GiB, checked after the whole request is
  read); CockroachDB and Presto have hierarchical byte monitors.
- **Threat:** KIP-72 already makes the "a count is not bytes" argument, so it cannot be our novelty.
- **How we defend (§8 ¶4):** §8 cites each and concedes, then narrows with the common defense above.

#### 21. JRes (OOPSLA '98); KaffeOS (OSDI '00), MVM/JSR-121/JSR-284; Resource Containers (OSDI '99) · **threat high (fix)** (JRes) · X/S

- **What they do:** JRes rewrites bytecode to charge every allocation to the allocating thread at allocation time and
  credit it on GC, with per-thread limits and callbacks; KaffeOS debits per-process heaps at allocation; Resource
  Containers charge server resources to the activity served rather than the process.
- **Threat:** JRes is the closest prior mechanism for A18 direction 1 (charge at allocation, release through GC).
- **How we defend (§8 ¶4):** Cited as prior designs. JRes is per thread, instruments every allocation (3–6 %
  overhead), has no node-wide budget across subsystems and does not derive where to charge from a bug analysis; none of
  these shipped in HotSpot, which is why application-level accounting is still needed.

#### 22. JDK direct-memory budget; Netty no-cleaner buffers · threat high (fix) / supporting · source read

- **What they do:** The JDK's `Bits.reserveMemory` charges `MaxDirectMemorySize` before allocating a direct buffer,
  releases through a Cleaner, and GCs and retries when full: the mechanism of direction 1. Netty with
  `io.netty.maxDirectMemory=-1` bypasses `Bits` and charges only its own counter; Cassandra 5.0.9 and HBase 2.6.7 run
  in this mode on JDK 11+.
- **How we defend / use:** The JDK budget is conceded as a precedent in §8 ¶4; the Netty bypass is not yet in the paper
  and can serve as a library-level example of our bypass class (README).

#### 23. Refuse or kill the largest holder (Trino, OpenSearch, Spark, CockroachDB) · threat medium–high (fix) · D

- Trino kills the query using the most memory, OpenSearch cancels tasks by bytes allocated, Spark spills the largest
  consumer, CockroachDB keeps one byte monitor per connection under a node pool. A18 direction 4 is therefore cited as
  standard practice, not claimed (README).

#### 24. Retro — Mace, Bodík, Fonseca, Musuvathi, NSDI '15 · similarity medium · threat medium · F

- **What it does:** Propagates per-workflow IDs through HDFS, YARN, MapReduce, HBase and ZooKeeper, attributes CPU,
  disk, network, thread-pool, lock and RPC-queue use, and sets per-workflow token-bucket **rates** from central
  policies. Memory is not tracked (its §7 says so).
- **How we defend (§8 ¶4):** It rate-limits workflows inside our systems but leaves memory out; a rate does not bound
  bytes already admitted and retained. A byte accountant is the memory-side complement it defers.

#### 25. SafeLoad — Wu, Li, Wang, …, Li, Chen, PVLDB '25 · similarity low · threat low · F

- **What it does:** In Alibaba AnalyticDB (C++ OLAP), rules + XGBoost + FAISS predict before execution whether a SQL
  query will OOM and reroute it to a serverless cluster; 150 M production queries.
- **How we use it (§8 ¶4):** It finds that admitting by comparing a predicted peak with free memory is unreliable, so
  an accountant must charge actual allocations, not predicted peaks.

### Group 4. Medium-threat works not yet in the paper

#### 26. LeakHunter — Zhan, He, Ming, Peng, Fu, USENIX Security '26 · threat medium · S

- LLM + static detection of resource-leak DoS in Java; 67 leaks, 15 confirmed. Difference: non-heap handles (file
  descriptors, sockets), not heap OOM, and no failing limits. **Not cited;** a reviewer may see it as prior "LLM finds
  Java resource-exhaustion DoS".

#### 27. HotFuzz — Blair, Mambretti, …, Egele, NDSS '20; TOPS '22 · threat medium · S

- Micro-fuzzing of Java methods for algorithmic-complexity DoS; the TOPS version adds spatial (memory) DoS.
  Difference: library-method level, not whole daemons reachable through the protocol, not run on clusters. **Not
  cited.**

#### 28. MPChecker (CCS '22); Crix (USENIX Security '19); LRSan (CCS '18), PeX (Sec '19) · threat medium · S

- The missing-check lineage. MPChecker finds missing permission checks in Java distributed systems; Crix infers
  missing checks by comparing peer code; LRSan finds lacking re-checks. Related to our bypass (one path skips a check
  another path applies). Difference: they target permission or kernel security checks and rely on code consensus; we
  measure memory against a documented limit. **Not cited;** one phrase at bypass is suggested.

#### 29. VulCloud — Lu, Li, ChinaXiv 2025 · threat low · F

- A study of 243 security vulnerabilities in 16 distributed cloud systems; 47 cause DoS but only 4 are OOM, with no
  breakdown; no tool, no new bugs; not peer-reviewed. Deliberately not cited.

#### 30. Industry practice: HTTP/2 2019 advisories, Rapid Reset (CVE-2023-44487), JEP 290, Thrift CVE-2020-13949 · supporting / low–medium · D

- Industry cases of limits that count the wrong quantity: six of the eight 2019 HTTP/2 advisories exhaust memory
  (flow-control windows and stream limits do not cap reply queues); in Rapid Reset "the attacker never exceeds the
  limit on concurrent open streams" yet in-flight work per connection is unbounded; JEP 290's byte limits are off by
  default; Thrift trusted a client-supplied size before allocating. They support generality, but also show that bypass
  in a single protocol is already known.
- **How we defend (§7 TODO):** Used in §7 as evidence of generality; our contribution is a systematic taxonomy with
  causes across three systems, not one protocol's incident.

#### 31. Metastable failures (OSDI '22); gray failure (HotOS '17) · threat low–medium · S

- Some of our cases leave the daemon wedged after the trigger stops (e.g. Hadoop U2: heap pinned for the NameNode's
  life; U6: RPC service dead afterwards); a possible link in the discussion; not cited.

---

## 3. The remaining low-threat works, grouped

All are "cite in a phrase or not at all"; details and links in the README.

| Group | Works | What they do | Why low |
|---|---|---|---|
| A. Agents | RepoAudit, Revelio, FuzzingBrain V2, SAILOR, AgentFlow, Agora, WASABI, agentic fuzzing / concolic, CVE-Genie, PAGENT, DrillAgent, Cve2PoC, Libro, Mu et al. | Agents for memory-safety bugs, known-CVE reproduction, consensus testing, retry bugs | C memory safety or known defects; no resource limits |
| B. LLM + static | LLift, OpenAnt, Argus, VulnLLM-R, LLMDFA | LLM-assisted static analysis | Same family as IRIS, handled there |
| C. Config / resources | pBox, ScaleCheck, config evolution (ICSE '21), "How do fixes become bugs" (cited in a §4 TODO), ctest, Violet, PCheck, Ciri, ConfLogger, LogConfigLocalizer, SlsDetector, GenKubeSec, "Rethinking misconfigurations" | Performance isolation, scale bugs, configuration testing and validation, LLM configuration checks | They validate user settings or target performance; we never change settings |
| D. OOM / exhaustion | Xu et al. JSS, worst-case fuzzers (Badger, Kelinci, Zest/JQF, PerfFuzz, Singularity, WISE, SPF-WCA, SlowFuzz), MemLock, Evil Pickles / ODDFuzz / JDD, Ghanavati et al., leak and bloat detectors, PerfBlower, AgentDoS | Worst-case inputs, memory-guided fuzzing, deserialization bombs, leak studies | Small programs or libraries; leaks are lost references, ours are live retained data. MemLock crashes only under an artificially lowered limit: the reason we insist on the shipped heap |
| E. Benchmarks | DistDebug-Bench, DDBench, CloudRaid, Mallory, Legolas | Diagnosis benchmarks for known bugs, distributed-system fuzzing and fault injection | Known-bug diagnosis or consensus/partial-failure bugs, not memory |
| F. Bug studies | COS, TaxPerf, OmegaGen, eBugs, Limplock, TaxDC, network partitions, crash recovery, upgrade failures, timeouts, fail-slow, cross-system, vicious cycles, Azure incidents, CrashTuner | Empirical studies of other failure classes | Orthogonal classes; one placing sentence |
| G. Overload | SEDA, Breakwater, Protego, DAGOR, TopFull, Rajomon, Pisces, Libra, Cake, 2DFQ, Facade, Yak, Broom | Latency/throughput overload control, multi-tenant fairness, GC for big-data JVMs | They assume the limits they set hold; memory not modelled |

---

## 4. Overall assessment by claim

| Claim | Main threats | Threat | Status |
|---|---|---|---|
| Convergence and bypass are a defect class | SmartConf (one example), cDep, Rapid Reset (one protocol), MPChecker/Crix (missing checks) | low–medium | Defended in §8 ¶1; MPChecker/Crix not yet cited |
| Unprotected accumulation | ScaleLens, DR.D | medium–high | Defended in §8 ¶2 (scale, heap, malicious-only, DR.D's assumption) |
| "First to show a count is not bytes" | SmartConf, KIP-72, ES breakers | medium | Not claimed: §8 concedes KIP-72 |
| No prior work treats a failing documented limit as a defect class | none found in 4 rounds | — | Stated in §8 ¶1 ("we are not aware of"); recheck ScaleLens before submission |
| AI pipeline as contribution | Red Team, Big Sleep, AIxCC, KNighter, AnyPoC, IRIS | high | Conceded in §8 ¶3; the pipeline is not the headline |
| V1–V7 verification protocol | AnyPoC, Code-Augur | low | Defended and supported (FaultLine, PoC-Gym) in §8 ¶3 |
| Fix / node-wide accountant | ES parent breaker, ITask, JRes, JDK `Bits`, Resource Containers, KIP-72, Cassandra limits, Trino/OpenSearch | high | §8 ¶4 concedes and narrows to "where to charge" |
| Confirmed / fixed counts | KNighter 77, AnyPoC 108, ScaleLens 5/27 | medium | Depends on upstream reports (O1/O2) |
| Shipped defaults are what runs | — (supported by Too many knobs) | — | §2 cites knobs15 |

**Bottom line.** The real threat is not that someone did the same thing, but that someone did an adjacent thing a
reviewer may not tell apart: SmartConf (one example), ScaleLens and DR.D (accumulation), and the industry precedents for
the fix. The first three are met head-on in §8, and the fix claim is already narrowed. Four search rounds found no work
that studies "a documented limit that does not bound memory" as a defect class.

## 5. Gaps still open

1. ~~PoC-Gym cited from its abstract only~~: read in full and the §8 sentence corrected (2026-12-14, `5040cc9`).
2. Recheck ScaleLens for a newer version before submission (in case it extends to failing limits).
3. MPChecker/Crix (missing checks), LeakHunter and HotFuzz are not in the paper; §8 is 939 words against a one-page
   budget; whether to add a phrase each is the owner's call.
4. The §7 generality paragraph (Rapid Reset, HTTP/2, JEP 290) is still a TODO.
5. README §3 point 6 (lead with careless-client cases, to separate us from DR.D) and point 7 (an unguided-agent
   baseline for "why not ask a coding agent directly?") still await the owner.
6. O8 second sub-item: the owner finalizes the comparison set and the positioning.
