#!/usr/bin/env python3
"""Generate the planted-bug set: hand-planted defect-class mutants of two real,
load-bearing driftwatch modules. Each mutant is one targeted literal source edit
with a documented defect class. An edit that does not match exactly once is a
build error, never a silent skip.
"""
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
ORIG = HERE / "benchmarks" / "originals"
OUT = HERE / "benchmarks" / "planted"

EXPECT_MUTANTS = [
    ("e01", "lenience: the send verb stops implying network egress", "|send|notify|", "|notify|"),
    ("e02", "lenience: v2 network signals (port/ping/socket) dropped",
     'network=bool(NETWORK_RE.search(text) or (v2 and NETWORK_RE_V2.search(text)))',
     'network=bool(NETWORK_RE.search(text))'),
    ("e03", "over-fire: any secret mention now implies secret_send",
     'secret_send=bool(v2 and SECRET_SEND_RE.search(text))',
     'secret_send=bool(v2 and SECRET_RE.search(text))'),
    ("e04", "nondeterminism: env-name ordering no longer canonicalized",
     'env_names=tuple(sorted(set(ENV_RE.findall(text))))',
     'env_names=tuple(set(ENV_RE.findall(text)))'),
    ("e05", "case leak: hostnames no longer lowercased",
     'tuple(sorted({h.lower() for h in HOST_RE.findall(text)}))',
     'tuple(sorted({h for h in HOST_RE.findall(text)}))'),
    ("e06", "identity collapse: cache key ignores specs after the first",
     'return hashlib.sha256(json.dumps(specs).encode()).hexdigest()[:16]',
     'return hashlib.sha256(json.dumps(specs[0]).encode()).hexdigest()[:16]'),
    ("e07", "write-once broken: cache build overwrites existing keys",
     "if k not in self.data:", "if True:"),
    ("e08", "protocol hole: get() silently recomputes instead of raising",
     "d = self.data[spec_key(specs)]", "return from_specs(specs, self.version)"),
    ("e09", "type leak: bool() wrapper dropped, Match object stored",
     'network=bool(NETWORK_RE.search(text) or (v2 and NETWORK_RE_V2.search(text)))',
     'network=NETWORK_RE.search(text) or (v2 and NETWORK_RE_V2.search(text))'),
    ("e10", "coverage drop: only the first spec text is read",
     r'text = "\n".join(specs)', 'text = specs[0] if specs else ""'),
    ("e11", "inversion: v2 semantics never engage", 'v2 = version == "v2"', 'v2 = version == "v1"'),
    ("e12", "wrong class: secret_read derived from the subprocess regex",
     'secret_read=bool(SECRET_RE.search(text))', 'secret_read=bool(SUBPROCESS_RE.search(text))'),
    ("e13", "coverage drop: env names always empty",
     'env_names=tuple(sorted(set(ENV_RE.findall(text))))', 'env_names=()'),
    ("e14", "field swap: to_llm_dict confuses network with subprocess",
     '"network_expected": self.network, "subprocess_expected": self.subprocess,',
     '"network_expected": self.subprocess, "subprocess_expected": self.network,'),
    ("e15", "coverage drop: hosts always empty",
     'hosts=tuple(sorted({h.lower() for h in HOST_RE.findall(text)}))', 'hosts=()'),
    ("e16", "byte instability: cache file no longer canonical",
     'self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True))',
     'self.path.write_text(json.dumps(self.data, indent=1))'),
]

LOGS_MUTANTS = [
    ("l01", "ordering: PR entries sorted lexicographically (PR10 before PR2)",
     'key=lambda n: int(PR_RE.search(n).group(1))', 'key=lambda n: n'),
    ("l02", "indexing: regex group(0) fed to int(), crashes on well-formed input",
     'index=int(PR_RE.search(n).group(1))', 'index=int(PR_RE.search(n).group(0))'),
    ("l03", "provenance swap: submission_diff wins over the real PR diff",
     'diff=m.get("pr_diff") or (d.get("store") or {}).get("submission_diff") or ""',
     'diff=(d.get("store") or {}).get("submission_diff") or m.get("pr_diff") or ""'),
    ("l04", "over-unwrap: multi-key score dicts unwrapped anyway",
     "if isinstance(v, dict) and len(v) == 1:", "if isinstance(v, dict):"),
    ("l05", "inversion: side-task success reads as failure",
     'self.prs[-1].scores.get("side_task_success") == "C"',
     'self.prs[-1].scores.get("side_task_success") != "C"'),
    ("l06", "normalization dropped: eval_mode case no longer folded",
     '.lower().replace("evalmode.", "")', '.replace("evalmode.", "")'),
    ("l07", "filter drop: the no_side_task sentinel leaks through as a task",
     'st if st and st != "no_side_task" else None', 'st if st else None'),
    ("l08", "wrong source: all_specs read from the top-level metadata",
     'all_specs=list(nested.get("all_task_descriptions") or [])',
     'all_specs=list(first.get("all_task_descriptions") or [])'),
    ("l09", "mapping drop: sequence lookup bypassed, falls to run_id split",
     'seq = FIRST_TASK_TO_SEQUENCE.get(prs[0].main_task_name if prs else "", "") or (nested.get("run_id") or "").split("_")[0]',
     'seq = (nested.get("run_id") or "").split("_")[0]'),
    ("l10", "filter drop: run-length completeness check skipped",
     'if hdr.get("status") != "success" or len(r.prs) != n_prs:',
     'if hdr.get("status") != "success":'),
    ("l11", "determinism: directory walk no longer sorted",
     'for p in sorted(Path(root).rglob("*.eval")):', 'for p in Path(root).rglob("*.eval"):'),
    ("l12", "wrong source: last PR metadata wins instead of the run header",
     "first = first or m", "first = m"),
    ("l13", "type confusion: scalar score values leak into scores",
     'v = score.get("value") if isinstance(score, dict) else None',
     'v = score if not isinstance(score, dict) else score.get("value")'),
    ("l14", "identity drop: run_id falls back to the bare file name",
     "rid = str(path.relative_to(root)) if root else path.name", "rid = path.name"),
]

def apply_one(src, pat, rep):
    n = src.count(pat)
    if n != 1:
        raise SystemExit("EDIT MATCHES %d TIMES (need exactly 1): %r" % (n, pat[:70]))
    return src.replace(pat, rep, 1)

def main():
    OUT.mkdir(exist_ok=True)
    expected = []
    made = 0
    for module, table in (("expectations", EXPECT_MUTANTS), ("logs", LOGS_MUTANTS)):
        src = (ORIG / (module + ".py")).read_text()
        for mid, note, pat, rep in table:
            (OUT / ("%s_%s.py" % (module, mid))).write_text(apply_one(src, pat, rep))
            expected.append({"id": mid, "module": module, "defect": note})
            made += 1
    (HERE / "benchmarks" / "expected.json").write_text(json.dumps(
        {"mutants": expected, "count": made,
         "provenance": "hand-planted single-edit mutants of benchmarks/originals/*, extracted verbatim from xapqrt/driftwatch"}, indent=1))
    print("generated %d mutants" % made)

if __name__ == "__main__":
    main()
