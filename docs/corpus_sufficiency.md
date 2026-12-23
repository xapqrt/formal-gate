# formal-gate: corpus sufficiency for the 4 remaining uncaught mutants
(research-engine 02:00 fire Thu Dec 24 2026; CPU-only, $0, model=none, llm_calls=0; closure of the pre-registered v1-c NEXT step, no new chunk/EC id)

Method: differential probe. Reference parser (v0.JSONISH) vs each mutant built exactly as v1-c builds it (v1c.make_semantic_mutants_v1c), run through v1b.run_module on witness inputs; every witness checked absent from the 182-input CORPUS (v1.CORPUS) before use. Probe outputs quoted verbatim below (status, exception type, serialized output).

## Verdicts

1. skip-missing-colon -> ADD-INPUT.
   Witness '{"a"ZZ1}': reference rejects (ValueError expect colon); mutant ACCEPTS and serializes {"a":1} (canon-over-accept).
   Missing shape: an object key followed by exactly two filler characters, then a parseable value. The mutant consumes two chars past the failed colon check (its own i+=1 plus the original i+=1), so one filler char is not enough: '{"a"Z1}' rejects on both sides (mutant error type differs only: bad token vs expect colon, unobservable to the suite); '{"a"X2Y}' also rejects on both (second filler is not a value start).

2. drop-comma-or-brace -> ADD-INPUT.
   Witness '{"a":1 "b":2}' (and '{"a":1"b":2}'): reference rejects (ValueError expect comma or brace); mutant ACCEPTS {"a":1,"b":2} (canon-over-accept) because the dropped raise falls back into the while loop and parses the next pair as a key.
   Missing shape: two key-value pairs with no comma between them. Controls '{"a":1,}' and '{"a":1}}' reject on both sides.

3. accept-bad-escape -> EQUIVALENT (classify-equivalent, no input can distinguish).
   Structural argument: the bad-escape guard (self.i+1 >= len(self.s)) fires only when the backslash is the string's final character; replacing the raise with pass falls through to self.i+=2 then out+=self.s[self.i-1], i.e. s[len(s)], which deterministically raises IndexError. So every input rejects on both sides; only the exception type differs (ValueError vs IndexError), and the suite treats all exceptions as reject (the canonical probe records accept/reject + serialized value only). Same reject-path class as the seven <= bound mutants.
   Probe: '\''-terminated string (repr '"\''): ref reject ValueError bad escape / mut reject IndexError; '"a\\"', '"a\\x"', '"ab"', '"a\\\\b"' all identical accept/reject + output.

4. escape-bound-offbyone -> EQUIVALENT (same mechanism, same class).
   The widened guard (self.i+1 > len(self.s)) is dead code: a character is only read when i < len(s), so i+1 <= len(s) always, and the guard can never fire. The trailing-backslash state therefore falls through to the same deterministic IndexError. Probe identical to (3): ref ValueError bad escape / mut IndexError on the trailing-backslash input; all other witnesses identical.

## Projection if the two witnesses join CORPUS (NOT executed this fire)
Raw catch 24 -> 26 of 36 (72.2%); equivalent-classified 8 -> 10; adjusted catch 26/26 = 100% of non-equivalent mutants. Executing the corpus change is a v1 build step: it needs decision.json + check_decision.py (rule 3), and the v1 THINK gate is BLOCKED on ops/underperform.flag. Recorded here as the pre-registered add-inputs for when the gate clears.

No external action, nothing pushed, no new READY rows (closure-only gate still up: research-queue READY >= 50).
