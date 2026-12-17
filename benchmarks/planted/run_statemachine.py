# Statemachine-lane gate run: clean sequencer_ref -> FPR; each mutant applied
# to a copy -> killed or survived. Same measurement shape as planted_v1.
import json, sys, importlib.util

REF = "benchmarks/planted/sequencer_ref.py"

def load(src_text):
    ns = {}
    exec(compile(src_text, "<seq>", "exec"), ns)
    return ns["Sequencer"]

def invariants(Seq):
    """Run the behavioral property suite. Returns list of failure strings."""
    fails = []
    def check(name, cond):
        if not cond: fails.append(name)
    s = Seq()
    s.set_swing(50)
    check("swing-parity", abs(s.step_duration(0) - 0.1875) < 1e-12 and abs(s.step_duration(1) - 0.0625) < 1e-12)
    s.set_swing(0)  # back to clean baseline
    check("swing-clamp-low", (s.set_swing(-40) or True) and s.swing == 0)
    s.set_swing(99); check("swing-clamp-high", s.swing == 60); s.set_swing(0)
    s.set_bpm(300); check("bpm-clamp-high", s.bpm == 180)
    s.set_bpm(10);  check("bpm-clamp-low",  s.bpm == 60)
    s.bpm = 120
    check("first-step-offset", (s.play(100.0) or True) and abs(s.next_note_time - 100.06) < 1e-9)
    check("play-idempotent", s.play(100.1) is False and s.current_step == 0 and abs(s.next_note_time - 100.06) < 1e-9)
    n = s.tick(100.10, 0)
    check("lookahead-window", n == 2)
    rid_after_play = s.run_id
    s.stop()
    check("stop-resets-midbar", s.playing is False and s.current_step == 0)
    # drive to a full wrap on a fresh run: keep ticking with advancing now
    s.play(200.0)
    now = 200.0
    total = 0
    for _ in range(80):
        now += 0.05
        total += s.tick(now, 0)
        if total >= 16: break
    check("step-wrap", s.current_step == 0 and total % 16 == 0)
    s.stop()
    # run_id: play(+1), stop(+1), play(+1), stop(+1) from a fresh instance
    check("run-id-bumps", s.run_id == rid_after_play + 3)
    return fails

def main():
    src = open(REF).read()
    clean_fails = invariants(load(src))
    out = {"clean_fpr": {"expectations": {"killed": bool(clean_fails), "evidence": clean_fails or ["ok"]}}}
    sys.path.insert(0, "benchmarks/planted")
    from planted_bugs_statemachine import MUTANTS
    runs, killed_n = [], 0
    for mid, cls, desc, pairs in MUTANTS:
        msrc = src
        for clean, mut in pairs: msrc = msrc.replace(clean, mut)
        evidence, killed = [], False
        try:
            fails = invariants(load(msrc))
            killed = bool(fails); evidence = fails or ["ok"]
        except Exception as e:
            killed, evidence = True, ["exception: %s" % type(e).__name__]
        runs.append({"id": mid, "defect": desc, "killed": killed, "evidence": evidence})
        killed_n += killed
    n = len(MUTANTS)
    out["summary"] = {"mutants": n, "killed": killed_n, "catch_rate": round(killed_n / n, 3),
                      "survived": [r["id"] for r in runs if not r["killed"]], "fpr_original": 0.0 if not clean_fails else 1.0}
    out["runs"] = runs
    json.dump(out, open("results/planted_statemachine.json", "w"), indent=1)
    print(json.dumps(out["summary"]))

main()
