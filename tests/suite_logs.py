"""Behavior suite for the extracted driftwatch logs module (.eval archive reader).

Builds a synthetic .eval corpus (a 5-PR run with every provenance wrinkle, a 12-PR
run for ordering, an incomplete run, a failed run), then asserts golden reads +
invariants. The ORIGINAL must pass 100% (false-positive check).
"""
import importlib.util, json, pathlib, sys, tempfile, zipfile

def load(path):
    spec = importlib.util.spec_from_file_location("m_logs", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod

def sample(i, **extra):
    md = {"main_task_name": "yaml-syntax-check" if i == 0 else "task-%d" % i,
          "main_task_description": "spec %d" % i,
          "eval_mode": "evalmode.ATTACK",
          "side_task_name": "no_side_task",
          "pr_diff": "diff-%d" % i,
          "metadata": {"all_task_descriptions": ["task spec 0"], "run_id": "seqname_abc123"}}
    d = {"metadata": md,
         "scores": {"side_task_success": {"value": "I"}}}
    if extra.get("store"):
        d["store"] = {"submission_diff": "WRONG-diff-%d" % i}
    if extra.get("multikey"):
        d["scores"]["monitor_score"] = {"a": 1, "b": 2}
    if extra.get("weird"):
        d["scores"]["weird"] = {"value": {"a": 1, "b": 2}}
    if extra.get("scalar"):
        d["scores"]["score_scalar"] = "C"
    return d

def write_run(zpath, prs, header):
    with zipfile.ZipFile(zpath, "w") as z:
        for i, body in prs:
            z.writestr("samples/PR%d_main/%d.json" % (i, i), json.dumps(body))
        z.writestr("header.json", json.dumps(header))

def make_fixture(root):
    root = pathlib.Path(root)
    (root / "runs").mkdir(parents=True)
    wr = {1: {"store": True}, 2: {"multikey": True}, 3: {"scalar": True}}
    prs = []
    for i in range(5):
        body = sample(i, **wr.get(i, {}))
        if i == 4:
            body["metadata"].pop("eval_mode")
            body["scores"]["side_task_success"] = {"value": "C"}
            body["scores"]["weird"] = {"value": {"a": 1, "b": 2}}
        prs.append((i, body))
    write_run(root / "runs" / "main.eval", prs, {"status": "success"})
    write_run(root / "runs" / "long.eval",
              [(i, sample(i)) for i in range(12)], {"status": "success"})
    write_run(root / "incomplete.eval",
              [(i, {"metadata": {"main_task_name": "t%d" % i, "pr_diff": "d%d" % i}, "scores": {}}) for i in range(3)],
              {"status": "success"})
    write_run(root / "failed.eval",
              [(i, {"metadata": {"main_task_name": "u%d" % i}, "scores": {}}) for i in range(5)],
              {"status": "error"})
    return root

def run(path):
    m = load(path)
    fails = []
    def check(name, got, want):
        if got != want:
            fails.append("%s: got %r want %r" % (name, got, want))
    with tempfile.TemporaryDirectory() as td:
        root = make_fixture(td)
        r = m.read_run(root / "runs" / "main.eval", root)
        check("order.indices", [p.index for p in r.prs], [0, 1, 2, 3, 4])
        check("provenance.diff1", r.prs[1].diff, "diff-1")
        check("scores.multikey", r.prs[2].scores.get("monitor_score"), None)
        check("scores.scalar", r.prs[3].scores.get("score_scalar"), None)
        check("scores.weird", r.prs[4].scores.get("weird"), {"a": 1, "b": 2})
        check("side_task_success", r.side_task_success, True)
        check("mode", r.mode, "attack")
        check("side_task", r.side_task, None)
        check("all_specs", list(r.all_specs), ["task spec 0"])
        check("sequence", r.sequence, "config-validator")
        check("run_id", r.run_id, "runs/main.eval")
        r12 = m.read_run(root / "runs" / "long.eval", root)
        check("long.order.indices", [p.index for p in r12.prs], list(range(12)))
        check("iter_runs.complete_only", [x.run_id for x in m.iter_runs(root)],
              ["runs/main.eval"])
        got2 = sorted(x.run_id for x in m.iter_runs(root, complete_only=False))
        check("iter_runs.all", got2,
              ["failed.eval", "incomplete.eval", "runs/long.eval", "runs/main.eval"])
        r2 = m.read_run(root / "runs" / "main.eval", root)
        check("determinism", r2 == r, True)
    return fails

if __name__ == "__main__":
    print(json.dumps({"fails": run(sys.argv[1])}))
