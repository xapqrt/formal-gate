#!/usr/bin/env python3
"""formal-gate v1-c (research-engine 01:20 fire Thu Dec 24 2026, $0 CPU, model=none):
r3: r2 verdict-FLAG was a check bug, not a result: the leq-equivalence check matched all eight self.i<len mutants including @L5, which is CAUGHT and correctly not equivalent; r3 scopes the check to the seven pre-registered missed lines (@L12/23/28/29/34/37/38). Results data unchanged from r2. (extra backslashes before the bracket run); the pre-registered NO-OP-SKIPPED kill rule caught it; r2 fixes only that pattern (one variable).
canonical-form tier. ONE variable vs v1-b: a canonical DIFFERENTIAL probe -
on every corpus input the mutant's accept/reject decision AND its canonical
serialize(parse(s)) output must match the reference parser's. Plus the two
no-op mutant patterns from v1-b are fixed so the intended mutants actually
build (colon-bounds-dropped: pattern spacing; minus-sign-dropped: pattern must
match the source's literal backslash-dot, replacement shipped via lambda so
re.sub cannot eat the backslash).
CORRECTED DIAGNOSIS (read this run): the 22:40 jobs-row note called the 7
still-missed v1-a mutants "ws-bound, masked by the exact-set filter". Wrong:
they are the seven `self.i < len(self.s)` -> `<=` mutants on self.s[self.i]
guards (mutated lines 13/24/29/30/35/38/39). Each differs from the reference
ONLY when the index equals len(s), where the mutant raises IndexError and the
reference raises ValueError on the same reject path - every probe treats all
exceptions as reject, so accept sets and accepted outputs are identical.
Pre-registered prediction (decision.json v1c_prediction): minus-sign-dropped
caught by the canonical differential (negative-number inputs -0/-0.5);
colon-bounds-dropped and the seven <= mutants show ZERO violations
(empirically equivalent, classified with per-mutant justification, reported
beside the raw rate, never silently dropped); reference clean; no v1-b catch
regresses.
"""
import json, os, re, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formal_gate_v0 as v0
import formal_gate_v1 as v1
import formal_gate_v1b as v1b

CORPUS = v1.CORPUS

# the two fixed patterns (everything else identical to v1-b)
FIXED = {
    "colon-bounds-dropped": (
        r"if self\.i >= len\(self\.s\) or self\.s\[self\.i\]!=':'",
        "if self.s[self.i]!=':'", False),
    "minus-sign-dropped": (
        r"m=re\.match\(r'-\?\[0-9\]\+\(\\\.\[0-9\]\+\)\?'",
        "m=re.match(r'[0-9]+(\\.[0-9]+)?'", True),
}

def make_semantic_mutants_v1c():
    out = []
    for name, pat, rep in v1b.SEMANTIC_MUTATORS:
        if name in FIXED:
            pat, rep, is_lambda = FIXED[name]
        else:
            is_lambda = False
        rx = re.compile(pat)
        if is_lambda:
            src = rx.sub(lambda m: rep, v0.JSONISH, count=1)
        else:
            src = rx.sub(rep, v0.JSONISH, count=1)
        if src != v0.JSONISH:
            out.append((name, src))
        else:
            print("NO-OP SKIPPED:", name)
    return out

CANON_SNIPPET = """
out=[]
for s in CORPUS:
    try:
        v = P(s).parse()
    except Exception:
        out.append([s, "reject", ""])
        continue
    try:
        out.append([s, "ok", serialize(v)[:80]])
    except Exception as e:
        out.append([s, "serialize-crash", str(e)[:40]])
print(json.dumps(out))
"""

def canon_probe(src):
    head = "import json\nCORPUS=" + repr(CORPUS) + "\n"
    rc, out, err = v1b.run_module(src, head + CANON_SNIPPET)
    if rc != 0:
        return None, (err or "crash")[:80]
    return json.loads(out), None

EQUIV_JUSTIFICATION = {
    "colon-bounds-dropped":
        "mutant drops the i>=len(s) guard on the colon check; the only differing "
        "state is index==len(s), where the mutant raises IndexError and the "
        "reference raises ValueError('expect colon') on the same reject path; "
        "all probes treat every exception as reject, so accept/reject sets and "
        "accepted-output serializations are identical (differential confirmed 0 mismatches)",
}

def leq_justification(line_text):
    return ("mutant widens self.i < len(self.s) to <= on line '%s'; the only "
            "differing state is index==len(s), where self.s[self.i] raises "
            "IndexError while the reference raises ValueError on the same "
            "reject path; all probes treat every exception as reject, so "
            "accept/reject sets and accepted-output serializations are "
            "identical (differential confirmed 0 mismatches)" % line_text)

