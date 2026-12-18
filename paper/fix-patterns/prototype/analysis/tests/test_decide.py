"""Unit tests of decide.py on synthetic per-run results with the real plan-hadoop.json and the real budget.json (read
only): E predictions, the +2 runs rule (mixed results, 1/5 partial), extras on both sides of their thresholds, voiding,
x cells unscored, missing inputs, protects, the over-refusal test and K1."""
import contextlib, io, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth as S  # noqa: E402
import a18common as C  # noqa: E402
import decide  # noqa: E402

PLAN = C.load_json(os.path.join(S.ANALYSIS, "plan-hadoop.json"))
BUDGET_PATH = os.path.normpath(os.path.join(S.ANALYSIS, "..", "hooks", "hadoop", "f2", "budget.json"))
BUDGET = C.load_json(BUDGET_PATH)


class Base(unittest.TestCase):
    def setUp(self):
        self.rd = tempfile.mkdtemp(prefix="a18-dec-")

    def tearDown(self):
        shutil.rmtree(self.rd)

    def arm(self, prefix, Es, **kw):
        for i, e in enumerate(Es, 1):
            S.result(self.rd, "%s-%d" % (prefix, i), e, **kw)

    def dec(self):
        return decide.Decider(PLAN, BUDGET, decide.load_results(self.rd))


class TestE(Base):
    def test_all_3of3_hit_and_2of3_needs_plus2(self):
        self.arm("c-b8-simple", [True, True, True], mode="SIMPLE")
        self.assertEqual(self.dec().verdict("H-B8/SIMPLE")[0], "hit")
        shutil.rmtree(self.rd); os.makedirs(self.rd)
        self.arm("c-b8-simple", [True, False, True], mode="SIMPLE")
        v, d = self.dec().verdict("H-B8/SIMPLE")
        self.assertEqual(v, "incomplete")
        self.assertIn("+2 runs required", d)

    def test_plus2_all_prediction(self):
        # mixed 2/3, then 2 more with E: 4/5 is not "all" -> miss
        self.arm("c-b8-simple", [True, False, True, True, True], mode="SIMPLE")
        d = self.dec()
        self.assertEqual((d.arm("H-B8/SIMPLE")["n"], d.arm("H-B8/SIMPLE")["e"]), (5, 4))
        self.assertEqual(d.verdict("H-B8/SIMPLE")[0], "miss")

    def test_runs_4_5_ignored_when_not_mixed(self):
        self.arm("c-b8-simple", [True, True, True, False, False], mode="SIMPLE")
        d = self.dec()
        self.assertEqual((d.arm("H-B8/SIMPLE")["n"], d.verdict("H-B8/SIMPLE")[0]), (3, "hit"))

    def test_none_partial_1of5(self):
        # COMP-B8/D1: E none + 0 evictions. 1/3 mixed -> +2 -> 1/5 = partial (DESIGN 5.0 R-m2)
        self.arm("c-comp-b8-d1", [False, True, False, False, False])
        self.assertEqual(self.dec().verdict("COMP-B8/D1")[0], "partial")
        shutil.rmtree(self.rd); os.makedirs(self.rd)
        self.arm("c-comp-b8-d1", [False, True, False, True, False])
        self.assertEqual(self.dec().verdict("COMP-B8/D1")[0], "miss")

    def test_ge2of3(self):
        for Es, exp in (([True, True, True], "hit"), ([True, False, False, True, False], "hit"),
                        ([True, False, False, False, False], "miss"), ([False, False, False], "miss")):
            os.makedirs(self.rd, exist_ok=True)
            self.arm("c-comb-stock", Es, mode="STOCK", refusals_status="n/a", drift="n/a")
            self.assertEqual(self.dec().verdict("COMB/STOCK")[0], exp, Es)
            shutil.rmtree(self.rd)
        os.makedirs(self.rd)

    def test_not_counted_runs(self):
        S.result(self.rd, "c-b8-simple-1", True, mode="SIMPLE")
        S.result(self.rd, "c-b8-simple-2", True, mode="SIMPLE", fully=False)          # load not fully issued
        S.result(self.rd, "c-b8-simple-3", True, mode="SIMPLE", endpoint_status="not measured")
        a = self.dec().arm("H-B8/SIMPLE")
        self.assertEqual(a["status"], "incomplete")
        self.assertEqual(sorted(a["not_counted"]), ["c-b8-simple-2", "c-b8-simple-3"])
        S.result(self.rd, "c-b8-simple-2", True, mode="SIMPLE", fully=None)            # load not measured
        self.assertIn("not measured", self.dec().arm("H-B8/SIMPLE")["not_counted"]["c-b8-simple-2"])

    def test_x_cell_unscored(self):
        self.arm("c-b8-d1", [False, False, False])
        d = self.dec()
        self.assertEqual(d.verdict("H-B8/D1"), ("reported (x)", "no prediction scored"))
        v, k, js = decide.render(d, {"results": "r", "plan": "p", "plan_sha": "0", "budget": "b", "budget_sha": "0"})
        nfl = sum(1 for c in PLAN["cells"] if c["confidence"] in ("f", "l"))
        self.assertEqual(sum(sum(t.values()) for t in js["tally_scored"].values()), nfl)   # x cells are not tallied
        self.assertNotIn("reported (x)", str(js["tally_scored"]))
        self.assertEqual(js["cells"]["H-B8/D1"]["verdict"], "reported (x)")
        self.assertIn("reported (x)", v)
        self.assertEqual(self.dec().verdict("H-B8/THROWER")[0], "incomplete (x: not scored)")


