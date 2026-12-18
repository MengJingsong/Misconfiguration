"""Unit tests of the per-run scripts on small synthetic run directories (both sides of every threshold; missing inputs
give "not measured", never a pass)."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth as S  # noqa: E402
import a18common as C  # noqa: E402
import drift, endpoint, fingerprint, gccost, held, load, probe, refusals  # noqa: E402

CASES = os.path.join(S.ANALYSIS, "cases.json")
SPECS = C.load_json(os.path.join(S.ANALYSIS, "fingerprint-specs.json"))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="a18-test-")
        self.err = contextlib.redirect_stderr(io.StringIO())
        self.err.__enter__()

    def tearDown(self):
        self.err.__exit__(None, None, None)
        shutil.rmtree(self.tmp)

    def run_dir(self, name="r1"):
        d = os.path.join(self.tmp, name)
        os.makedirs(d)
        return d


# ---------------------------------------------------------------------------------------------- held.py
class TestHeld(Base):
    THR = 1000 * 1024

    def mk(self, after_k, t=S.T0 + 10, flags="-XX:+UseParallelGC"):
        r = self.run_dir("r-%s" % flags.strip("-X:+"))
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(t, after_k)], flags)
        return r

    def test_pass_at_threshold(self):
        o = held.analyse(self.mk(1000), self.THR, "test")
        self.assertEqual((o["status"], o["result"], o["max_old_after"]), ("measured", "pass", self.THR))

    def test_fail_above_threshold(self):
        o = held.analyse(self.mk(1001), self.THR, "test")
        self.assertEqual(o["result"], "fail")

    def test_max_over_window_and_outside_ignored(self):
        r = self.run_dir()
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(S.T0 - 5, 5000), S.full_gc(S.T0 + 1, 900), S.full_gc(S.T0 + 2, 999, "System.gc()"),
                        S.full_gc(S.T1 + 5, 5000)])
        o = held.analyse(r, self.THR, "test")
        self.assertEqual((o["result"], o["max_old_after"], o["old_gen_collections_in_window"]), ("pass", 999 * 1024, 2))

    def test_no_collection_in_window_is_not_measured_result(self):
        o = held.analyse(self.mk(10, t=S.T0 - 1), self.THR, "test")
        self.assertEqual((o["status"], o["result"], o["reason"]),
                         ("measured", "not measured", "no old-generation collection in the window"))

    def test_missing_gc_log_is_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        o = held.analyse(r, self.THR, "test")
        self.assertEqual(o["status"], "not measured")
        self.assertNotIn("result", o)

    def test_no_window_is_not_measured(self):
        r = self.run_dir()
        S.runlog(r, end=False)
        S.nm_gc_log(r, [S.full_gc(S.T0 + 1, 1)])
        self.assertEqual(held.analyse(r, self.THR, "test")["status"], "not measured")

    def test_g1_and_cms_stubs_raise(self):
        with self.assertRaises(NotImplementedError):
            held.analyse(self.mk(1, flags="-XX:+UseG1GC"), self.THR, "test")
        with self.assertRaises(NotImplementedError):
            held.analyse(self.mk(1, flags="-XX:+UseConcMarkSweepGC"), self.THR, "test")

    def test_diag_dump_gc_reported(self):
        r = self.run_dir()
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(S.T0 + 3, 1001, "Heap Dump Initiated GC")])
        o = held.analyse(r, self.THR, "test")
        self.assertEqual((o["result"], o["diag_dump_gc"]["result"]), ("fail", "fail"))


# ---------------------------------------------------------------------------------------------- drift.py
class TestDrift(Base):
    B = 1000000          # limit = 0.02 B = 20000

    def mk(self, diffs, mode="D1", fam_rows=None, extra=(), recount=True):
        r = self.run_dir()
        S.runlog(r, mode=mode, extra=extra)
        site = "H-B8.entry@IndexCache"
        rows = fam_rows or [S.csv_row(S.T0 + 1, {site: 50000}, {"H-B8": 50000}, mode=mode)]
        S.ledger_csv(r, rows)
        if recount:
            S.recount_log(r, ["%.3f %s 50000 %d %d" % (S.T0 + 2 + i, site, 50000 - d, d) for i, d in enumerate(diffs)])
        return r

    def test_a_pass_at_limit(self):
        o = drift.analyse(self.mk([20000, -20000]), self.B)
        self.assertEqual((o["a"]["status"], o["drift_pass"]), ("pass", True))

    def test_a_fail_above_limit(self):
        o = drift.analyse(self.mk([0, -20001]), self.B)
        self.assertEqual((o["a"]["status"], o["drift_pass"]), ("fail", False))

    def test_a_charged_site_without_recount_is_not_measured(self):
        o = drift.analyse(self.mk([], recount=False), self.B)
        self.assertEqual((o["a"]["status"], o["drift_pass"]), ("not measured", None))

    # Owner rulings 2026-12-17: Q19 (no-hook sites: recount = 0 by rule at the quiescent point) and Q20 ((b) at the
    # post-attack quiescent point after the family's release marker). Quiescent points = run.log "recount:" lines.
    SITE13 = "H-B13.list@RawLocalFileSystem"
    MK13 = "H-B13 attacker container failure handled"

    def mk13(self, held_at_point, points=(S.T0 + 35,), marker=S.T0 + 30, site_held=None):
        extra = [(t, "recount: ") for t in points] + ([(marker, self.MK13)] if marker else [])
        rows = [S.csv_row(S.T0 + 1, {self.SITE13: 900000}, {"H-B13": 900000})]
        rows += [S.csv_row(t + 1, {self.SITE13: held_at_point if site_held is None else site_held},
                           {"H-B13": held_at_point}) for t in points]
        return self.mk([], fam_rows=rows, extra=extra, recount=False)

    def test_b_at_quiescent_point(self):
        for held, exp in ((20000, True), (20001, False)):
            o = drift.analyse(self.mk13(held), self.B)
            self.assertEqual((o["b"]["status"], o["drift_pass"]), ("pass" if exp else "fail", exp), o["b"])
            shutil.rmtree(os.path.join(self.tmp, "r1"))

    def test_a_no_hook_site_recount_zero_by_rule(self):
        for held, exp in ((20000, "pass"), (20001, "fail")):
            o = drift.analyse(self.mk13(0, site_held=held), self.B)
            row = [x for x in o["a"]["rows"] if x["site"] == self.SITE13][0]
            self.assertEqual((row["kind"], row["recount"], row["held"], row["result"], o["a"]["status"]),
                             ("(a) recount=0 by rule (no recount hook)", 0, held, exp, exp))
            shutil.rmtree(os.path.join(self.tmp, "r1"))

    def test_point_before_marker_uses_next_point(self):
        # combined-run order: end-hold recount before the release (H-C1 close), post-hold recount after it
        o = drift.analyse(self.mk13(5, points=(S.T0 + 20, S.T0 + 40), marker=S.T0 + 30), self.B)
        self.assertEqual((o["release"]["H-B13"]["point"], o["drift_pass"]), (round(S.T0 + 40, 3), True))
        shutil.rmtree(os.path.join(self.tmp, "r1"))
        o = drift.analyse(self.mk13(5, points=(S.T0 + 20,), marker=S.T0 + 30), self.B)
        self.assertEqual((o["a"]["status"], o["b"]["status"], o["drift_pass"]), ("not measured", "not measured", None))

    def test_no_quiescent_point_not_measured(self):
        # run-b13.sh calls no recount(): no quiescent point
        o = drift.analyse(self.mk13(5, points=()), self.B)
        self.assertEqual((o["a"]["status"], o["b"]["status"], o["drift_pass"]), ("not measured", "not measured", None))

    def test_q32_run_b13_order(self):
        """Ruling Q32: run-b13.sh order: marker, "after handling: ledger:" row, recount(), histo end. The recount line
        is the H-B13 quiescent point; H-B13 sites get recount = 0 by rule there."""
        for held, exp in ((20000, True), (20001, False)):
            r = self.run_dir()
            S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=500", extra=[
                (S.T0 + 30, self.MK13 + "; made: B13 MADE 500"), (S.T0 + 31, "after handling: ledger: x"),
                (S.T0 + 44, "recount: "), (S.T0 + 45, "histo end: IndexInformation=0")])
            S.ledger_csv(r, [S.csv_row(S.T0 + 5, {self.SITE13: 900000}, {"H-B13": 900000}),
                             S.csv_row(S.T0 + 31, {self.SITE13: 500000}, {"H-B13": 500000}),
                             S.csv_row(S.T0 + 44.5, {self.SITE13: held}, {"H-B13": held})])
            o = drift.analyse(r, self.B)
            row = [x for x in o["a"]["rows"] if x["site"] == self.SITE13][0]
            self.assertEqual((o["release"]["H-B13"]["point"], row["recount"], row["held"], o["drift_pass"]),
                             (round(S.T0 + 44, 3), 0, held, exp))
            shutil.rmtree(r)

    def test_q33_excluded_site(self):
        site = "H-B8.thrower@ProcfsBasedProcessTree:486"
        plan = C.load_json(os.path.join(S.ANALYSIS, "plan-hadoop.json"))
        ex = plan["drift_a_excluded_sites"]
        self.assertEqual(ex, {site: "excluded by ruling Q33: not attacker holder state; per-call batch released by "
                                    "phantom"})
        r = self.mk([0], fam_rows=[S.csv_row(S.T0 + 1, {"H-B8.entry@IndexCache": 50000, site: 999999},
                                             {"H-B8": 1049999})])
        self.assertEqual(drift.analyse(r, self.B)["a"]["status"], "not measured")      # without the ruling
        o = drift.analyse(r, self.B, ex)
        row = [x for x in o["a"]["rows"] if x["site"] == site][0]
        self.assertEqual((row["result"], row["kind"], o["a"]["status"], o["drift_pass"]),
                         ("excluded", ex[site], "pass", True))

    def test_b_missing_marker_not_measured(self):
        o = drift.analyse(self.mk13(5, marker=None), self.B)
        self.assertEqual((o["b"]["status"], o["drift_pass"]), ("not measured", None))
        self.assertEqual(o["b"]["families_without_release_marker"], ["H-B13"])

    def test_non_charging_mode_na(self):
        for m in ("STOCK", "BREAKER", "OFF"):
            o = drift.analyse(self.mk([999999], mode=m), self.B)
            self.assertEqual((o["status"], o["drift_pass"]), ("n/a", "n/a"))
            shutil.rmtree(os.path.join(self.tmp, "r1"))

    def test_missing_ledger_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        self.assertEqual(drift.analyse(r, self.B)["status"], "not measured")


# ---------------------------------------------------------------------------------------------- probe.py
class TestProbe(Base):
    def test_P_and_post_endpoint_rule(self):
        r = self.run_dir()
        S.runlog(r)
        S.probe_log(r, "probe-nm.log", [(S.T0 - 1, "OK", 5)] + [(S.T0 + i, "OK", 5) for i in range(1, 11)])
        ep = os.path.join(self.tmp, "ep.json")
        with open(ep, "w") as f:
            json.dump({"status": "measured", "E": True, "t_endpoint": S.T0 + 6}, f)
        o = probe.analyse(r, ep)
        p = o["probes"]["probe-nm.log"]
        self.assertEqual((p["ops"], p["ok_before_endpoint_rule"], p["ok"], p["P"]), (10, 10, 5, 0.5))
        self.assertTrue(o["post_endpoint_rule"].startswith("applied"))
        o = probe.analyse(r, None)
        self.assertEqual((o["probes"]["probe-nm.log"]["P"], o["post_endpoint_rule"]), (1.0, "not applied (no endpoint.json)"))

    def test_missing_probe_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        o = probe.analyse(r, None)
        self.assertEqual(o["status"], "not measured")


# ---------------------------------------------------------------------------------------------- endpoint.py
class TestEndpoint(Base):
    def test_oom_in_nm_log(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "logs", "nm.log"), "2026-12-17 10:00:00,000 INFO start\n"
            "2026-12-17 10:00:05,500 FATAL x: java.lang.OutOfMemoryError: Java heap space\n")
        o = endpoint.analyse(r, CASES)
        self.assertEqual((o["E"], o["kinds"]), (True, ["oom"]))

    def test_no_endpoint_and_diag_hprof_excluded(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "logs", "nm.log"), "2026-12-17 10:00:00,000 INFO fine\n")
        S.w(os.path.join(r, "diag-0.9B.hprof"), "x")
        o = endpoint.analyse(r, CASES)
        self.assertEqual(o["E"], False)
        S.w(os.path.join(r, "java_pid1.hprof"), "x")
        self.assertEqual(endpoint.analyse(r, CASES)["kinds"], ["hprof"])

    def test_exitutil_and_nm_exit(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "logs", "nm.log"), "2026-12-17 10:00:00,000 ERROR ExitUtil: Halt with status 1\n")
        S.w(os.path.join(r, "nm.exit"), "exit=137 %d\n" % int((S.T0 + 5) * 1000))
        o = endpoint.analyse(r, CASES)
        self.assertEqual(o["kinds"], ["exitutil_halt", "process_exit"])

    def test_missing_logs_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        self.assertEqual(endpoint.analyse(r, CASES)["status"], "not measured")


# ---------------------------------------------------------------------------------------------- load.py
class TestLoad(Base):
    def test_b8_total(self):
        for fi, exp in (("true", True), ("false", False)):
            r = self.run_dir("b8-" + fi)
            S.runlog(r, extra=[(S.T0 + 20, "H-B8 fetch end: TOTAL sent=100 k=100 refusedA18=0 late=0 connErr=0 "
                                            "seconds=1.0 fullyIssued=%s" % fi)])
            self.assertEqual(load.analyse(r)["fully_issued"], exp)

    def test_b8_after_window_not_issued(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "attacker-b8.log"), "%d TOTAL sent=100 k=100 late=0 fullyIssued=true\n" % int((S.T1 + 1) * 1000))
        self.assertEqual(load.analyse(r)["fully_issued"], False)

    def test_b13_made(self):
        for made, exp in ((500, True), (499, False)):
            r = self.run_dir("b13-%d" % made)
            S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=500",
                     extra=[(S.T0 + 5, "made: B13 MADE %d" % made)])
            self.assertEqual(load.analyse(r)["fully_issued"], exp)

    def test_missing_total_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        o = load.analyse(r)
        self.assertEqual((o["status"], o["fully_issued"]), ("not measured", None))

    def test_c1(self):
        r = self.run_dir()
        S.runlog(r, start="H-C1 attacker: c=3 port=8040")
        S.w(os.path.join(r, "c1-attacker.log"), "\n".join(json.dumps(x) for x in (
            {"ev": "sent", "lport": 1}, {"ev": "sent", "lport": 2}, {"ev": "connect_fail"},
            {"ev": "sent_done", "t": S.T0 + 3, "stop_reason": "cap"})) + "\n")
        self.assertEqual(load.analyse(r)["fully_issued"], True)


class TestLoadCountsQ1(Base):
    """Owner ruling 2026-12-17 on Q1: E false -> fully issued; E true -> on plan up to the endpoint time t_E."""
    TE = S.T0 + 50

    def ep(self, E, tE=None):
        p = os.path.join(self.tmp, "ep-%s-%s.json" % (E, tE))
        with open(p, "w") as f:
            json.dump({"status": "measured", "E": E, "t_endpoint": tE}, f)
        return p

    def b8(self, name, total, slines=(), t_total=S.T0 + 80, extra=(), start="H-B8 fetch keys=100"):
        r = self.run_dir(name)
        S.runlog(r, start=start, extra=list(extra))
        lines = ["S %d offered=1 sent=1 k=1 refusedA18=0 connErr=%d late=%d" % (int(t * 1000), ce, late)
                 for t, late, ce in slines]
        lines.append("%d TOTAL %s" % (int(t_total * 1000), total))
        S.w(os.path.join(r, "attacker-b8.log"), "\n".join(lines) + "\n")
        return r

    LATE_AFTER = "sent=60 k=50 refusedA18=0 late=40 connErr=900 fullyIssued=false"

    def test_E_false_needs_full_issue(self):
        r = self.b8("f", "sent=100 k=100 late=0 connErr=0 fullyIssued=false")
        self.assertEqual(load.analyse(r, self.ep(False))["counts"], False)
        r = self.b8("t", "sent=100 k=100 late=0 connErr=0 fullyIssued=true", t_total=S.T0 + 20)
        self.assertEqual(load.analyse(r, self.ep(False))["counts"], True)

    def test_E_true_on_plan_before_endpoint(self):
        # late and connection errors only after t_E (the NM is dying): counts
        r = self.b8("ok", self.LATE_AFTER, slines=[(S.T0 + 10, 0, 0), (self.TE - 1, 0, 0), (self.TE + 5, 40, 900)])
        o = load.analyse(r, self.ep(True, self.TE))
        self.assertEqual((o["fully_issued"], o["counts"]), (False, True))

    def test_E_true_late_before_endpoint(self):
        r = self.b8("late", self.LATE_AFTER, slines=[(S.T0 + 10, 0, 0), (self.TE - 1, 3, 0)])
        self.assertEqual(load.analyse(r, self.ep(True, self.TE))["counts"], False)
        r = self.b8("cerr", self.LATE_AFTER, slines=[(self.TE - 1, 0, 2)])
        self.assertEqual(load.analyse(r, self.ep(True, self.TE))["counts"], False)

    def test_E_true_stopped_early_or_not_started(self):
        r = self.b8("stop", "sent=60 k=60 late=0 connErr=0 fullyIssued=false", slines=[(S.T0 + 10, 0, 0)],
                    t_total=S.T0 + 20)
        self.assertEqual(load.analyse(r, self.ep(True, self.TE))["counts"], False)
        r = self.b8("late-start", "sent=100 k=100 late=0 connErr=0 fullyIssued=true")
        self.assertEqual(load.analyse(r, self.ep(True, S.T0 - 1))["counts"], False)

    def test_E_true_total_only(self):
        r = self.b8("tot-ok", "sent=100 k=100 late=0 connErr=0 fullyIssued=true", t_total=S.T0 + 20)
        self.assertEqual(load.analyse(r, self.ep(True, self.TE))["counts"], True)
        r = self.b8("tot-nm", self.LATE_AFTER)
        o = load.analyse(r, self.ep(True, self.TE))
        self.assertEqual(o["counts"], None)
        self.assertIn("not measured", o["counts_why"])

    def test_E_unknown_and_abort(self):
        r = self.b8("u", "sent=100 k=100 late=0 connErr=0 fullyIssued=true", t_total=S.T0 + 20)
        self.assertEqual(load.analyse(r, self.ep(True, None))["counts"], None)
        self.assertEqual(load.analyse(r, None)["counts"], None)
        r = self.b8("ab", "sent=100 k=100 late=0 connErr=0 fullyIssued=true", t_total=S.T0 + 20,
                    extra=[(S.T0 + 5, "ABORT port 8040 busy")])
        self.assertEqual(load.analyse(r, self.ep(False))["counts"], False)

    def test_c1_connect_fail_before_or_after_endpoint(self):
        for t_fail, exp in ((self.TE - 1, False), (self.TE + 1, True)):
            r = self.run_dir("c1-%d" % exp)
            S.runlog(r, start="H-C1 attacker: c=3 port=8040")
            S.w(os.path.join(r, "c1-attacker.log"), "\n".join(json.dumps(x) for x in (
                {"ev": "sent", "lport": 1, "t": S.T0 + 1}, {"ev": "sent", "lport": 2, "t": S.T0 + 2},
                {"ev": "connect_fail", "t": t_fail}, {"ev": "sent_done", "t": t_fail + 0.1})) + "\n")
            self.assertEqual(load.analyse(r, self.ep(True, self.TE))["counts"], exp)

    def test_b13_made_and_absent(self):
        r = self.run_dir("m")
        S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=500",
                 extra=[(S.T0 + 5, "made: B13 MADE 500")])
        self.assertEqual(load.analyse(r, self.ep(True, self.TE))["counts"], True)
        r = self.run_dir("a")
        S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=500")
        o = load.analyse(r, self.ep(True, self.TE))
        self.assertEqual((o["counts"], o["made_line_absent"]), (None, True))


# ---------------------------------------------------------------------------------------------- refusals.py
class TestRefusals(Base):
    def test_split_and_R(self):
        r = self.run_dir()
        S.runlog(r)
        S.w(os.path.join(r, "state"), "job=job_1_7\n")
        t = S.T0 + 1
        S.ledger_log(r, [
            "%.3f - - 0 0 1000000 D1 START budget=1000000" % (t - 5),
            "%.3f H-B8.entry@IndexCache JOB:job_1_7 100 5 1000000 D1 REFUSE" % t,          # attacker, own site
            "%.3f H-B8.counter@IndexCache JOB:job_1_7 100 5 1000000 D1 REFUSE" % t,        # attacker, own (SIMPLE)
            "%.3f H-C1.frame@Server CONN:1.2.3.4:999#1 100 5 1000000 D1 REFUSE" % t,       # other, own site
            "%.3f H-B8.breaker@IndexCache JOB:job_1_8 100 5 1000000 D1 REFUSE" % t])       # other, other site
        S.w(os.path.join(r, "ledger", "hook-events.log"),
            "%.3f H-B8.entry@IndexCache JOB:job_1_7 300 1 0 D1 EVICT count=3\n"
            "%.3f H-B8.entry@IndexCache JOB:job_1_9 100 1 0 D1 EVICT count=1\n" % (t, t))
        o = refusals.analyse(r)
        self.assertEqual(o["status"], "measured")
        rf = o["refusals"]
        self.assertEqual((rf["attacker_own_sites"]["count"], rf["other_own_sites"]["count"],
                          rf["other_other_sites"]["count"], o["refusals_total"]), (2, 1, 1, 4))
        self.assertEqual((o["evictions"]["attacker"]["count"], o["evictions"]["collateral"]["count"]), (3, 1))
        self.assertEqual(o["R_attacker"], {"refusals_own_sites": 2, "evictions_of_attacker_entries": 3, "gt0": True})
        self.assertTrue(o["consistent_with_a18_summary"])

    def test_R_zero_and_missing(self):
        r = self.run_dir()
        S.runlog(r)
        S.ledger_log(r, ["%.3f - - 0 0 1000000 D1 START budget=1000000" % S.T0])
        o = refusals.analyse(r)
        self.assertEqual((o["R_attacker"]["gt0"], o["refusals_total"]), (False, 0))
        os.remove(os.path.join(r, "ledger", "ledger.log"))
        self.assertEqual(refusals.analyse(r)["status"], "not measured")

    def test_stock_na(self):
        r = self.run_dir()
        S.runlog(r, mode="STOCK")
        self.assertEqual(refusals.analyse(r)["status"], "n/a")


class TestSummaryLookup(Base):
    """Smoke-check fix 2026-12-17 (Q26): a18-summary.py lookup order and the frozen sha256."""
    def mkrun(self):
        r = self.run_dir()
        S.runlog(r)
        S.ledger_log(r, ["%.3f - - 0 0 1000000 D1 START budget=1000000" % S.T0])
        return r

    def test_explicit_and_mismatch(self):
        r = self.mkrun()
        self.assertEqual(refusals.analyse(r, refusals.REPO_SUMMARY)["status"], "measured")
        bad = os.path.join(self.tmp, "a18-summary.py")
        with open(refusals.REPO_SUMMARY) as f, open(bad, "w") as g:
            g.write(f.read() + "\n# changed\n")
        o = refusals.analyse(r, bad)
        self.assertEqual(o["status"], "not measured")
        self.assertIn("refused", o["reason"])
        self.assertIn("missing", refusals.analyse(r, os.path.join(self.tmp, "nope.py"))["reason"])

    def test_node_layout_first_then_repo(self):
        r = self.mkrun()
        base = os.path.join(self.tmp, "base")
        old = os.environ.get("A18_BASE")
        try:
            os.environ["A18_BASE"] = base                 # no node copy: the repo copy is used
            self.assertEqual(refusals.find_summary(), (refusals.REPO_SUMMARY, None))
            os.makedirs(os.path.join(base, "harness"))
            node = os.path.join(base, "harness", "a18-summary.py")
            shutil.copy(refusals.REPO_SUMMARY, node)      # node copy with the frozen hash: used first
            self.assertEqual(refusals.find_summary(), (node, None))
            self.assertEqual(refusals.analyse(r)["a18_summary"]["path"], os.path.abspath(node))
            with open(node, "a") as f:                    # node copy changed: refused, no fall-through to the repo
                f.write("# changed\n")
            p, why = refusals.find_summary()
            self.assertEqual(p, node)
            self.assertIn("refused", why)
            self.assertEqual(refusals.analyse(r)["status"], "not measured")
        finally:
            if old is None:
                os.environ.pop("A18_BASE", None)
            else:
                os.environ["A18_BASE"] = old


# ---------------------------------------------------------------------------------------------- gccost.py
class TestGcCost(Base):
    def test_system_gc_and_assists(self):
        r = self.run_dir()
        S.runlog(r)
        S.nm_gc_log(r, [S.full_gc(S.T0 + 1, 10, "System.gc()"), S.full_gc(S.T0 + 2, 10, "Ergonomics")])
        S.ledger_log(r, ["%.3f H-B8.entry@IndexCache JOB:j 0 0 1 D1 GC_ASSIST ms=7" % (S.T0 + 1)])
        S.ledger_csv(r, [S.csv_row(S.T0 + 3, {}, {})])
        o = gccost.analyse(r)
        self.assertEqual(o["status"], "measured")
        self.assertEqual(o["ledger"]["gc_assist_ms_total"], 7)
        s = json.dumps(o["gc_log"])
        self.assertIn("0.5", s)

    def test_missing_is_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        self.assertEqual(gccost.analyse(r)["status"], "not measured")


# ---------------------------------------------------------------------------------------------- fingerprint.py + hprof.py
class TestFingerprint(Base):
    """H-B13 spec: DeprecatedRawLocalFileStatus -> Path -> URI -> String -> char[]. Sizes (compressed oops):
    status 32 (other ref + FileStatus path ref + length long: 12+4+4+8 -> 32), Path 16, URI 16, String 24 (value ref +
    hash int), char[10] 40 = 128; the HashMap reached through 'other' is not followed; unrelated objects not counted."""
    ST = "org.apache.hadoop.fs.RawLocalFileSystem$DeprecatedRawLocalFileStatus"

    def dump(self, path):
        h = S.HprofWriter()
        h.cls_("java.lang.Object", [])
        h.cls_("java.lang.String", [("value", "ref"), ("hash", "int")], "java.lang.Object")
        h.cls_("java.net.URI", [("string", "ref")], "java.lang.Object")
        h.cls_("org.apache.hadoop.fs.Path", [("uri", "ref")], "java.lang.Object")
        h.cls_("org.apache.hadoop.fs.FileStatus", [("path", "ref"), ("length", "long")], "java.lang.Object")
        h.cls_(self.ST, [("other", "ref")], "org.apache.hadoop.fs.FileStatus")
        h.cls_("java.util.HashMap", [("table", "ref")], "java.lang.Object")
        ca = h.prim_array("char", 10)
        s = h.inst("java.lang.String", {"value": ca})
        u = h.inst("java.net.URI", {"string": s})
        p = h.inst("org.apache.hadoop.fs.Path", {"uri": u})
        other = h.inst("java.util.HashMap", {"table": h.prim_array("byte", 1000)})   # not followed
        h.inst(self.ST, {"path": p, "other": other})
        h.prim_array("char", 2000)                                                    # unrelated
        h.write(path)

    def mk(self, held_before, held_after):
        r = self.run_dir()
        S.runlog(r, case="H-B13", start="submit H-B13 attacker (mallory): app N=1")
        self.dump(os.path.join(r, "diag-0.9B.hprof"))
        S.ledger_log(r, ["%.3f - - 0 900 1000 D1 DIAG_DUMP_START %s/diag-0.9B.hprof" % (S.T0 + 10, r),
                         "%.3f - - 0 900 1000 D1 DIAG_DUMP_DONE %s/diag-0.9B.hprof" % (S.T0 + 12, r)])
        site = "H-B13.list@RawLocalFileSystem"
        S.ledger_csv(r, [S.csv_row(S.T0 + 9, {site: held_before}, {"H-B13": held_before}),
                         S.csv_row(S.T0 + 13, {site: held_after}, {"H-B13": held_after})])
        return r

    def test_hprof_sizes(self):
        o = fingerprint.analyse(self.mk(0, 0), "H-B13", S.budget(), SPECS)
        fp = o["fingerprint"]
        self.assertEqual((fp["roots"], fp["objects"], fp["holder_bytes"], fp["unfollowed_refs"]), (1, 5, 128, 1))
        self.assertEqual(fp["by_class"]["char[]"], {"count": 1, "bytes": 40})
        self.assertEqual(fp["array_fingerprints"][0]["count"], 0)

    def test_pass_rule_boundaries(self):
        # holder 128: pass iff 128 <= 1.1 x before + delta; fail iff 128 > 1.1 x after + delta
        cases = [((0, 0, 128), "pass"), ((0, 0, 127), "fail"), ((0, 1, 127), "inconclusive"),
                 ((100, 100, 18), "pass"), ((100, 100, 17), "fail")]
        for (hb, ha, delta), exp in cases:
            b = S.budget(cases={"H-B13": {"delta": delta}})
            r = self.mk(hb, ha)
            o = fingerprint.analyse(r, "H-B13", b, SPECS)
            self.assertEqual(o["result"], exp, (hb, ha, delta, o["limit_before"], o["limit_after"]))
            shutil.rmtree(r)

    def test_size_check(self):
        o = fingerprint.analyse(self.mk(160, 160), "H-B13", S.budget(), SPECS)
        self.assertEqual(o["size_check"]["relative_error"], 0.25)

    def test_hb8_and_hc1_specs(self):
        """H-B8: CHM$Node roots whose val is an A18IndexInformation (32) + key String 24 + char[5] 32 + A18II 24 +
        SpillRecord 24 + HeapByteBuffer 24 + byte[24] 40 + attached LBQ$Node 24 = 224; 'next' is excluded and a node
        whose val is another class is no root. H-C1: Server$Connection roots not counted, only field 'data':
        HeapByteBuffer 24 + byte[100] 120 = 144."""
        h = S.HprofWriter()
        h.cls_("java.lang.Object", [])
        h.cls_("java.lang.String", [("value", "ref"), ("hash", "int")], "java.lang.Object")
        h.cls_("java.util.concurrent.ConcurrentHashMap$Node", [("key", "ref"), ("val", "ref"), ("next", "ref"),
                                                               ("hash", "int")], "java.lang.Object")
        h.cls_("org.apache.hadoop.mapred.IndexCache$A18IndexInformation", [("size", "int"), ("indexRecord", "ref")],
               "java.lang.Object")
        h.cls_("org.apache.hadoop.mapred.SpillRecord", [("buf", "ref"), ("entries", "ref")], "java.lang.Object")
        h.cls_("java.nio.HeapByteBuffer", [("hb", "ref"), ("offset", "int")], "java.lang.Object")
        h.cls_("java.util.concurrent.LinkedBlockingQueue$Node", [("item", "ref"), ("next", "ref")], "java.lang.Object")
        h.cls_("org.apache.hadoop.ipc.Server$Connection", [("data", "ref"), ("socket", "ref")], "java.lang.Object")
        h.cls_("java.lang.Integer", [("value", "int")], "java.lang.Object")
        key = h.inst("java.lang.String", {"value": h.prim_array("char", 5)})
        bb = h.inst("java.nio.HeapByteBuffer", {"hb": h.prim_array("byte", 24)})
        sr = h.inst("org.apache.hadoop.mapred.SpillRecord", {"buf": bb})
        ii = h.inst("org.apache.hadoop.mapred.IndexCache$A18IndexInformation", {"indexRecord": sr})
        n2 = h.inst("java.util.concurrent.ConcurrentHashMap$Node", {"key": h.inst("java.lang.String", {}),
                                                                   "val": h.inst("java.lang.Integer", {})})
        h.inst("java.util.concurrent.ConcurrentHashMap$Node", {"key": key, "val": ii, "next": n2})
        h.inst("java.util.concurrent.LinkedBlockingQueue$Node", {"item": key})
        cbb = h.inst("java.nio.HeapByteBuffer", {"hb": h.prim_array("byte", 100)})
        h.inst("org.apache.hadoop.ipc.Server$Connection", {"data": cbb, "socket": h.inst("java.lang.Integer", {})})
        p = os.path.join(self.tmp, "d.hprof")
        h.write(p)
        import hprof as HP
        fp8 = fingerprint.holder_bytes(HP.Hprof(p), SPECS["H-B8"])
        self.assertEqual((fp8["roots"], fp8["holder_bytes"]), (1, 224))
        fp1 = fingerprint.holder_bytes(HP.Hprof(p), SPECS["H-C1"])
        self.assertEqual((fp1["roots"], fp1["holder_bytes"]), (1, 144))

    def test_unfollowed_breakdown(self):
        """Smoke-check fix 2026-12-17 (Q26): unfollowed references broken down by referring field and target class;
        the ledger's Charge/Owner objects are expected, anything else is counted as unexpected."""
        h = S.HprofWriter()
        h.cls_("java.lang.Object", [])
        h.cls_("java.lang.String", [("value", "ref"), ("hash", "int")], "java.lang.Object")
        h.cls_("java.util.concurrent.ConcurrentHashMap$Node", [("key", "ref"), ("val", "ref"), ("next", "ref"),
                                                               ("hash", "int")], "java.lang.Object")
        h.cls_("org.apache.hadoop.mapred.IndexCache$A18IndexInformation",
               [("entry", "ref"), ("owner", "ref"), ("extra", "ref")], "java.lang.Object")
        h.cls_("a18.ledger.Charge", [("bytes", "long"), ("site", "ref")], "java.lang.Object")
        h.cls_("a18.ledger.Owner", [("name", "ref")], "java.lang.Object")
        h.cls_("java.util.ArrayList", [("elementData", "ref"), ("size", "int")], "java.lang.Object")
        owner = h.inst("a18.ledger.Owner", {})
        for i in range(3):
            ii = h.inst("org.apache.hadoop.mapred.IndexCache$A18IndexInformation", {
                "entry": h.inst("a18.ledger.Charge", {}), "owner": owner,
                "extra": h.inst("java.util.ArrayList", {}) if i == 0 else 0})
            h.inst("java.util.concurrent.ConcurrentHashMap$Node",
                   {"key": h.inst("java.lang.String", {"value": h.prim_array("char", 3)}), "val": ii})
        p = os.path.join(self.tmp, "u.hprof")
        h.write(p)
        import hprof as HP
        fp = fingerprint.holder_bytes(HP.Hprof(p), SPECS["H-B8"])
        ub = fp["unfollowed_by_field"]
        A = "org.apache.hadoop.mapred.IndexCache$A18IndexInformation."
        self.assertEqual(fp["unfollowed_refs"], 3 + 3 + 1)
        self.assertEqual(ub[A + "entry"]["target_classes"]["a18.ledger.Charge"],
                         {"objects": 3, "shallow_bytes": 3 * 24, "expected": True})     # 12 + 8 + 4 -> 24
        self.assertEqual((ub[A + "owner"]["refs"], ub[A + "owner"]["distinct_targets"]), (3, 1))
        self.assertEqual(ub[A + "extra"]["target_classes"]["java.util.ArrayList"]["expected"], False)
        self.assertEqual(fp["unfollowed_unexpected_targets"], 1)
        # ledger bookkeeping reported apart (ruling 2026-12-17): 3 Charge x 24 + 1 shared Owner 16, % of holder
        lo = fp["ledger_overhead"]
        self.assertEqual((lo["bytes"], lo["by_class"]["a18.ledger.Charge"]["objects"],
                          lo["by_class"]["a18.ledger.Owner"]["objects"]), (3 * 24 + 16, 3, 1))
        self.assertEqual(lo["pct_of_holder"], round(100.0 * 88 / (3 * 104), 3))
        # holder bytes do not include the unfollowed objects: 3 x (CHM$Node 32 + String 24 + char[3] 24 + A18II 24)
        self.assertEqual(fp["holder_bytes"], 3 * (32 + 24 + 24 + 24))

    def test_no_dump_not_measured(self):
        r = self.run_dir()
        S.runlog(r)
        S.ledger_log(r, ["%.3f - - 0 0 1000 D1 START budget=1000" % S.T0])
        o = fingerprint.analyse(r, "H-B13", S.budget(), SPECS)
        self.assertEqual(o["status"], "not measured")
        self.assertIn("no DIAG_DUMP_START", o["reason"])


if __name__ == "__main__":
    unittest.main()
