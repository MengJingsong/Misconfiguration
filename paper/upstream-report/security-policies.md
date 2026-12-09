# Security-reporting policies of Hadoop, HBase and Cassandra (TODO A4)

*Read 2026-12-09 for the 2026-12-10 meeting on how to report (TODO O1). Facts from the pages listed at the end; the
"What it means for us" lines are the AI's reading, not the projects' words.*

## 1. Summary

| | Hadoop | HBase | Cassandra |
|---|---|---|---|
| **Where to report** | `security@hadoop.apache.org` (private list; no subscription needed to post) | `security@apache.org` (SECURITY.md and the Security Model; the legacy reference guide still says `private@hbase.apache.org`) | `security@apache.org` (SECURITY.md) |
| **Private first?** | yes (ASF: "report … to one of our private security mailing lists first, before disclosing them in a public forum") | yes: "Please do not use JIRA or any public channel for security reports" | yes: "Do not open public GitHub issues or pull requests for security reports" |
| **Written threat model** | none; only a CVE list | **yes** (`hbase.apache.org/security-model`) | **yes** (`security-model.adoc` in the repo) |
| **Insecure configuration** | not addressed | **out of scope**: "Vulnerability reports that assume or require an insecure configuration as part of an attack chain are not valid security reports" (auth or authz unconfigured) | **out of scope**: the model "assumes that Apache Cassandra has been configured correctly … with its strongest security settings applied"; reports that do not adhere "may not be accepted"; baseline includes `internode_encryption: all` with mutual TLS |
| **DoS / resource exhaustion** | not addressed (one CVE lists DoS as the impact of a heap overflow) | not in the "considered a vulnerability" list, nor in the "not considered" list; hardening suggestions go to JIRA | threat 4 (CWE-400) names "Authenticated users executing resource-exhaustive queries" as an attack vector and lists authenticated users' expensive queries as a **residual risk**; volumetric DDoS out of scope |
| **Timeline / embargo** | none stated; report-to-announcement in the CVE list ≈ 3–19 months | none stated (follows ASF) | none stated (follows ASF) |
| **Publication guidance** | none | none | none |

ASF process (`apache.org/security/committers.html`): the project acknowledges, accepts or rejects, requests a CVE (only the
ASF Security Team allocates them), fixes on the private list, then releases and announces; "This is the first point that
any information regarding the vulnerability is made public." No fixed acknowledgement time or embargo length. Reports
should contain "enough information to enable people to assess the risk … and no more." The security lists "cannot
accept regular bug reports".

## 2. What it means for the proposed first wave (AI's reading)

The proposed first wave (`README.md` §2) was chosen on 2026-12-08, before the HBase results and the Kerberos re-runs.

| # | Report | Holds with the project's security settings on? | Likely reception on the security list |
|---|---|---|---|
| 1 | Cassandra forged internode peer (B31, B30, U18) | **No** under the model's baseline: `internode_encryption: all` + `require_client_auth: true` (or `MutualTlsInternodeAuthenticator`) refuses the peer (`stage3b-client-trigger/B30.md`); holds with TLS but no client auth, and with `dc`/`rack` | likely **rejected as out of scope**; better as a public JIRA on the **insecure default** (AllowAll internode, no TLS) |
| 2–4 | Cassandra B9, B13, B19 (pre-auth) | **Yes**: B9 and B13 confirmed with `PasswordAuthenticator` + `CassandraAuthorizer` by a client that never logs in; B19 confirmed 1/1 the same way (3-b confirm of 2026-11-23, `stage3b-client-trigger/B19.md`; corrected 2026-12-09 — this line first said "by code") | strongest candidates: an unauthenticated actor exploiting the network stack is inside the model |
| 5 | Hadoop C5 | needs any Kerberos principal (K-ANY 3/3; no credential refused) | authenticated-user DoS; Hadoop states no scope, so uncertain |
| 6 | Hadoop B32 | **yes**, no credential under Kerberos + SASL (strict 5/6, lenient 5/5) | strong |
| 7 | Hadoop C1 | **yes**, no credential under Kerberos (K-T2G 3/3) | strong |
| 8 | Hadoop U11 | `simple` only (Kerberos arm not run) | weak; likely "not a vulnerability under `simple`" |

HBase (not in the first wave; `candidates.py` covers Cassandra and Hadoop only): B1, B11 confirmed under
`AccessController` + `simple` (no KDC), so with authentication **not** configured; B3, U5, B2, B4 reach the RegionServer
or HMaster as "any authenticated principal, no grant" **by code** under Kerberos, not run. Under the Security Model a
report must not need auth unconfigured, and DoS is not listed as a vulnerability, so the HBase cases most likely go to
public JIRA as hardening, unless a Kerberos run shows a principal with no grant can kill a server (B3 is the strongest:
`new`, kills RS and HMaster, before any AccessController check).

**The general tension.** The paper's scope is **shipped defaults**; both written threat models put **insecure defaults
out of scope**. So the security lists will take only cases that also hold with authentication (and for Cassandra,
internode mutual TLS) on. Everything else is a public-JIRA bug or a report about an insecure default.

## 3. Sources (read 2026-12-09)

- ASF: https://www.apache.org/security/ · https://www.apache.org/security/committers.html
- Hadoop: https://hadoop.apache.org/cve_list.html · https://hadoop.apache.org/mailing_lists.html (`hadoop.apache.org/security.html` is 404)
- HBase: https://github.com/apache/hbase/blob/master/SECURITY.md · https://hbase.apache.org/security-model/ · https://hbase.apache.org/book.html (legacy reference guide)
- Cassandra: https://github.com/apache/cassandra/blob/trunk/SECURITY.md · https://github.com/apache/cassandra/blob/trunk/doc/modules/cassandra/pages/reference/security-model.adoc (the out-of-scope list was read from a summary of the page's last part, not verbatim) · `cassandra.apache.org/_/security.html` is 404
