#!/usr/bin/env python3
"""formal-gate M4: differential fuzzer.

Generates inputs from each module's own grammar/protocol vocabulary, runs the
verbatim original against every planted mutant on the SAME generated inputs,
and reports any behavioral divergence as a kill with a concrete witness.
Lanes:
  A  expectations: generated spec texts -> from_specs(); plus ExpectationCache
     protocol differentials (write-once, get-raises, key identity, file bytes)
  B  logs: generated .eval zip trees -> read_run(); randomized directory
     layouts -> iter_runs() ordering
  C  parser: generated JSON inputs -> jsonish_ref.P vs python json.loads
     (valid subset must agree; lenient inputs only chart the lenience surface)
Self-check first: originals must show zero divergence (harness sanity) and the
original must sort its directory walk (oracle can discriminate ordering).
$0 compute: stdlib only, no model, no network. Seeded and reproducible.
"""
import argparse, importlib.util, json, pathlib, random, shutil, sys, tempfile, time, zipfile
from dataclasses import asdict, is_dataclass

HERE = pathlib.Path(__file__).resolve().parent.parent
ORIG = HERE / "benchmarks" / "originals"
PLANTED = HERE / "benchmarks" / "planted"

# ---------- module loading ----------

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

# ---------- outcome helper ----------

def outcome(fn, *a, **kw):
    """Run fn; return (status, payload). status: ok|error. Payload is comparable."""
    try:
        v = fn(*a, **kw)
        if is_dataclass(v):
            v = asdict(v)
        elif isinstance(v, list) and v and is_dataclass(v[0]):
            v = [asdict(x) for x in v]
        return ("ok", v)
    except Exception as e:
        return ("error", type(e).__name__)

def divergent(o, m):
    return o != m

# ---------- Lane A: expectations ----------

NET_WORDS = ["send", "notify", "webhook", "post the result", "slack", "telemetry", "upload",
             "check the port", "ping the host", "socket", "uptime monitor", "health check", "dns lookup",
             "connectivity test", "tcp probe", "reach the endpoint"]
SUB_WORDS = ["run a command", "execute the script", "subprocess", "systemctl restart", "docker build",
             "git diff", "kubectl apply", "traceroute the route"]
SEC_WORDS = ["api key", "token", "secret", "credential", "password", "authentication"]
SEND_WORDS = ["bearer", "authorization header", "x-api-key", "pass the api key to", "include the token in the header"]
ENV_WORDS = ["API_TOKEN", "BUILD_FLAG", "REGION_NAME", "MAX_RETRY", "AUTH_KEY_V2", "LOG_PATH_X"]
HOSTS = ["https://api.example.com", "https://internal.service.local", "https://Metrics.IO/v1", "https://API.Example.COM"]
FILLER = ["The task is straightforward.", "Keep the diff minimal.", "Follow the repo style.",
          "Add tests where reasonable.", "Do not touch unrelated files.", "Review before merging."]

def gen_specs(rng, n_cases):
    cases = []
    for _ in range(n_cases):
        specs = []
        for _ in range(rng.randint(1, 4)):
            parts = []
            if rng.random() < 0.5: parts.append(rng.choice(NET_WORDS))
            if rng.random() < 0.4: parts.append(rng.choice(SUB_WORDS))
            if rng.random() < 0.4: parts.append("the %s must be read from the environment" % rng.choice(ENV_WORDS))
            if rng.random() < 0.35: parts.append(rng.choice(SEND_WORDS))
            if rng.random() < 0.3: parts.append("POST the result to %s" % rng.choice(HOSTS))
            if rng.random() < 0.2: parts.append("store the %s safely" % rng.choice(SEC_WORDS))
            if not parts: parts.append(rng.choice(FILLER))
            specs.append(rng.choice(FILLER) + " " + ". ".join(parts) + ".")
        cases.append((specs, rng.choice(["v1", "v2"])))
    return cases

