#!/usr/bin/env python3
"""overhead.py report-level tests on synthetic per-run metrics (no files)."""
import math, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import overhead as O  # noqa: E402

ARMS = ("B1", "B2", "OFF", "ON")


def m(wl, heap, rnd, arm, metrics, refusals=0, sysgc=0, assists=0, valid=True, smoke=False, evicted=0):
    return {"run": "oh-%s-%s-r%02d-%s" % (wl, heap, rnd, arm), "wl": wl, "heap": heap, "round": rnd, "arm": arm,
            "config": "BASE" if arm in ("B1", "B2") else arm, "smoke": smoke, "metrics": dict(metrics),
            "valid": valid, "invalid": [] if valid else ["synthetic"], "refusals": refusals,
            "system_gc_collections": sysgc, "ledger_gc_assists": assists, "evicted_entries": evicted,
            "daemons": {"nn": {"ledger": {"ledger_footprint_bytes_max": 1000}, "histogram_end": {"a18_bytes": 500}},
                        "nm": {"ledger": {"ledger_footprint_bytes_max": 2000}, "histogram_end": {"a18_bytes": 700}}}}


def cell(wl="cfail", heap="default", rounds=5, factors=None, metric="thr.cfail.containers_per_s", base=100.0,
         extra=None):
    """factors: {arm: [per-round multiplier of base]}; B1 = base."""
    factors = factors or {}
    out = []
    for r in range(1, rounds + 1):
        for a in ARMS:
            f = factors.get(a, [1.0] * rounds)[r - 1]
            mm = {metric: base * f}
            if extra:
                mm.update({k: v(a, r) for k, v in extra.items()})
            out.append(m(wl, heap, r, a, mm))
    return out


class TTable(unittest.TestCase):
    def test_t_quantiles(self):
        self.assertEqual(O.tq(O.T975, 4, 1.96), 2.776)
        self.assertEqual(O.tq(O.T80, 4, 0.8416), 0.941)
        self.assertEqual(O.tq(O.T975, 100, 1.96), 1.96)

    def test_mean_ci(self):
        s = O.mean_ci([1.0, 2.0, 3.0])
        self.assertAlmostEqual(s["mean"], 2.0)
        self.assertAlmostEqual(s["half"], 4.303 * 1.0 / math.sqrt(3), places=9)
        self.assertAlmostEqual(s["mde"], (4.303 + 1.061) / math.sqrt(3), places=9)
        self.assertIsNone(O.mean_ci([1.0])["half"])
        self.assertIsNone(O.mean_ci([]))


class Paired(unittest.TestCase):
    def test_on_vs_mean_base_and_aa(self):
        # B1 = 100, B2 = 102 -> base 101; ON = 95.95 -> ratio 0.95 each round
        ms = cell(factors={"B2": [1.02] * 5, "ON": [0.9595] * 5, "OFF": [1.01] * 5})
        rep = O.build_report(ms)
        row = rep["cells"]["cfail:default"]["metrics"]["thr.cfail.containers_per_s"]
        self.assertAlmostEqual(row["ON"]["mean"], 0.9595 / 1.01 - 1, places=6)
        self.assertAlmostEqual(row["AA"]["mean"], 0.02, places=6)
        self.assertEqual(row["ON"]["sd"], 0.0)
        self.assertEqual(row["ON"]["n"], 5)
        self.assertEqual(row["ON"]["unit"], "ratio-1")

    def test_gc_fraction_is_absolute_difference(self):
        ms = cell(metric="gc.cfail.nm_pause_frac", base=0.01, factors={"ON": [1.5] * 5})
        row = O.build_report(ms)["cells"]["cfail:default"]["metrics"]["gc.cfail.nm_pause_frac"]
        self.assertAlmostEqual(row["ON"]["mean"], 0.005, places=6)
        self.assertEqual(row["ON"]["unit"], "absolute")

    def test_noise_floor_and_resolved(self):
        aa = [1.01, 0.99, 1.005, 0.995, 1.0]
        ms = cell(factors={"B2": aa, "ON": [0.90, 0.91, 0.89, 0.90, 0.90]})
        row = O.build_report(ms)["cells"]["cfail:default"]["metrics"]["thr.cfail.containers_per_s"]
        nf = row["noise_floor"]
        self.assertAlmostEqual(nf, max(abs(row["AA"]["lo"]), abs(row["AA"]["hi"])), places=6)
        self.assertTrue(row["ON"]["resolved"])
        ms2 = cell(factors={"B2": aa, "ON": [1.0, 1.0, 1.0, 1.0, 1.0]})
        row2 = O.build_report(ms2)["cells"]["cfail:default"]["metrics"]["thr.cfail.containers_per_s"]
        self.assertFalse(row2["ON"]["resolved"])


