#!/usr/bin/env python3
"""formal-gate v1-b (research-engine 22:40 fire Wed Dec 23, $0 CPU, model=none):
semantic mutants on the parser's validation logic + strict serialize-equality
property. ONE variable vs v1-a per the queue READY line: mutation class
(comparison swaps, off-by-one bounds, dropped validation branches) plus the
strict serialize-equality property (exact roundtrip required on every corpus
input the REFERENCE itself exact-roundtrips; the loose OR re-parse fallback is
dropped). Same corpus, truncated and balance probes as v1-a for like-for-like
comparability; the accept-set probe gains only trailing-garbage strings so
dropped-validation mutants stay reachable. Pre-registered prediction in
decision.json v1b_prediction: strict property catches >=3 of the 10 v1-a
misses (true->1 @L17, out+=c.upper() @L49, float-always @L54 minimum),
reference violations 0, no new violation on any v1-a catch."""
import json, os, re, sys, datetime, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formal_gate_v0 as v0
import formal_gate_v1 as v1

CORPUS = v1.CORPUS

SEMANTIC_MUTATORS = [
    ("drop-trailing-check", r"raise ValueError\('trailing'\)", "pass"),
    ("skip-missing-colon", r"raise ValueError\('expect colon'\)", "self.i+=1"),
    ("drop-comma-or-brace", r"raise ValueError\('expect comma or brace'\)", "pass"),
    ("drop-comma-or-bracket", r"raise ValueError\('expect comma or bracket'\)", "pass"),
    ("accept-unterminated-string", r"raise ValueError\('unterminated string'\)", "break"),
    ("accept-bad-escape", r"raise ValueError\('bad escape'\)", "pass"),
    ("bad-token-return-none", r"raise ValueError\('bad token'\)", "return None"),
    ("bad-num-return-none", r"raise ValueError\('bad num'\)", "return None"),
    ("escape-bound-offbyone", r"if self\.i\+1 >= len\(self\.s\):", "if self.i+1 > len(self.s):"),
    ("colon-bounds-dropped", r"if self\.i >= len\(self\.s\) or self\.s\[self\.i\] != ':'",
     "if self.s[self.i] != ':'"),
    ("ws-skip-narrowed", r"self\.s\[self\.i\] in ' \\t\\n\\r'", "self.s[self.i] in ' '"),
    ("obj-close-swap", r"if self\.i < len\(self\.s\) and self\.s\[self\.i\]=='\}'",
     "if self.i < len(self.s) and self.s[self.i]==']'"),
    ("arr-close-swap", r"if self\.i < len\(self\.s\) and self\.s\[self\.i\]=='\]'",
     "if self.i < len(self.s) and self.s[self.i]=='}'"),
    ("minus-sign-dropped", r"m=re\.match\(r'-\?\[0-9\]\+\(\.\[0-9\]\+\)\?'",
     "m=re.match(r'[0-9]+(\\.[0-9]+)?'"),
    ("int-always", r"return float\(t\) if '\.' in t else int\(t\)", "return int(t)"),
    ("serialize-floats-truncated", r"if isinstance\(v,\(int,float\)\): return str\(v\)",
     "if isinstance(v,(int,float)): return str(int(v))"),
]

def make_semantic_mutants():
    out = []
    for name, pat, rep in SEMANTIC_MUTATORS:
        rx = re.compile(pat)
        src = rx.sub(rep, v0.JSONISH, count=1)
        if src != v0.JSONISH:
            out.append((name, src))
        else:
            print("NO-OP SKIPPED:", name)
    return out

BAL_EXTRA = ['{"a":1}x', '[1,2]x', '3.5x', '"hi"x', 'truex', '{}x']

BAL_SNIPPET = "import json\nacc=[]\nfor s in " + repr(v1.BAL_STRINGS + BAL_EXTRA) + """:
    try:
        P(s).parse(); acc.append(s)
    except Exception:
        pass
print(json.dumps(acc))
"""

def run_module(src, snippet):
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as f:
        f.write(src + "\nimport json\n" + snippet)
        path = f.name
    try:
        r = subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=20)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    finally:
        os.unlink(path)

STRICT_SNIPPET = """
bad=[]
for s in EXACT:
    try:
        v=P(s).parse()
    except Exception as e:
        bad.append(["parse-crash", s, str(e)[:40]]); continue
    sv=serialize(v)
    if sv != s:
        bad.append(["strict-serialize", s, sv[:40]])
print(json.dumps(bad))
"""

TRUNC_SNIPPET = """
bad=[]
for s in SAMPLES:
    for k in range(1, len(s)):
        p = s[:k]
        try:
            json.loads(p); continue
        except Exception:
            pass
        try:
            P(p).parse(); bad.append(["truncated-accepted", p, ""])
        except Exception:
            pass
print(json.dumps(bad))
"""

