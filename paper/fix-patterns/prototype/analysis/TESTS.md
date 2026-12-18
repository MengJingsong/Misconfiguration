# Tests of the A18 analysis scripts

Run: `python3 -I analysis/tests/run_tests.py` (exit 0 = all pass). Result on 2026-12-17, after the owner rulings and the smoke-check fixes: **83 tests, all pass** (the freeze)
(Python 3.10).

The inputs are synthetic and small, built by `tests/synth.py`: run directories in the node layout (run.log,
nm-gc.log, ledger/*.log|csv, probes, attacker logs, state), a minimal HPROF writer, and per-run result JSON for
`decide.py`. `test_decide.py` and `test_pipeline.py` use the real `plan-hadoop.json` and read the real
`hooks/hadoop/f2/budget.json` (read only), so the budget values are tested where they are used: P_ref, the H-B13 band
589,000 +/- 25 %, B, held_check.

## Per-run scripts (`tests/test_perrun.py`, 52 tests)

| Area | Test | Checks |
|---|---|---|
| held | `test_pass_at_threshold` / `test_fail_above_threshold` | old gen after = threshold passes; threshold + 1 KiB fails |
| | `test_max_over_window_and_outside_ignored` | max over the window only; GCs outside the window ignored; any cause counts |
| | `test_no_collection_in_window_is_not_measured_result` | no old-gen GC in the window: result "not measured" (the DESIGN meaning), status measured |
| | `test_missing_gc_log_is_not_measured`, `test_no_window_is_not_measured` | missing input: status "not measured", no result |
| | `test_g1_and_cms_stubs_raise` | G1 and CMS raise NotImplementedError |
| | `test_diag_dump_gc_reported` | the dumpHeap(live) GC is reported apart (E9) |
| drift | `test_a_pass_at_limit` / `test_a_fail_above_limit` | (a) abs(diff) = 0.02 B passes, 0.02 B + 1 fails (both signs) |
| | `test_a_charged_site_without_recount_is_not_measured` | a charged site without a recount: (a) not measured, drift_pass null |
| | `test_b_at_quiescent_point` | (b) at the quiescent point after the release marker (ruling Q20): family held = 0.02 B passes, + 1 fails |
| | `test_a_no_hook_site_recount_zero_by_rule` | (a) for an H-B13 site (no recount hook, ruling Q19): "(a) recount=0 by rule (no recount hook)", held = 0.02 B passes, + 1 fails |
| | `test_point_before_marker_uses_next_point` | the end-hold point precedes the release (combined-run order): the post-hold point is used; no point after the marker: not measured |
| | `test_no_quiescent_point_not_measured` | no run.log `recount:` line (run-b13.sh): (a) and (b) not measured (Q32) |
| | `test_b_missing_marker_not_measured` | a charged family with no release marker: (b) not measured |
| | `test_q32_run_b13_order` | ruling Q32: run-b13.sh order (marker, after-handling row, recount, histo end): the recount line is the H-B13 quiescent point, recount = 0 by rule; held = 0.02 B passes, + 1 fails |
| | `test_q33_excluded_site` | ruling Q33: the ProcfsBasedProcessTree thrower site is excluded from (a) with the ruling note (plan drift_a_excluded_sites); without it (a) is not measured |
| | `test_non_charging_mode_na`, `test_missing_ledger_not_measured` | STOCK/BREAKER/OFF n/a; no ledger: not measured |
| probe | `test_P_and_post_endpoint_rule` | P over ops in the window; ops at or after the endpoint count as ERR; rule not applied without endpoint.json |
| | `test_missing_probe_not_measured` | no probe log: not measured |
| endpoint | `test_oom_in_nm_log`, `test_exitutil_and_nm_exit` | OOM, ExitUtil halt and nm.exit before cluster_stop are endpoints |
| | `test_no_endpoint_and_diag_hprof_excluded` | no endpoint gives E false; `diag-0.9B.hprof` is not an endpoint; another hprof is |
| | `test_missing_logs_not_measured` | no nm.log/nm.out/endpoint.txt: not measured |
| load | `test_b8_total`, `test_b8_after_window_not_issued` | IxFloodOL fullyIssued true/false; issuance ending after the window does not count |
| | `test_b13_made` | `B13 MADE` m == N issued, m = N - 1 not |
| | `test_c1`, `test_missing_total_not_measured` | H-C1 attempted connections == c; no TOTAL: null and not measured |
| load `counts` (ruling Q1) | `test_E_false_needs_full_issue` | E 0: counts only if fully issued |
| | `test_E_true_on_plan_before_endpoint` | E: late and connErr only after t_E (S lines): counts, though not fully issued |
| | `test_E_true_late_before_endpoint` | E: late > 0 or connErr > 0 at the last S line before t_E: does not count |
| | `test_E_true_stopped_early_or_not_started` | E: attacker stopped before t_E without issuing all, or started after t_E: does not count |
| | `test_E_true_total_only` | E with only TOTAL: late = 0 and connErr = 0 counts; otherwise not measured |
| | `test_E_unknown_and_abort` | E time unknown or no endpoint.json: null; a run.log ABORT line: does not count |
| | `test_c1_connect_fail_before_or_after_endpoint` | H-C1: connect_fail before t_E does not count, after t_E counts |
| | `test_b13_made_and_absent` | H-B13: MADE m == N counts; no MADE line: null with made_line_absent |
| refusals | `test_split_and_R` | attacker/other x own/other sites; evictions attacker vs collateral; R = own-site attacker refusals + attacker evictions; agrees with a18-summary.py |
| refusals lookup (smoke-check fix) | `test_explicit_and_mismatch` | explicit a18-summary.py with the frozen hash is used; a changed copy is refused (not measured); a missing path is reported |
| | `test_node_layout_first_then_repo` | `$A18_BASE/harness` copy is used before the repo copy; absent there: the repo copy; a changed node copy is refused, no fall-through |
| | `test_R_zero_and_missing`, `test_stock_na` | R = 0 gives gt0 false; no ledger.log: not measured; STOCK n/a |
| gccost | `test_system_gc_and_assists`, `test_missing_is_not_measured` | System.gc() records and pause; GC_ASSIST ms; missing inputs |
| fingerprint | `test_hprof_sizes` | the HPROF walk and size model (instance chain, char[], unfollowed refs, array fingerprints) |
| | `test_hb8_and_hc1_specs` | the H-B8 spec (root condition on `val`, `next` excluded, LBQ attach) and the H-C1 spec (roots not counted, field `data` only) |
| | `test_pass_rule_boundaries` | holder = 1.1 x before + δ passes; holder > 1.1 x after + δ fails; between them inconclusive |
| | `test_unfollowed_breakdown` | (smoke-check fix) unfollowed refs by referring field and target class with shallow bytes; Charge/Owner expected, another class counted as unexpected; holder bytes unchanged; the ledger's own memory overhead (Charge + Owner bytes, % of holder) reported apart |
| | `test_size_check`, `test_no_dump_not_measured` | relative error; no dump: not measured with the reason |

## decide.py (`tests/test_decide.py`, 25 tests)

| Area | Test | Checks |
|---|---|---|
| E and +2 runs | `test_all_3of3_hit_and_2of3_needs_plus2` | 3/3 hit; 2/3 is mixed and makes the arm incomplete until runs 4-5 exist |
| | `test_plus2_all_prediction` | after +2 runs, 4/5 on an "all" cell is a miss |
| | `test_runs_4_5_ignored_when_not_mixed` | runs 4-5 of a 3/3 arm are ignored |
| | `test_none_partial_1of5` | 1/3 then 0/2 gives 1/5 = **partial**; 2/5 = miss |
| | `test_ge2of3` | ">= 2/3": 3/3 and 2/5 hit; 1/5 and 0/3 miss |
| | `test_not_counted_runs` | a run with load not fully issued, load not measured or endpoint not measured is not counted, so the arm is incomplete |
| | `test_x_cell_unscored` | x cells give "reported (x)" and are not in the tally; an incomplete x cell says "not scored" |
| extras | `test_P_ok_boundary` | P = 0.9 x P_ref (1.0) hits, 0.8999 misses |
| | `test_P_per_probe_combined` | LLR: per-probe P_ref (victim 0.9667): 0.9 x P_ref hits, 1e-4 below misses |
| | `test_P_missing_not_measured`, `test_false_refusals` | a missing P or missing refusals gives not measured; 1 false refusal is a miss |
| | `test_evictions_zero_and_gt0` | "0 evictions" any 1 is a miss; "evictions > 0" in 2/3 runs hits, in 1/3 misses |
| | `test_refusals_own` | "full service" (0 own refusals) and "refusals > 0" |
| voiding | `test_band` | entries at OOM at 589,000 x 1.25 and x 0.75 are not void, one entry beyond either is void; a void case makes its voidable cell "void" |
| | `test_stock_E_below_two_thirds` | STOCK 1/3: void; 2/3: not void |
| | `test_unknown`, `test_hb8_reused` | missing parameter: unknown, so not scored; H-B8 STOCK reused |
| Q3 ruling | `test_counted_by_ruling` | f2-b13-stock-1..3 with the MADE line absent are counted, the STOCK cell and voiding are evaluated, and verdicts.md prints "counted by owner ruling 2026-12-17 (MADE line absent)" for each run |
| | `test_ruling_not_used_when_made_present_or_other_run` | MADE present but not on plan: not counted; MADE present: literal rule, no note; a run not in the list: never counted by the ruling |
| protects | `test_parts` | each part on both sides: held pass / no GC (counts) / fail / missing (undetermined); drift; R = 0; R from evictions only (M2); refusals not measured |
| | `test_E_gt0_does_not_protect` | E 1/5 does not protect |
| K1 | `test_over_refusal` | component over-refusal holds with PARTITION > 0 in 2/3 runs, not in 1/3 |
| | `test_second_half` | PARTITION protects + over-refusal gives the second half; with combined D1 protecting, Hadoop meets K1 |
| fingerprint cell | `test_rule_cell` | the verdict comes from fingerprint.json; missing gives not measured |
| CLI | `test_render_deterministic` | two runs of `decide.py` give byte-identical verdicts.md, checks.md, decide.json |

## End to end (`tests/test_pipeline.py`, 6 tests)

Synthetic node-layout D1 runs (`c-b8-d1-1..3`) go through `pipeline.run_one` and `decide.Decider`: a protecting arm
(counted, E 0, P 1.0, held pass, drift pass, R > 0); held one KiB over `held_check["H-B8"]` fails protects; drift 0.02
B + 1 fails; no refusal gives R = 0, so no protects; OOM in nm.log (after the fetch completed) gives E 3/3 and counted
runs; no GC log gives protects undetermined. `test_smoke_check_report`: the smoke-check checklist marks the
real-format inputs of a synthetic run as parsed and the missing dump as CHECK.

Not covered by unit tests: `goodput.py` (reported only), the real-format parsers on node copies that are not filed
(attacker-b8.log per-second lines, container stdout). Those formats are checked in the dry run only where filed copies
exist (`dry-run/coverage.md`).
