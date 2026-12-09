#!/usr/bin/env python3
"""Stage-4 o55 unit-tier analysis (B2f/B2g as amended A3-A4). Frozen with the design.
Usage: analyze_unit.py <dir-with-arm-subdirs> [ARM=CAP ...]
Default arms: U1=33554432 U2=67108864 U3=134217728 U4=1073741824 (B2b). Each arm dir holds cq-lines.txt with one CQRESULT line.
Per arm (S = plateau/admitted, MiB = 1048576, P = 8 MiB = predicted pinned bytes per held call, A3):
  binding arm (K*S > cap): N = floor(cap/S)
    S in (4194304, 4194816]; admitted == N; max <= cap; plateau + S > cap; plateau in admitted*[4194304, 4194816];
    rejectedAtPlateau == cqtb == byteMsg == K-N; countMsg == 0; ok == N; other == 0; after == 0;
    enteredAtPlateau == min(4, N); dPin = pinPlateau - pin0 in [N*P - 1 MiB, N*P + 1 MiB]
  control arm (K*S <= cap): admitted == K; cqtb == 0; ok == K; other == 0; after == 0; enteredAtPlateau == min(4, K);
    plateau in K*[4194304, 4194816]; dPin in [K*P - 1 MiB, K*P + 1 MiB]
  Recorded only (no band): dm0/dmPlateau (usedDirectMemory, chunk-granular), pinAfter, plateauAfterMs, q0.
Main series (when U1..U4 all present): dPin(U1) < dPin(U2) < dPin(U3) < dPin(U4) and dPin(U1) < 0.8*dPin(U4).
Verdict rows (B2g): Invalid/Not confirmed (missing reading, other>0), Refuted (max > cap; after != 0;
resource flat: dPin(U1) >= 0.8 dPin(U4)), Not confirmed (U4 rejects; admitted << N by another limit),
Confirmed - caps (every band PASS), else Partial - caps (a band missed)."""
import os, re, sys

MIB = 1048576
P = 8 * MIB
SLO, SHI = 4194304, 4194816
DEFAULT = [("U1", 33554432), ("U2", 67108864), ("U3", 134217728), ("U4", 1073741824)]
INTS = ["cap", "value", "K", "S", "q0", "plateau", "max", "admitted", "queued", "active", "enteredAtPlateau", "entered",
        "rejectedAtPlateau", "byteMsg", "countMsg", "ok", "cqtb", "other", "after", "dm0", "dmPlateau", "pin0",
        "pinPlateau", "pinAfter", "plateauAfterMs"]


def parse(path):
    if not os.path.exists(path):
        return None, "missing file %s" % path
    lines = [l for l in open(path, errors="replace") if " CQRESULT " in l]
    if len(lines) != 1:
        return None, "%d CQRESULT lines in %s" % (len(lines), path)
    d = {}
    for k in INTS:
        m = re.search(r"(?:^|\s)%s=(-?\d+)(?=\s|$)" % re.escape(k), lines[0])
        if not m:
            return None, "field %s missing/malformed in %s" % (k, path)
        d[k] = int(m.group(1))
    return d, None


