# SCRUB NOTES — for the owner only. DO NOT ATTACH this file.

Attach: `README.txt`, `HeaderStall.java`, optionally `suggested-mitigation-PBHelperClient.java.diff` (send the files, not the
folder: the folder name carries the internal case ID).
Not attached: `run.sh`, `batch.sh` (node paths, user names), `authcheck*.py`, `verdict*.py`, `summarize.py`,
`dump-analyze.sh`, `excerpt.sh`, `stw.py`, `spec-*.txt`, `tests/`, `Selftest.java`, `Complete.java`,
`DnProbe.java` (victim workload; optional in the draft, not needed to reproduce, and its comments name internal labels and `/user/victim`).

## Sources (prepared 2026-12-10)

| Attachment | Source |
|---|---|
| `HeaderStall.java` | `experiments/OOM-exp/hadoop/kerberos/B32/harness/HeaderStall.java` |
| `suggested-mitigation-PBHelperClient.java.diff` | `experiments/OOM-exp/hadoop/cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/harness/i1/pbhelperclient-i1.diff` |

## Changes

`HeaderStall.java`:
- Header comment rewritten (removed "U32 attacker (design §2.5)", the arm names "T, CA, CB, R0 a/b/e", "UF, R0 g",
  "CC, R0 f", "F", "3-b B32-sec arm ENC"); watchdog comment "(§2.7 per-run abort)" removed.
- Removed modes `complete`, `fin` and `selftest` (they need `Complete.java`/`Selftest.java` and Hadoop jars; they were
  controls, not the trigger) with `sendComplete`, `sendFin`, `--bpid`, `--name-len`; an unknown mode now exits with a usage line.
  `continueOnClose` was forced on in `complete` mode; now only `--continue-on-close 1`.
- Removed `--histo-at`/`--histo-cmd` and `--end-cmd` (ran shell commands: heap histograms, dumps).
- `--host` defaults to 127.0.0.1 (was required), `--log` defaults to `headerstall.jsonl` (was required; null → crash); new `--dry-run 1`.
- Log key `closed_by_attacker` → `closed_by_client`.
- Preambles (`stallPreamble`, `ufPreamble`, `encPreamble`), fill loop, trickle, phases A/P/hold/R, watchdog unchanged.
- The control "complete op headers (31 connections)" mentioned in the report cannot be run with this copy (needs `complete` mode); the README lists only the CA/CB controls.

`suggested-mitigation-PBHelperClient.java.diff` (from `pbhelperclient-i1.diff`), rebuilt with `diff -u` against the 3.4.2 file:
- `U32_MAX_VINT_PREFIXED_LEN` → `MAX_VINT_PREFIXED_LEN`; comment "U32 I1 diagnostic cap (OOM-exp case U32, design 2.8)" → neutral one-line comment.
- Dropped the instrumentation (the slf4j `LOG`, `u32MaxSeen`, and the "U32-I1 largest vintPrefixed length so far" log line).
  The cap check itself (`size < 0 || size > 64 KiB` → `IOException`) is unchanged.
- Header timestamps (with time zone `-0700`) replaced by `a/` `b/` repo paths.

## Behaviour check (nothing connected)

- `javac` (1.8.0) compiles `HeaderStall.java` alone (no other classes on the classpath).
- `--dry-run 1` preambles: `stall` `00 1C 51 FF FF FF FF 07 0A 80 E0 FF FF 07 12 80 C0 FF FF 07`; `uf` `00 1C 51 FF FF FF FF 07`;
  `enc` `DE AD BE EF FF FF FF FF 07 12 80 C0 FF FF 07` — identical to the preambles recorded in the original runs'
  `att.jsonl` start events and in `kerberos/B32/RESULTS.md`.
- `patch -p1 --dry-run` of the diff against `systems/hadoop/source` (3.4.2) `PBHelperClient.java`: applies cleanly
  (`IOException` is already imported there).

## Scan

Same grep as in the hand-back report over the three attachment files: no hits (one false hit, the log key `closed_by_attacker`, renamed).

## Note for the report text

The draft body names `DnProbe.java` as optional; it is not prepared here. Drop that mention or ask for a scrubbed copy.