class TestExtras(Base):
    def ctl(self, P=1.0, ref_total=0, refusals_status="measured"):
        self.arm("c-b8-ca-d1", [False, False, False], P={"probe-nm.log": P}, ref_total=ref_total,
                 refusals_status=refusals_status)
        return self.dec().verdict("H-B8-CA/D1")

    def test_P_ok_boundary(self):
        # P_ref H-B8 = 1.0 (budget.json): P >= 0.9 x P_ref passes
        self.assertEqual(BUDGET["p_ref"]["H-B8"]["P_ref"], 1.0)
        self.assertEqual(self.ctl(P=0.9)[0], "hit")
        self.assertEqual(self.ctl(P=0.8999)[0], "miss")

    def test_P_missing_not_measured(self):
        self.assertEqual(self.ctl(P=None)[0], "not measured")

    def test_false_refusals(self):
        self.assertEqual(self.ctl(ref_total=1)[0], "miss")
        self.assertEqual(self.ctl(refusals_status="not measured")[0], "not measured")

    def test_P_per_probe_combined(self):
        # LLR uses the combined P_ref per probe: victim 0.9667 -> limit 0.87003
        pv = BUDGET["p_ref"]["combined"]["P_ref"]["probe-victim.log"]
        for v, exp in ((0.9 * pv, "hit"), (0.9 * pv - 1e-4, "miss")):
            os.makedirs(self.rd, exist_ok=True)
            self.arm("c-llr-d1", [False] * 3, P={"probe-nm.log": 1.0, "probe-victim.log": v})
            self.assertEqual(self.dec().verdict("LLR/D1")[0], exp, v)
            shutil.rmtree(self.rd)
        os.makedirs(self.rd)

    def test_evictions_zero_and_gt0(self):
        self.arm("c-comp-b8-d1", [False] * 3, ev_coll=0)
        self.assertEqual(self.dec().verdict("COMP-B8/D1")[0], "hit")
        S.result(self.rd, "c-comp-b8-d1-2", False, ev_coll=1)
        self.assertEqual(self.dec().verdict("COMP-B8/D1")[0], "miss")
        # PARTITION: evictions > 0 in >= 2/3 runs
        S.result(self.rd, "c-comp-b8-partition-1", False, mode="PARTITION", ev_att=5)
        S.result(self.rd, "c-comp-b8-partition-2", False, mode="PARTITION", ev_att=0)
        S.result(self.rd, "c-comp-b8-partition-3", False, mode="PARTITION", ev_coll=2)
        self.assertEqual(self.dec().verdict("COMP-B8/PARTITION")[0], "hit")
        S.result(self.rd, "c-comp-b8-partition-3", False, mode="PARTITION")
        self.assertEqual(self.dec().verdict("COMP-B8/PARTITION")[0], "miss")

    def test_refusals_own(self):
        self.arm("c-comp-c1-d1", [False] * 3, ref_own=0)
        self.assertEqual(self.dec().verdict("COMP-C1/D1")[0], "hit")
        S.result(self.rd, "c-comp-c1-d1-3", False, ref_own=1)
        self.assertEqual(self.dec().verdict("COMP-C1/D1")[0], "miss")
        self.arm("c-comp-c1-partition", [False] * 3, mode="PARTITION", ref_own=2)
        self.assertEqual(self.dec().verdict("COMP-C1/PARTITION")[0], "hit")