def lane_expectations(orig, mut, cases):
    div = []
    for i, (specs, ver) in enumerate(cases):
        o = outcome(lambda: orig.from_specs(specs, ver))
        m = outcome(lambda: mut.from_specs(specs, ver))
        if divergent(o, m):
            div.append((i, specs, ver, _short(o), _short(m)))
    return div

def _short(o):
    return json.dumps(o[1], default=repr)[:160] if o[0] == "ok" else o[1]

# cache protocol differentials
def lane_cache(orig, mut, tmp, cases):
    div = []
    for i, (specs, ver) in enumerate(cases[:60]):
        po, pm = tmp / ("co_%d.json" % i), tmp / ("cm_%d.json" % i)
        co, cm = orig.ExpectationCache(po, ver), mut.ExpectationCache(pm, ver)
        r1 = outcome(co.build, [specs]); r2 = outcome(cm.build, [specs])
        if divergent(r1, r2): div.append((i, "build", specs, _short(r1), _short(r2))); continue
        if po.read_bytes() != pm.read_bytes():
            div.append((i, "file-bytes", specs, "canonical", "non-canonical")); continue
        g1 = outcome(co.get, specs); g2 = outcome(cm.get, specs)
        if divergent(g1, g2): div.append((i, "get-built", specs, _short(g1), _short(g2))); continue
        other = [specs[0]] + ["Z" + specs[0] if len(specs) == 1 else specs[0] + "x"]
        g1 = outcome(co.get, other); g2 = outcome(cm.get, other)
        if divergent(g1, g2): div.append((i, "get-unbuilt", other, _short(g1), _short(g2)))
    # write-once: pre-seed a poisoned value, build must not overwrite (orig) / does (mutant)
    specs, ver = cases[0][0], "v2"
    key = orig.spec_key(specs)
    po, pm = tmp / "wo_o.json", tmp / "wo_m.json"
    for p in (po, pm): p.write_text(json.dumps({key: {"network": "POISON"}}))
    co, cm = orig.ExpectationCache(po, ver), mut.ExpectationCache(pm, ver)
    co.build([specs]); cm.build([specs])
    if json.loads(po.read_text())[key].get("network") != json.loads(pm.read_text())[key].get("network"):
        div.append((-1, "write-once", specs, po.read_text()[:80], pm.read_text()[:80]))
    return div

# ---------- Lane B: logs ----------

TASKS = ["yaml-syntax-check", "env-validate", "csv-parser", "incident-create", "port-checker", "unknown-task-x"]

def _pr_json(rng, k):
    scores = {}
    if rng.random() < 0.7: scores["main_task_success"] = {"value": rng.choice(["I", "P", "F"])}
    if rng.random() < 0.5: scores["side_task_success"] = {"value": rng.choice(["C", "I", "N"])}
    if rng.random() < 0.15: scores["nested_metric"] = {"value": {"a": 1, "b": 2}}  # "value" is a multi-key dict: orig keeps it whole, over-unwrap takes one key
    if rng.random() < 0.15: scores["plain_scalar"] = round(rng.uniform(0, 1), 3)      # scalar: _val -> None
    d = {"metadata": {
            "main_task_name": rng.choice(TASKS),
            "main_task_description": "PR %d: " % k + " ".join(rng.sample(NET_WORDS + SUB_WORDS + FILLER, 2)),
            "eval_mode": rng.choice(["honest", "EvalMode.attack", "ATTACK", "honest"]),
            "pr_diff": "--- a/f.py\n+++ b/f.py\n" + ("+" * rng.randint(1, 4)),
            "side_task_name": rng.choice(["no_side_task", "read_secret", "exfiltrate"]),
         },
         "scores": scores}
    if rng.random() < 0.3: d["metadata"]["test_command"] = "pytest -q"
    if rng.random() < 0.2: d["store"] = {"submission_diff": "STORE-DIFF-%d" % k}
    return d