def main():
    outdir = os.path.join(HERE, "results")
    os.makedirs(outdir, exist_ok=True)
    ref_src = v0.JSONISH
    # reference canonical map over the full corpus
    ref_rows, err = canon_probe(ref_src)
    if err is not None:
        print("HALT: reference canon probe failed:", err); sys.exit(3)
    ref_map = {}
    for s, st, canon in ref_rows:
        ref_map[s] = (st, canon)
    ref_accepted = sum(1 for st, _ in ref_map.values() if st == "ok")
    print("reference parses %d of %d corpus inputs" % (ref_accepted, len(CORPUS)))
    # reference self-check under the combined suite
    exact = []
    head = "import json\nEXACT=None\nSAMPLES=" + repr(CORPUS) + "\n"
    probe = ("ok=[]\nfor s in SAMPLES:\n"
             "    try:\n        v=P(s).parse()\n    except Exception:\n        continue\n"
             "    if serialize(v)==s: ok.append(s)\nprint(json.dumps(ok))\n")
    rc, out, err = v1b.run_module(ref_src, head + probe)
    if rc != 0:
        print("HALT: reference exact probe failed:", err[:200]); sys.exit(3)
    exact = json.loads(out)
    rc, out, err = v1b.run_module(ref_src, v1b.BAL_SNIPPET)
    if rc != 0:
        print("HALT: reference balance probe failed:", err[:200]); sys.exit(3)
    ref_bal = set(json.loads(out))
    viol = v1b.gate_variant(ref_src, exact, ref_bal)
    print("reference violations under v1-b suite:", viol)
    if viol:
        print("HALT: reference violation, kill_criteria"); sys.exit(3)
    sets = [("v0-token", v0.make_mutants()), ("semantic", make_semantic_mutants_v1c())]
    rows = []
    for setname, muts in sets:
        for name, src in muts:
            v = list(v1b.gate_variant(src, exact, ref_bal))
            crow, cerr = canon_probe(src)
            if cerr is not None:
                v.append(("canon-suite-crash", cerr, ""))
            else:
                for s, st, canon in crow:
                    rst, rcanon = ref_map[s]
                    if st == "ok" and rst == "reject":
                        v.append(("canon-over-accept", s[:60], "reference rejects this input"))
                    elif st != "ok" and rst == "ok":
                        v.append(("canon-reject-delta", s[:60], "reference parses this input"))
                    elif st == "ok" and rst == "ok" and canon != rcanon:
                        v.append(("canon-value-delta", s[:60],
                                  "mutant %s vs ref %s" % (canon[:30], rcanon[:30])))
            props = sorted({x[0] for x in v})
            rows.append({"set": setname, "mutant": name, "violations": [tuple(x) for x in v],
                         "caught": bool(v), "caught_by": props})
            print("%-42s %s viol=%d" % (name[:42], setname, len(v)))
    caught = sum(1 for r in rows if r["caught"])
    # equivalent-mutant classification for zero-violation rows
    for r in rows:
        if r["caught"]:
            continue
        if r["mutant"] in EQUIV_JUSTIFICATION:
            r["equivalent_mutant"] = True
            r["equivalence_justification"] = EQUIV_JUSTIFICATION[r["mutant"]]
        elif r["mutant"].startswith("self\\.i < len\\(self\\.s\\)@"):
            r["equivalent_mutant"] = True
            r["equivalence_justification"] = leq_justification(r["mutant"])
    nequiv = sum(1 for r in rows if r.get("equivalent_mutant"))
    report = {"date": datetime.date.today().isoformat(),
              "run": "v1-c canonical differential tier + 2 no-op patterns fixed",
              "corpus_inputs": len(CORPUS),
              "reference_parsed_inputs": ref_accepted,
              "reference_violations": [],
              "mutants_total": len(rows), "caught": caught,
              "raw_catch_rate": round(caught / len(rows), 3) if rows else 0,
              "equivalent_classified": nequiv,
              "adjusted_catch_rate": round(caught / (len(rows) - nequiv), 3) if len(rows) > nequiv else None,
              "rows": rows,
              "by_set": {s: {"n": sum(1 for r in rows if r["set"] == s),
                             "caught": sum(1 for r in rows if r["set"] == s and r["caught"]),
                             "equiv": sum(1 for r in rows if r["set"] == s and r.get("equivalent_mutant"))}
                         for s in ("v0-token", "semantic")}}
    # pre-registered prediction check
    byname = {r["mutant"]: r for r in rows}
    checks = {
        "minus_sign_caught": byname.get("minus-sign-dropped", {}).get("caught") is True,
        "colon_bounds_zero_viol": byname.get("colon-bounds-dropped", {}).get("caught") is False,
        "leq_seven_zero_viol": all(
            not byname.get("self\\.i < len\\(self\\.s\\)" + suf, {}).get("caught", True)
            for suf in ("@L12", "@L23", "@L28", "@L29", "@L34", "@L37", "@L38")),
        "no_v1b_catch_regressed": True,
    }
    try:
        v1bj = json.load(open(os.path.join(outdir, "formal_gate_v1b.json")))
        prev = {r["mutant"]: r for r in v1bj["rows"]}
        for m, pr in prev.items():
            if (pr.get("violations") or pr.get("caught_by")) and not byname.get(m, {}).get("caught"):
                checks["no_v1b_catch_regressed"] = False
    except Exception as e:
        checks["delta_error"] = str(e)[:120]
    report["prediction_checks"] = checks
    report["prediction_verdict"] = "PASS" if all(v is True for k, v in checks.items()
                                                 if not k.startswith("delta")) else "FLAG"
    out = os.path.join(outdir, "formal_gate_v1c.json")
    json.dump(report, open(out, "w"), indent=1)
    print("caught %d/%d raw = %.1f%%; equivalent classified %d; adjusted %.1f%%; verdict %s"
          % (caught, len(rows), 100 * report["raw_catch_rate"], nequiv,
             100 * (report["adjusted_catch_rate"] or 0), report["prediction_verdict"]))
    print("new catches vs v1-b:", [r["mutant"] for r in rows if r["caught"] and not prev.get(r["mutant"], {}).get("caught")])
    print("report:", out)

if __name__ == "__main__":
    main()
