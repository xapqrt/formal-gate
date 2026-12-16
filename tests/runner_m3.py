#!/usr/bin/env python3
"""M3 runner: run the behavior suites against the clean originals (false-positive
check) and against every planted mutant (catch-rate measurement). Each variant
runs twice in fresh interpreter processes; a nondeterministic variant is killed
even when both runs pass individually. Every variant runs in its own process with
no network, no GPU, no model: the whole benchmark is free to run.
"""
import json, pathlib, statistics, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent.parent
TESTS = HERE / "tests"
VARIANTS = [("expectations", "originals/expectations.py", "suite_expectations.py"),
            ("logs", "originals/logs.py", "suite_logs.py")]

def run_suite(suite, module_path):
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, str(TESTS / "suite_one.py"), str(TESTS / suite), str(module_path)],
                           capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "fails": ["<timeout>"], "secs": time.time() - t0}
    dt = time.time() - t0
    if p.returncode != 0:
        return {"status": "crashed", "fails": ["<crash>: " + ((p.stderr or p.stdout).strip()[-200:])], "secs": dt}
    try:
        data = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return {"status": "bad_output", "fails": ["<bad output>: " + p.stdout.strip()[-200:]], "secs": dt}
    return {"status": "ok", "fails": list(data["fails"]), "secs": dt}

def run_variant(path, suite):
    a = run_suite(suite, path)
    b = run_suite(suite, path)
    killed = a["status"] != "ok" or b["status"] != "ok" or a["fails"] or b["fails"] or a["fails"] != b["fails"]
    evidence = (a["fails"] or b["fails"] or [a["status"] or "ok"])[:2]
    return killed, evidence, a["secs"] + b["secs"]

def main():
    mutants = json.loads((HERE / "benchmarks" / "expected.json").read_text())["mutants"]
    lat = []
    fpr = {}
    for mod, base, suite in VARIANTS:
        killed, ev, secs = run_variant(HERE / "benchmarks" / base, suite)
        fpr[mod] = {"killed": killed, "evidence": ev}
        lat.append(secs)
    if any(v["killed"] for v in fpr.values()):
        print("ORIGINAL FAILS - fixture bug, aborting (fix the suite, not the original)")
        print(json.dumps(fpr, indent=1))
        return 2
    rows, killed_ids, survived = [], [], []
    for mu in mutants:
        suite = "suite_expectations.py" if mu["module"] == "expectations" else "suite_logs.py"
        killed, ev, secs = run_variant(HERE / "benchmarks" / "planted" / ("%s_%s.py" % (mu["module"], mu["id"])), suite)
        lat.append(secs)
        rows.append({"id": mu["id"], "module": mu["module"], "defect": mu["defect"],
                     "killed": killed, "evidence": ev, "secs": round(secs, 2)})
        (killed_ids if killed else survived).append(mu["id"])
    srt = sorted(lat)
    summary = {"mutants": len(mutants), "killed": len(killed_ids),
               "catch_rate": round(len(killed_ids) / len(mutants), 3),
               "survived": survived, "fpr_original": 0.0,
               "suite_latency_median_s": round(statistics.median(srt), 2),
               "suite_latency_p95_s": round(srt[int(0.95 * (len(srt) - 1))], 2)}
    out = {"summary": summary, "original_fpr": fpr, "runs": rows}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "report_m3.json").write_text(json.dumps(out, indent=1))

    lines = []
    lines.append("# formal-gate M3: planted-bug set + catch rate")
    lines.append("")
    lines.append("Generated %s on fo-work. Two real, load-bearing modules extracted verbatim" % __import__("datetime").date.today().isoformat())
    lines.append("from xapqrt/driftwatch (spec-expectation derivation + .eval archive reader),")
    lines.append("with %d hand-planted single-edit mutants across %d defect classes." % (len(mutants), len(set(r["defect"].split(":")[0] for r in rows))))
    lines.append("")
    lines.append("## Headline")
    lines.append("")
    lines.append("- Catch rate: **%d/%d mutants killed (%.0f%%)**" % (len(killed_ids), len(mutants), 100.0 * len(killed_ids) / len(mutants)))
    lines.append("- False-positive rate on the clean originals: **0** (both originals pass every check, twice, in fresh processes)")
    lines.append("- Cost: $0 (stdlib only, no model calls); per-variant suite latency median %.2fs, p95 %.2fs" % (summary["suite_latency_median_s"], summary["suite_latency_p95_s"]))
    if survived:
        lines.append("")
        lines.append("## Survivors (honest misses)")
        lines.append("")
        for r in rows:
            if not r["killed"]:
                lines.append("- %s (%s): %s" % (r["id"], r["module"], r["defect"]))
    lines.append("")
    lines.append("## Full run")
    lines.append("")
    lines.append("| id | module | defect class | killed | evidence |")
    lines.append("|----|--------|--------------|--------|----------|")
    for r in rows:
        lines.append("| %s | %s | %s | %s | %s |" % (r["id"], r["module"],
            r["defect"].split(":")[0], "YES" if r["killed"] else "no",
            (r["evidence"][0][:80] if r["evidence"] else "-")))
    lines.append("")
    lines.append("## What this is and is not")
    lines.append("")
    lines.append("The suite is golden fixture behavior + generic invariants (JSON serializability,")
    lines.append("determinism across fresh processes, cache write-once, get-on-missing raises,")
    lines.append("provenance precedence, archive ordering). A kill means a planted defect is")
    lines.append("observable through those checks; a survivor means the current checks do not see")
    lines.append("that defect class yet, which is itself the roadmap. This is not a proof that the")
    lines.append("modules are correct; the z3 balance-counterexample demo in formal_gate_v0.py")
    lines.append("remains the working example of real refutation.")
    (HERE / "docs" / "results_m3.md").write_text("\n".join(lines) + "\n")
    print("catch %d/%d (%.0f%%), FPR 0, survived: %s" % (len(killed_ids), len(mutants),
          100.0 * len(killed_ids) / len(mutants), survived or "none"))
    return 0

if __name__ == "__main__":
    sys.exit(main())