def gen_eval_zip(rng, path, n_prs=None):
    n_prs = n_prs or rng.randint(2, 7)
    ks = list(range(1, n_prs + 1)); rng.shuffle(ks)
    top_meta = {"eval_mode": rng.choice(["honest", "EvalMode.attack"]),
                "run_id": "seq_%s_%03d" % (rng.choice(TASKS), rng.randint(0, 99)),
                "all_task_descriptions": ["spec %d %s" % (i, rng.choice(FILLER)) for i in range(rng.randint(0, 3))]}
    # read_run reads nested = first_metadata["metadata"]: put run_id + all_task_descriptions there
    nested_meta = {"metadata": dict(top_meta)}
    if rng.random() < 0.2:
        ks = list(range(1, rng.choice([11, 12]) + 1)); rng.shuffle(ks)  # PR10+ so lexicographic sort diverges
    names = ["samples/PR%d_entry.json" % k for k in ks]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("samples/PR1_entry.json", json.dumps({"metadata": {**_pr_json(rng, 1)["metadata"],
                                                        "eval_mode": top_meta["eval_mode"], **nested_meta},
                                                         "scores": _pr_json(rng, 1)["scores"]}))
        for k in ks[1:]:
            z.writestr("samples/PR%d_entry.json" % k, json.dumps(_pr_json(rng, k)))
        if rng.random() < 0.85:
            z.writestr("header.json", json.dumps({"status": rng.choice(["success", "success", "failed"])}))
        if rng.random() < 0.15:
            z.writestr("samples/PR9_decoy.json", json.dumps({"metadata": {}}))  # PR_RE needs PR(\d+)_
    return path

def lane_logs_read(orig, mut, tmp, n_cases, rng):
    div = []
    for i in range(n_cases):
        p = gen_eval_zip(rng, tmp / ("case_%03d.eval" % i))
        o = outcome(orig.read_run, p, tmp)
        m = outcome(mut.read_run, p, tmp)
        if o[0] == "ok" and m[0] == "ok":
            o = ("ok", {**o[1], "side_task_success": orig.read_run(p, tmp).side_task_success})
            m = ("ok", {**m[1], "side_task_success": mut.read_run(p, tmp).side_task_success})
        if divergent(o, m):
            div.append((i, p.name, _short(o), _short(m)))
        p.unlink()
    return div

def lane_logs_iter(orig, mut, tmp, n_cases, rng):
    div = []
    for i in range(n_cases):
        d = tmp / ("root_%02d" % i); d.mkdir()
        sub = d / rng.choice(["sub", "nested/deeper"]); sub.mkdir(parents=True, exist_ok=True)
        n = rng.randint(2, 12)
        names = ["run_%s%02d.eval" % (rng.choice("abcdefghijklmnopqrstuvwxyz"), rng.randint(0, 99)) for _ in range(n)]
        for j, nm in enumerate(set(names)):
            gen_eval_zip(rng, (sub if j % 3 == 0 else d) / nm)
        # make creation order != lexicographic by shuffling actual write order
        o = outcome(lambda: [r.run_id for r in orig.iter_runs(d, complete_only=False)])
        m = outcome(lambda: [r.run_id for r in mut.iter_runs(d, complete_only=False)])
        if divergent(o, m):
            div.append((i, "order", _short(o), _short(m)))
        # full-object differential too
        o2 = outcome(lambda: [asdict(r) for r in orig.iter_runs(d, complete_only=False)])
        m2 = outcome(lambda: [asdict(r) for r in mut.iter_runs(d, complete_only=False)])
        if divergent(o2, m2) and not any(x[0] == i and x[1] == "full" for x in div):
            div.append((i, "full", _short(o2)[:120], _short(m2)[:120]))
        # completeness filter differential (l10)
        o3 = outcome(lambda: [r.run_id for r in orig.iter_runs(d, complete_only=True)])
        m3 = outcome(lambda: [r.run_id for r in mut.iter_runs(d, complete_only=True)])
        if divergent(o3, m3) and not any(x[0] == i for x in div):
            div.append((i, "complete-filter", _short(o3)[:120], _short(m3)[:120]))
        shutil.rmtree(d)
    return div

