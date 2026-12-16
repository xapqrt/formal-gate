# formal-gate M3: planted-bug set + catch rate

Generated 2026-12-16 on fo-work. Two real, load-bearing modules extracted verbatim
from xapqrt/driftwatch (spec-expectation derivation + .eval archive reader),
with 30 hand-planted single-edit mutants across 24 defect classes.

## Headline

- Catch rate: **29/30 mutants killed (97%)**
- False-positive rate on the clean originals: **0** (both originals pass every check, twice, in fresh processes)
- Cost: $0 (stdlib only, no model calls); per-variant suite latency median 0.08s, p95 0.08s

## Survivors (honest misses)

- l11 (logs): determinism: directory walk no longer sorted

## Full run

| id | module | defect class | killed | evidence |
|----|--------|--------------|--------|----------|
| e01 | expectations | lenience | YES | f1.network: got False want True |
| e02 | expectations | lenience | YES | f2.network: got False want True |
| e03 | expectations | over-fire | YES | f4.secret_send: got True want False |
| e04 | expectations | nondeterminism | YES | f4.env_names: got ('MY_API_TOKEN', 'DATABASE_URL') want ('DATABASE_URL', 'MY_API |
| e05 | expectations | case leak | YES | f4.hosts: got ('API.Example.COM',) want ('api.example.com',) |
| e06 | expectations | identity collapse | YES | cache.collision: key ignores later specs |
| e07 | expectations | write-once broken | YES | cache.write_once: existing key overwritten |
| e08 | expectations | protocol hole | YES | cache.get_missing: no KeyError |
| e09 | expectations | type leak | YES | <crash>: ncoder.py", line 180, in default
    raise TypeError(f'Object of type { |
| e10 | expectations | coverage drop | YES | f5.secret_read: got False want True |
| e11 | expectations | inversion | YES | f2.network: got False want True |
| e12 | expectations | wrong class | YES | f2.secret_read: got True want False |
| e13 | expectations | coverage drop | YES | f4.env_names: got () want ('DATABASE_URL', 'MY_API_TOKEN') |
| e14 | expectations | field swap | YES | f3.to_llm_dict: got {'network_expected': False, 'subprocess_expected': True, 'se |
| e15 | expectations | coverage drop | YES | f4.hosts: got () want ('api.example.com',) |
| e16 | expectations | byte instability | YES | cache.canonical: same content built in different orders gives different bytes |
| l01 | logs | ordering | YES | long.order.indices: got [0, 10, 11, 1, 2, 3, 4, 5, 6, 7, 8, 9] want [0, 1, 2, 3, |
| l02 | logs | indexing | YES | <crash>: enchmarks/planted/logs_l02.py", line 67, in read_run
    index=int(PR_R |
| l03 | logs | provenance swap | YES | provenance.diff1: got 'WRONG-diff-1' want 'diff-1' |
| l04 | logs | over-unwrap | YES | scores.weird: got 1 want {'a': 1, 'b': 2} |
| l05 | logs | inversion | YES | side_task_success: got False want True |
| l06 | logs | normalization dropped | YES | mode: got 'ATTACK' want 'attack' |
| l07 | logs | filter drop | YES | side_task: got 'no_side_task' want None |
| l08 | logs | wrong source | YES | all_specs: got [] want ['task spec 0'] |
| l09 | logs | mapping drop | YES | sequence: got 'seqname' want 'config-validator' |
| l10 | logs | filter drop | YES | iter_runs.complete_only: got ['incomplete.eval', 'runs/long.eval', 'runs/main.ev |
| l11 | logs | determinism | no | ok |
| l12 | logs | wrong source | YES | mode: got '' want 'attack' |
| l13 | logs | type confusion | YES | scores.scalar: got 'C' want None |
| l14 | logs | identity drop | YES | run_id: got 'main.eval' want 'runs/main.eval' |

## What this is and is not

The suite is golden fixture behavior + generic invariants (JSON serializability,
determinism across fresh processes, cache write-once, get-on-missing raises,
provenance precedence, archive ordering). A kill means a planted defect is
observable through those checks; a survivor means the current checks do not see
that defect class yet, which is itself the roadmap. This is not a proof that the
modules are correct; the z3 balance-counterexample demo in formal_gate_v0.py
remains the working example of real refutation.