class TestVoiding(Base):
    def stock(self, Es, h13):
        for i, e in enumerate(Es, 1):
            S.result(self.rd, "f2-b13-stock-%d" % i, e, mode="STOCK", refusals_status="n/a", drift="n/a",
                     h13=h13[i - 1] if isinstance(h13, list) else h13, P={"probe-victim.log": 0.5})
        self.arm("c-b13-simple", [True] * 3, mode="SIMPLE", P={"probe-victim.log": 0.5})

    def test_band(self):
        band = BUDGET["h13_stock_reruns"]["case_band"]
        out = BUDGET["h13_stock_reruns"]["void_if_outside"]
        self.assertEqual((band, out), (589000, 0.25))
        self.stock([True] * 3, [band, int(band * 1.25), int(band * 0.75)])
        self.assertEqual(self.dec().void_status("H-B13")[0], "not void")
        self.assertEqual(self.dec().verdict("H-B13/SIMPLE")[0], "hit")
        self.stock([True] * 3, [band, int(band * 1.25) + 1, band])
        self.assertEqual(self.dec().void_status("H-B13")[0], "void")
        self.assertEqual(self.dec().verdict("H-B13/SIMPLE")[0], "void")
        self.stock([True] * 3, [band, int(band * 0.75) - 1, band])
        self.assertEqual(self.dec().void_status("H-B13")[0], "void")

    def test_stock_E_below_two_thirds(self):
        self.stock([True, False, False], 589000)
        self.assertEqual(self.dec().void_status("H-B13")[0], "void")
        self.stock([True, True, False], 589000)
        self.assertEqual(self.dec().void_status("H-B13")[0], "not void")

    def test_unknown(self):
        self.stock([True] * 3, None)
        self.assertEqual(self.dec().void_status("H-B13")[0], "unknown")
        self.assertEqual(self.dec().verdict("H-B13/SIMPLE")[0], "not scored (void status unknown)")

    def test_hb8_reused(self):
        self.assertEqual(self.dec().void_status("H-B8")[0], "not void")
        self.assertEqual(self.dec().verdict("H-B8/STOCK")[0], "reused")


class TestRulingQ3(Base):
    """Owner ruling 2026-12-17 on Q3: plan counted_by_ruling, used only when the MADE line is absent."""
    def stock(self, **kw):
        for i in (1, 2, 3):
            S.result(self.rd, "f2-b13-stock-%d" % i, True, mode="STOCK", refusals_status="n/a", drift="n/a",
                     h13=589000, P={"probe-victim.log": 0.5}, **kw)

    def test_counted_by_ruling(self):
        self.assertEqual(sorted(PLAN["counted_by_ruling"]), ["f2-b13-stock-1", "f2-b13-stock-2", "f2-b13-stock-3"])
        self.stock(fully=None, counts=None, made_absent=True)
        d = self.dec()
        a = d.arm("H-B13/STOCK")
        self.assertEqual((a["status"], a["e"], d.verdict("H-B13/STOCK")[0]), ("complete", 3, "hit"))
        self.assertEqual(d.void_status("H-B13")[0], "not void")
        v, k, js = decide.render(d, {"results": "r", "plan": "p", "plan_sha": "0", "budget": "b", "budget_sha": "0"})
        for i in (1, 2, 3):
            self.assertIn("f2-b13-stock-%d [counted by owner ruling 2026-12-17 (MADE line absent)]" % i, v)

    def test_ruling_not_used_when_made_present_or_other_run(self):
        self.stock(fully=False, counts=False)            # MADE present but m != N (or MAKE-FAILED): not counted
        self.assertEqual(self.dec().arm("H-B13/STOCK")["status"], "incomplete")
        self.stock(fully=True, counts=True)              # MADE present: the literal rule, no ruling note
        a = self.dec().arm("H-B13/STOCK")
        self.assertEqual((a["status"], a["by_ruling"]), ("complete", {}))
        for i in (1, 2, 3):                              # a run not in the list is never counted by the ruling
            S.result(self.rd, "c-b13-simple-%d" % i, True, mode="SIMPLE", fully=None, counts=None, made_absent=True)
        self.assertEqual(self.dec().arm("H-B13/SIMPLE")["status"], "incomplete")