def gate_variant(src, exact, ref_accepted):
    viol = []
    head = "import json\nEXACT=" + repr(exact) + "\nSAMPLES=" + repr(v0.SAMPLES) + "\n"
    rc, out, err = run_module(src, head + STRICT_SNIPPET)
    if rc != 0:
        viol.append(("strict-suite-crash", (err or "crash")[:80]))
    else:
        viol += [tuple(x) for x in json.loads(out)]
    rc, out, err = run_module(src, head + TRUNC_SNIPPET)
    if rc == 0:
        viol += [tuple(x) for x in json.loads(out)]
    rc, out, err = run_module(src, BAL_SNIPPET)
    if rc == 0:
        acc = json.loads(out)
        for s in acc:
            if s not in ref_accepted:
                viol.append(("over-accept", s, "reference rejects this input"))
        w = v0.z3_balanced_witness([s for s in acc if s not in ref_accepted])
        if w:
            viol.append(("unbalanced-accepted", str(w)[:80], ""))
    return viol

def main():
    outdir = os.path.join(HERE, "results")
    os.makedirs(outdir, exist_ok=True)
    # reference behavior under the strict suite
    exact = []
    head = "import json\nEXACT=None\nSAMPLES=" + repr(CORPUS) + "\n"
    ref_src = v0.JSONISH
    probe = ("ok=[]\nfor s in SAMPLES:\n"
             "    try:\n        v=P(s).parse()\n"
             "    except Exception:\n        continue\n"
             "    if serialize(v)==s: ok.append(s)\n"
             "print(json.dumps(ok))\n")
    rc, out, err = run_module(ref_src, head + probe)
    if rc != 0:
        print("HALT: reference probe failed:", err[:200]); sys.exit(3)
    exact = json.loads(out)
    rc, out, err = run_module(ref_src, BAL_SNIPPET)
    ref_accepted = set(json.loads(out)) if rc == 0 else None
    if ref_accepted is None:
        print("HALT: reference balance probe failed:", err[:200]); sys.exit(3)
    viol = gate_variant(ref_src, exact, ref_accepted)
    print("reference exact-roundtrips:", len(exact), "of", len(CORPUS), "corpus inputs")
    print("reference violations:", viol)
    if viol:
        print("HALT: reference violation under strict suite, kill_criteria")
        sys.exit(3)
    sets = [("v0-token", v0.make_mutants()), ("semantic", make_semantic_mutants())]
    rows = []
    for setname, muts in sets:
        for name, src in muts:
            v = gate_variant(src, exact, ref_accepted)
            props = sorted({x[0] for x in v})
            rows.append({"set": setname, "mutant": name, "violations": v,
                         "caught": bool(v), "caught_by": props})
    caught = sum(1 for r in rows if r["caught"])
    report = {"date": datetime.date.today().isoformat(),
              "run": "v1-b semantic mutants + strict serialize-equality",
              "corpus_inputs": len(CORPUS), "reference_exact_roundtrip_inputs": len(exact),
              "reference_violations": viol,
              "mutants_total": len(rows), "caught": caught, "rows": rows,
              "catch_rate": round(caught / len(rows), 3) if rows else 0,
              "by_set": {s: {"n": sum(1 for r in rows if r["set"] == s),
                             "caught": sum(1 for r in rows if r["set"] == s and r["caught"])}
                         for s in {"v0-token", "semantic"}}}
    # delta vs v1-a misses
    try:
        v1a = json.load(open(os.path.join(outdir, "formal_gate_v1.json")))
        misses = [r["mutant"] for r in v1a.get("rows", []) if not (r.get("violations") or r.get("caught_by"))]
        byname = {r["mutant"]: r for r in rows if r["set"] == "v0-token"}
        report["v1a_misses_now_caught"] = [m for m in misses if byname.get(m, {}).get("caught")]
        report["v1a_misses_still_missed"] = [m for m in misses if not byname.get(m, {}).get("caught")]
        report["v1a_catches_regressed"] = [r["mutant"] for r in v1a.get("rows", [])
                                           if (r.get("violations") or r.get("caught_by")) and not byname.get(r["mutant"], {}).get("caught")]
    except Exception as e:
        report["delta_error"] = str(e)[:120]
    out = os.path.join(outdir, "formal_gate_v1b.json")
    json.dump(report, open(out, "w"), indent=1)
    print("rows:", json.dumps(rows))
    print("catch: %d/%d = %.1f%%" % (caught, len(rows), 100 * report["catch_rate"]))
    print("v1a misses now caught:", report.get("v1a_misses_now_caught"))
    print("v1a misses still missed:", report.get("v1a_misses_still_missed"))
    print("v1a catches regressed:", report.get("v1a_catches_regressed"))
    print("report:", out)

if __name__ == "__main__":
    main()
