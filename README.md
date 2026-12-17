# formal-gate

A z3-backed gate for generated code: before anything produced by an AI agent ships,
mechanically check the properties that matter and *refute* bad candidates with
concrete counterexamples, not vibes.

## What is in here

- `formal_gate_v0.py` — the v0 gate: a balance-correctness property for a json-ish
  parser, checked with real z3 refutation (SMT counterexample for any unbalanced
  candidate), plus a 32-probe corpus across lenience/numeric/escape defect classes.
  A candidate fails the gate only when z3 or a probe produces a witness.
- `benchmarks/originals/` — two real, load-bearing modules extracted verbatim from
  [xapqrt/driftwatch](https://github.com/xapqrt/driftwatch): the spec-expectation
  derivation (`expectations.py`) and the .eval archive reader (`logs.py`).
- `benchmarks/planted/` — 30 hand-planted single-edit mutants of those modules
  across 24 defect classes (lenience, over-fire, type leak, provenance swap,
  write-once violation, ordering, nondeterminism, ...), each documented in
  `benchmarks/expected.json`.
- `tests/` — behavior suites for the originals (golden fixtures + generic
  invariants: JSON serializability, cross-process determinism, cache write-once,
  get-on-missing raises, provenance precedence, archive ordering) and the M3
  runner that measures catch rate and false positives.
- `PLAN.md at the repo root` — the original project plan; `docs/results_m3.md` — the M3 report.

## M3 result (Dec 2026)

Catch rate **29/30 (97%)** on hand-planted defects, false-positive rate **0** on
the clean originals, $0 compute (stdlib only, no model calls), per-variant suite
latency median 0.07s. The one survivor (unsorted directory walk) is an honest
miss the current checks cannot observe yet — that is the roadmap, not a fudge.

## Run it

```bash
python3 formal_gate_v0.py          # z3 balance gate + probe corpus
python3 tests/runner_m3.py         # planted-bug catch-rate benchmark
```

Both run offline on CPU. No model, no network, no spend.


## M4 result (Dec 2026): differential fuzzing

`tools/fuzz_differential.py` generates inputs from each module's own grammar
and protocol (spec texts from the regex vocabulary, synthetic .eval zip trees,
randomized directory layouts, JSON inputs), runs the verbatim original against
every planted mutant on the same corpus, and reports divergence as a kill with
a witness. Result: **30/30 killed by the fuzzer alone (100%) in ~6 s**, including
the M3 survivor `l11` (unsorted directory walk, caught on generated multi-file
layouts). Parser lane: 2000/2000 agreement with `json.loads` on the reference
dialect's plain subset; escape/unicode handling is charted as the documented
lenient-dialect boundary. Self-checks (original sorts, readdir order differs
from sorted) are recorded; the l11 kill is filesystem-dependent and the report
says so.

```bash
python3 tools/fuzz_differential.py --seed 20261217 --cases 400 --iter-cases 40
```

## Honest limits

- The suites prove the planted defects are *observable*, not that the modules are
  correct in general. The z3 balance check is the working example of real
  refutation on generated code.
- The planted set is single-edit by design (each mutant isolates one defect
  class); compound bugs are future work.