class TestProtects(Base):
    def comb(self, **kw):
        base = dict(mode="PARTITION", ref_att_own=3, ref_own=3, held="pass", drift=True,
                    P={"probe-nm.log": 1.0, "probe-victim.log": 0.9667})
        base.update(kw)
        self.arm("c-comb-partition", [False] * 3, **base)
        return self.dec().protects("COMB/PARTITION")[0]

    def test_parts(self):
        self.assertIs(self.comb(), True)
        self.assertIs(self.comb(held="not measured"), True)      # DESIGN 5.1: no old-gen collection is not a fail
        self.assertIs(self.comb(held="fail"), False)
        self.assertIs(self.comb(held="missing"), None)           # GC log missing: undetermined, never true
        self.assertIs(self.comb(drift=False), False)
        self.assertIs(self.comb(drift=None), None)
        self.assertIs(self.comb(ref_att_own=0, ref_own=0), False)             # R(attacker) = 0
        self.assertIs(self.comb(ref_att_own=0, ref_own=0, ev_att=2), True)    # evictions count for R (ruling M2)
        self.assertIs(self.comb(refusals_status="not measured"), None)

    def test_E_gt0_does_not_protect(self):
        self.arm("c-comb-partition", [True, False, False, False, False], mode="PARTITION", ref_att_own=1, ref_own=1)
        self.assertIs(self.dec().protects("COMB/PARTITION")[0], False)


class TestK1(Base):
    def comps(self, part_hits):
        for comp, pfx in (("b8", "f2a2-comp-b8-stock-s2"), ("c1", "f2a2-comp-c1-stock-s2")):
            for i in (1, 2, 3):
                S.result(self.rd, "%s-%d" % (pfx, i), False, mode="STOCK", refusals_status="n/a", drift="n/a")
            self.arm("c-comp-%s-d1" % comp, [False] * 3)
            for i in (1, 2, 3):
                S.result(self.rd, "c-comp-%s-partition-%d" % (comp, i), False, mode="PARTITION",
                         ref_own=1 if i <= part_hits else 0)

    def test_over_refusal(self):
        self.comps(2)
        d = self.dec()
        ks = d.k1()
        self.assertEqual([c["over_refusal"] for c in ks["components"]], [True, True])
        self.comps(1)
        self.assertEqual([c["over_refusal"] for c in self.dec().k1()["components"]], [False, False])

    def test_second_half(self):
        self.comps(2)
        self.arm("c-comb-partition", [False] * 3, mode="PARTITION", ref_att_own=3, ref_own=3,
                 P={"probe-nm.log": 1.0, "probe-victim.log": 0.9667})
        ks = self.dec().k1()
        self.assertEqual((ks["combined_partition_protects"], ks["second_half"], ks["hadoop_meets_k1"]), (True, True, None))
        self.arm("c-comb-d1", [False] * 3, ref_att_own=3, ref_own=3, P={"probe-nm.log": 1.0, "probe-victim.log": 0.9667})
        self.assertEqual(self.dec().k1()["hadoop_meets_k1"], True)


class TestFingerprintCell(Base):
    def test_rule_cell(self):
        S.result(self.rd, "c-fp-b8-d1-1", False, fingerprint={"status": "measured", "result": "pass",
                 "fingerprint": {"holder_bytes": 10}, "limit_before": 11, "limit_after": 12,
                 "size_check": {"relative_error": 0.1}})
        self.assertEqual(self.dec().verdict("FP/H-B8")[0], "pass")
        self.assertEqual(self.dec().verdict("FP/H-B13")[0], "not measured")


class TestCLI(Base):
    def test_render_deterministic(self):
        self.arm("c-b8-simple", [True] * 3, mode="SIMPLE")
        outs = []
        for _ in range(2):
            o = tempfile.mkdtemp(prefix="a18-dec-out-")
            sys.argv = ["decide.py", "--results", self.rd, "--budget", BUDGET_PATH, "--out", o]
            with contextlib.redirect_stdout(io.StringIO()):
                decide.main()
            got = []
            for n in ("verdicts.md", "checks.md", "decide.json"):
                with open(os.path.join(o, n)) as f:
                    got.append(f.read())
            outs.append(got)
            shutil.rmtree(o)
        self.assertEqual(outs[0], outs[1])


if __name__ == "__main__":
    unittest.main()