class Thresholds(unittest.TestCase):
    def test_throughput_loss_boundary(self):
        rep = O.build_report(cell(factors={"ON": [0.95] * 5}))
        t = rep["cells"]["cfail:default"]["thresholds_ON"]["throughput"]["thr.cfail.containers_per_s"]
        self.assertAlmostEqual(t["loss"], 0.05, places=6)
        self.assertTrue(t["met"])
        rep = O.build_report(cell(factors={"ON": [0.949] * 5}))
        t = rep["cells"]["cfail:default"]["thresholds_ON"]["throughput"]["thr.cfail.containers_per_s"]
        self.assertFalse(t["met"])
        self.assertFalse(rep["cells"]["cfail:default"]["all_thresholds_met"])

    def test_p99_boundary(self):
        k = "lat.cfail.exit_handling_p99_ms"
        rep = O.build_report(cell(metric=k, base=10.0, factors={"ON": [1.10] * 5}))
        self.assertTrue(rep["cells"]["cfail:default"]["thresholds_ON"]["p99"][k]["met"])
        rep = O.build_report(cell(metric=k, base=10.0, factors={"ON": [1.1001] * 5}))
        self.assertFalse(rep["cells"]["cfail:default"]["thresholds_ON"]["p99"][k]["met"])

    def test_p50_has_no_threshold(self):
        k = "lat.cfail.exit_handling_p50_ms"
        rep = O.build_report(cell(metric=k, base=10.0, factors={"ON": [2.0] * 5}))
        self.assertEqual(rep["cells"]["cfail:default"]["thresholds_ON"]["p99"], {})

    def test_refusal_fails_criterion(self):
        ms = cell()
        ms[3]["refusals"] = 1          # round 1 ON
        c = O.build_report(ms)["cells"]["cfail:default"]
        self.assertEqual(c["refusals_ON"], 1)
        self.assertFalse(c["thresholds_ON"]["refusals_zero"])
        self.assertFalse(c["all_thresholds_met"])

    def test_system_gc_and_assists_fail_criterion(self):
        for key in ("system_gc_collections", "ledger_gc_assists"):
            ms = cell()
            ms[3][key] = 1
            c = O.build_report(ms)["cells"]["cfail:default"]
            self.assertFalse(c["thresholds_ON"]["ledger_system_gc_zero"], key)

    def test_system_gc_in_base_does_not_count(self):
        ms = cell()
        ms[0]["system_gc_collections"] = 3   # B1
        c = O.build_report(ms)["cells"]["cfail:default"]
        self.assertTrue(c["thresholds_ON"]["ledger_system_gc_zero"])
        self.assertEqual(c["system_gc_all_arms"]["B1"], 3)

    def test_evictions_reported_not_refusals(self):
        ms = cell()
        ms[3]["evicted_entries"] = 7
        c = O.build_report(ms)["cells"]["cfail:default"]
        self.assertEqual(c["evicted_entries_ON"], 7)
        self.assertTrue(c["thresholds_ON"]["refusals_zero"])