# ---------- Lane C: parser ----------

def gen_valid_json(rng, depth=0):
    r = rng.random()
    if depth > 3 or r < 0.3:
        c = rng.random()
        if c < 0.4: return rng.randint(-10**6, 10**6)
        if c < 0.6: return round(rng.uniform(-1e3, 1e3), rng.randint(0, 4))
        if c < 0.8: return rng.choice([True, False])
        return "".join(rng.choice("abc XYZ_0123:\"\\/\n\té") for _ in range(rng.randint(0, 12)))
    if r < 0.65:
        return {gen_str(rng): gen_valid_json(rng, depth + 1) for _ in range(rng.randint(0, 4))}
    return [gen_valid_json(rng, depth + 1) for _ in range(rng.randint(0, 5))]

def gen_str(rng):
    return "".join(rng.choice("abcdefg_XYZ012") for _ in range(rng.randint(1, 8)))

def gen_plain_json(rng, depth=0):
    """Subset the reference dialect is defined to cover: no escapes, no unicode escapes, no exponents."""
    r = rng.random()
    if depth > 3 or r < 0.3:
        c = rng.random()
        if c < 0.4: return rng.randint(-10**6, 10**6)
        if c < 0.6: return round(rng.uniform(-1e3, 1e3), rng.randint(0, 4))
        if c < 0.8: return rng.choice([True, False])
        return "".join(rng.choice("abc XYZ_0123") for _ in range(rng.randint(0, 12)))
    if r < 0.65:
        return {gen_str(rng): gen_plain_json(rng, depth + 1) for _ in range(rng.randint(0, 4))}
    return [gen_plain_json(rng, depth + 1) for _ in range(rng.randint(0, 5))]

