# formal-gate — prep plan (written Dec 14, 1:55 PM IST, CPU lane)

## Bet (bigbets.md #3, RE 4 | PA 3 | SH 3)
z3-based property checks (parsers round-trip, state machines reach no bad states) run as a GATE on
LLM-generated code, with defect catch rate measured on a planted-bug set. Differentiator: the applied
gate-for-my-own-repos angle, not the research frontier (LLM+formal-methods exists; PA already noted Dec 12).

## Status after this prep
- z3-solver 5.5.0 installed in /data/home/formal-gate/.venv ($0, PyPI, no account). Smoke: solver
  answers correctly on an integer constraint (unsat for x+y=10, y=2x, x>0 -> no integer x).
- NOT started as the flagship. Driftwatch stays the one end-to-end project until its writeup ships.
  Everything below is scoped so the project can start the day driftwatch closes.

## v0 scope (what ships first)
1. Property harness: a check runner that takes (generated_code_file, property_spec) and runs each
   property in an isolated subprocess with a hard timeout, memory cap, and no network.
2. Property library v0 (3 properties, all mechanically checkable, no LLM in the loop):
   a. JSON/CSV round-trip: parse(x); serialize; parse again == original AST or values.
   b. State-machine safety: model the code's stated transitions as z3 constraints; assert no
      reachable bad state (or, for protocol code, no unlocked-then-freed ordering).
   c. Invariant preservation on annotated functions: pre/post conditions written as z3 terms over
      symbolic inputs (scope: pure integer/string-length invariants first).
3. Gate mode: exit 2 on violated property WITH the z3 counterexample attached (a real witness, not
   just "failed"). CI-friendly: single command, JSON report.
4. Planted-bug set: 30-50 mutants of real small parsers/state machines (ours: clatter sequencer,
   commit-sense protocol parser, driftwatch spec loader) with known defects; measure catch rate +
   false-positive rate on clean originals. THE headline number.
5. Writeup: repo on github.com/xapqrt + results section (catch rate table, cost/latency per check).

## Repo skeleton (to scaffold at project start)
formal-gate/
  README.md  LICENSE(MIT)  pyproject.toml
  src/formalgate/  runner.py  report.py  z3model.py  properties/{roundtrip.py,statemachine.py,invariants.py}
  properties/     (YAML spec files: name, target symbol, property type, params)
  benchmarks/     planted/ (mutants) originals/ expected.json
  tests/          offline tests, no LLM
  docs/           design.md, results.md

## Milestones
M1 runner + roundtrip property on 5 real files (1 evening)
M2 statemachine property + counterexample rendering (1 evening)
M3 planted-bug set + catch-rate report (2-3 evenings)
M4 writeup + push (critic gate first, per standing rules)

## Standing rules that bind this project
Free only, $0 (z3 is local, no API). No new accounts. Critic pass before any push. Never a paid model.