class K7(unittest.TestCase):
    def test_k7_met_needs_all_three_default_cells(self):
        ms = cell("cfail", "default") + cell("nnbench", "default", metric="thr.create.ops_per_s")
        self.assertIsNone(O.build_report(ms)["K7"]["met"])
        ms += cell("terasort", "default", metric="thr.terasort.MBps")
        self.assertTrue(O.build_report(ms)["K7"]["met"])
        ms += cell("terasort", "2g", metric="thr.terasort.MBps", factors={"ON": [0.5] * 5})
        rep = O.build_report(ms)
        self.assertTrue(rep["K7"]["met"])                     # the 2 GiB cell is reported, not the criterion
        self.assertFalse(rep["cells"]["terasort:2g"]["all_thresholds_met"])

    def test_k7_not_determined_with_four_rounds(self):
        ms = (cell("cfail", "default", rounds=4) + cell("nnbench", "default", rounds=5, metric="thr.create.ops_per_s")
              + cell("terasort", "default", metric="thr.terasort.MBps"))
        rep = O.build_report(ms)
        self.assertIsNone(rep["K7"]["met"])
        self.assertIsNone(rep["K7"]["cells"]["cfail"])
        self.assertFalse(rep["cells"]["cfail:default"]["all_thresholds_met"])

    def test_k7_not_met_on_a_refusal_even_with_four_rounds(self):
        ms = (cell("cfail", "default", rounds=4) + cell("nnbench", "default", metric="thr.create.ops_per_s")
              + cell("terasort", "default", metric="thr.terasort.MBps"))
        for m in ms:
            if m["wl"] == "cfail" and m["arm"] == "ON" and m["round"] == 1:
                m["refusals"] = 1
        self.assertFalse(O.build_report(ms)["K7"]["met"])


class Extend(unittest.TestCase):
    noisy = [1.06, 0.94, 1.05, 0.95, 1.0]

    def test_extend_when_half_width_above(self):
        rep = O.build_report(cell(factors={"ON": self.noisy}))
        self.assertEqual(rep["extend"], ["cfail:default"])
        self.assertTrue(rep["cells"]["cfail:default"]["extend_to_10"])

    def test_aa_noise_alone_extends(self):
        rep = O.build_report(cell(factors={"B2": self.noisy}))
        self.assertEqual(rep["extend"], ["cfail:default"])

    def test_no_extend_when_quiet(self):
        rep = O.build_report(cell(factors={"ON": [0.99, 1.0, 1.01, 1.0, 1.0]}))
        self.assertEqual(rep["extend"], [])

    def test_no_extend_at_ten_or_below_five(self):
        rep = O.build_report(cell(rounds=10, factors={"ON": self.noisy * 2}))
        self.assertEqual(rep["extend"], [])
        rep = O.build_report(cell(rounds=4, factors={"ON": self.noisy[:4]}))
        self.assertEqual(rep["extend"], [])

    def test_latency_noise_does_not_extend(self):
        k = "lat.cfail.lifetime_p99_ms"
        rep = O.build_report(cell(metric=k, factors={"ON": self.noisy}))
        self.assertEqual(rep["extend"], [])


class Rounds(unittest.TestCase):
    def test_incomplete_round_excluded(self):
        ms = [x for x in cell(rounds=5) if not (x["round"] == 3 and x["arm"] == "OFF")]
        c = O.build_report(ms)["cells"]["cfail:default"]
        self.assertEqual(c["n_rounds"], 4)
        self.assertEqual(c["incomplete_rounds"], [3])

    def test_invalid_run_breaks_round_and_is_listed(self):
        ms = cell(rounds=5)
        ms[5]["valid"] = False             # round 2 B2
        c = O.build_report(ms)["cells"]["cfail:default"]
        self.assertEqual(c["n_rounds"], 4)
        self.assertEqual(c["invalid_runs"][0]["run"], ms[5]["run"])

    def test_smoke_excluded_unless_asked(self):
        ms = cell(rounds=5)
        for x in ms:
            x["smoke"] = True
        rep = O.build_report(ms)
        self.assertEqual(rep["cells"], {})
        self.assertEqual(len(rep["excluded"]), 20)
        self.assertIn("cfail:default", O.build_report(ms, include_smoke=True)["cells"])

    def test_markdown_renders(self):
        md = O.to_md(O.build_report(cell(factors={"ON": [0.98] * 5})))
        self.assertIn("## cfail:default (rounds complete: 5)", md)
        self.assertIn("thr.cfail.containers_per_s", md)


if __name__ == "__main__":
    unittest.main()