def check(name, cap, d, out):
    fails, notes = [], []

    def band(label, ok, val):
        out.append("  %-4s %-42s %s  (%s)" % ("PASS" if ok else "FAIL", label, val, name))
        if not ok:
            fails.append(label)

    if d["cap"] != cap:
        band("cap passed through (cap == %d)" % cap, False, d["cap"])
        return fails, ["cap mismatch"]
    K, S, adm = d["K"], d["S"], d["admitted"]
    band("S in (4194304, 4194816]", SLO < S <= SHI, S)
    binding = K * S > cap
    dpin = d["pinPlateau"] - d["pin0"]
    if binding:
        N = cap // S if S > 0 else -1
        band("admitted == floor(cap/S) = %d" % N, adm == N, adm)
        band("max <= cap", d["max"] <= cap, d["max"])
        band("plateau + S > cap", d["plateau"] + S > cap, d["plateau"] + S)
        band("plateau in admitted*[S range]", adm * SLO <= d["plateau"] <= adm * SHI, d["plateau"])
        for f in ("rejectedAtPlateau", "cqtb", "byteMsg"):
            band("%s == K-N = %d" % (f, K - N), d[f] == K - N, d[f])
        band("countMsg == 0", d["countMsg"] == 0, d["countMsg"])
        band("ok == N", d["ok"] == N, d["ok"])
        band("other == 0", d["other"] == 0, d["other"])
        band("after == 0", d["after"] == 0, d["after"])
        band("enteredAtPlateau == min(4,N)", d["enteredAtPlateau"] == min(4, N), d["enteredAtPlateau"])
        band("dPin in N*8MiB +- 1MiB [%d,%d]" % (N * P - MIB, N * P + MIB), N * P - MIB <= dpin <= N * P + MIB, dpin)
        if d["max"] > cap:
            notes.append("overshoot")
        if adm < N and (d["countMsg"] > 0 or adm <= 4):
            notes.append("other-limit")
    else:
        band("admitted == K", adm == K, adm)
        band("cqtb == 0", d["cqtb"] == 0, d["cqtb"])
        band("ok == K", d["ok"] == K, d["ok"])
        band("other == 0", d["other"] == 0, d["other"])
        band("after == 0", d["after"] == 0, d["after"])
        band("enteredAtPlateau == min(4,K)", d["enteredAtPlateau"] == min(4, K), d["enteredAtPlateau"])
        band("plateau in K*[S range]", K * SLO <= d["plateau"] <= K * SHI, d["plateau"])
        band("dPin in K*8MiB +- 1MiB [%d,%d]" % (K * P - MIB, K * P + MIB), K * P - MIB <= dpin <= K * P + MIB, dpin)
        if d["cqtb"] > 0:
            notes.append("control-rejects")
    if d["other"] > 0:
        notes.append("other")
    if d["after"] != 0:
        notes.append("drift")
    out.append("  REC  %s: dPin=%d (%.2f MiB, %.3f MiB/admitted) dUsed=%d pinAfter=%d plateauAfterMs=%d q0=%d" % (
        name, dpin, dpin / MIB, dpin / MIB / adm if adm else float("nan"), d["dmPlateau"] - d["dm0"], d["pinAfter"],
        d["plateauAfterMs"], d["q0"]))
    return fails, notes


def main():
    base = sys.argv[1]
    arms = DEFAULT
    if len(sys.argv) > 2:
        arms = [(a.split("=")[0], int(a.split("=")[1])) for a in sys.argv[2:]]
    out, allfails, allnotes, dp = [], [], [], {}
    missing = []
    for name, cap in arms:
        d, err = parse(os.path.join(base, name, "cq-lines.txt"))
        if d is None:
            out.append("  FAIL reading %s: %s" % (name, err))
            missing.append(name)
            continue
        f, n = check(name, cap, d, out)
        allfails += ["%s:%s" % (name, x) for x in f]
        allnotes += ["%s:%s" % (name, x) for x in n]
        dp[name] = d["pinPlateau"] - d["pin0"]
    main_series = all(a in dp for a in ("U1", "U2", "U3", "U4")) and [a for a, _ in arms][:4] == ["U1", "U2", "U3", "U4"]
    flat = False
    if main_series:
        mono = dp["U1"] < dp["U2"] < dp["U3"] < dp["U4"]
        out.append("  %-4s dPin U1<U2<U3<U4: %s" % ("PASS" if mono else "FAIL", [dp[a] for a in ("U1", "U2", "U3", "U4")]))
        if not mono:
            allfails.append("relation:monotone")
        flat = dp["U1"] >= 0.8 * dp["U4"]
        out.append("  %-4s dPin(U1) < 0.8 dPin(U4): %d vs %d" % ("FAIL" if flat else "PASS", dp["U1"], int(0.8 * dp["U4"])))
        if flat:
            allfails.append("relation:flat")
    if missing:
        v = "Not confirmed (missing/malformed reading: %s)" % ",".join(missing)
    elif any(n.endswith(":other") for n in allnotes):
        v = "Not confirmed (invalid run: other failures)"
    elif any(n.endswith(":overshoot") for n in allnotes):
        v = "Refuted (operand exceeded the cap)"
    elif any(n.endswith(":drift") for n in allnotes):
        v = "Refuted (accounting drift: after != 0)"
    elif flat:
        v = "Refuted (operand capped but held direct memory flat across caps)"
    elif any(n.endswith(":control-rejects") for n in allnotes):
        v = "Not confirmed (control arm rejects: does not discriminate)"
    elif any(n.endswith(":other-limit") for n in allnotes):
        v = "Not confirmed (another limit binds)"
    elif not allfails:
        v = "Confirmed - caps"
    else:
        v = "Partial - caps (bands missed: %s)" % ", ".join(allfails)
    print("\n".join(out))
    print("UNIT VERDICT: %s" % v)


if __name__ == "__main__":
    main()