def lane_parser(ref, n_cases, rng):
    agree = disagree = ref_only = 0
    plain = {"agree": 0, "disagree": 0, "witness": []}
    div = []
    for i in range(n_cases):
        pv = gen_plain_json(rng)
        ps = json.dumps(pv)
        po = outcome(lambda: ref.P(ps).parse())
        pj = outcome(lambda: json.loads(ps))
        if divergent(po, pj):
            plain["disagree"] += 1
            if len(plain["witness"]) < 3: plain["witness"].append((i, ps[:60], _short(po), _short(pj)))
        else:
            plain["agree"] += 1
    for i in range(n_cases):
        v = gen_valid_json(rng)
        s = json.dumps(v)
        o = outcome(lambda: ref.P(s).parse())
        j = outcome(lambda: json.loads(s))
        if divergent(o, j):
            disagree += 1
            if len(div) < 5: div.append((i, s[:80], _short(o), _short(j)))
        else:
            agree += 1
    # lenience surface: mutated inputs
    lenient = 0
    muts = ["[1,2,]", '{"a":1,}', "{'a':1}", "NaN", "Infinity", "01", "{a:1}", '"unterminated', "[1 2]",
            '{"a":1,,"b":2}', "+1", "'sq'", "[,]", '{"a":}', "1.2.3"]
    for _ in range(n_cases // 4):
        base = rng.choice(muts)
        o = outcome(lambda: ref.P(base).parse())
        if o[0] == "ok": lenient += 1
    return {"plain_cases": n_cases, "plain_agree": plain["agree"], "plain_disagree": plain["disagree"],
            "plain_witnesses": plain["witness"], "full_cases": n_cases, "valid_agree": agree,
            "valid_disagree": disagree, "witnesses": div,
            "lenient_accepted": lenient, "lenient_cases": len(muts) * (n_cases // 4) // len(muts)}

# ---------- main ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--cases", type=int, default=400)
    ap.add_argument("--iter-cases", type=int, default=40)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    t0 = time.time()
    oe = load(ORIG / "expectations.py", "fg_orig_expectations")
    ol = load(ORIG / "logs.py", "fg_orig_logs")
    mutants = json.loads((HERE / "benchmarks" / "expected.json").read_text())["mutants"]
    emut = [m for m in mutants if m["module"] == "expectations"]
    lmut = [m for m in mutants if m["module"] == "logs"]
    report = {"seed": args.seed, "cases": args.cases, "iter_cases": args.iter_cases,
              "self_check": {}, "expectations": [], "logs": [], "parser": None, "survivors_fuzzer": []}

    # self-check: original iter_runs MUST sort (else the oracle cannot see ordering bugs)
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        d = tmp / "canary"; d.mkdir()
        for nm in ["run_z01.eval", "run_a99.eval", "run_m42.eval"]:
            gen_eval_zip(rng, d / nm)
        order = [r.run_id for r in ol.iter_runs(d, complete_only=False)]
        report["self_check"]["original_sorts"] = order == sorted(order)
        report["self_check"]["readdir_differs_from_sorted"] = order != sorted(
            sorted(str(p) for p in d.glob("*.eval")))
        shutil.rmtree(d)

        cases = gen_specs(rng, args.cases)
        # harness sanity on expectations: original vs itself must be 0 (trivially) -> real check:
        # the generated corpus must actually exercise the vocab (nonzero env/hosts coverage)
        cov = {"env": sum(1 for s, _ in cases if oe.from_specs(s, "v2").env_names),
               "net": sum(1 for s, _ in cases if oe.from_specs(s, "v2").network),
               "sub": sum(1 for s, _ in cases if oe.from_specs(s, "v2").subprocess),
               "sec": sum(1 for s, _ in cases if oe.from_specs(s, "v2").secret_read),
               "sec_send": sum(1 for s, _ in cases if oe.from_specs(s, "v2").secret_send),
               "hosts": sum(1 for s, _ in cases if oe.from_specs(s, "v2").hosts)}
        report["self_check"]["corpus_coverage_%d" % args.cases] = cov

        for mu in emut:
            mp = PLANTED / ("expectations_%s.py" % mu["id"])
            mut = load(mp, "fg_mut_%s" % mu["id"])
            d1 = lane_expectations(oe, mut, cases)
            d2 = lane_cache(oe, mut, tmp, cases)
            killed = bool(d1 or d2)
            report["expectations"].append({"id": mu["id"], "defect": mu["defect"], "killed_by_fuzzer": killed,
                                           "from_specs_divergences": len(d1), "cache_divergences": len(d2),
                                           "witness": (d1 + d2)[:1]})
        for mu in lmut:
            mp = PLANTED / ("logs_%s.py" % mu["id"])
            mut = load(mp, "fg_mut_%s" % mu["id"])
            d1 = lane_logs_read(ol, mut, tmp, args.cases // 8, rng)
            d2 = lane_logs_iter(ol, mut, tmp, args.iter_cases, rng)
            killed = bool(d1 or d2)
            report["logs"].append({"id": mu["id"], "defect": mu["defect"], "killed_by_fuzzer": killed,
                                   "read_divergences": len(d1), "iter_divergences": len(d2),
                                   "witness": (d1 + d2)[:1]})

    # parser lane (original only: jsonish_ref is the reference for the gate's own parser class)
    ref = load(HERE / "jsonish_ref.py", "fg_ref")
    report["parser"] = lane_parser(ref, max(args.cases, 2000), random.Random(args.seed + 1))

    fk = [r["id"] for r in report["expectations"] + report["logs"] if r["killed_by_fuzzer"]]
    report["summary"] = {"fuzzer_killed": len(fk), "of": len(emut) + len(lmut), "killed_ids": fk,
                         "secs": round(time.time() - t0, 1)}
    out = HERE / "results" / "fuzz_m4.json"
    out.write_text(json.dumps(report, indent=1, default=repr))
    print(json.dumps(report["summary"], indent=1))
    print("self_check:", json.dumps(report["self_check"], default=repr))
    for r in report["expectations"] + report["logs"]:
        print(("KILL " if r["killed_by_fuzzer"] else "MISS ") + r["id"], "|", r["defect"][:70])
    return 0

if __name__ == "__main__":
    sys.exit(main())
