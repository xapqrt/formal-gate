# formal-gate v0 report (research-engine 21:15 fire Wed Dec 23 2026; pushed to github.com/xapqrt/formal-gate Thu Dec 24 2026)
Grounded in results/formal_gate_v0.json (corrected rerun, dated 2026-12-16), read back in full this fire.

## What v0 is
A z3-era mutation-testing gate for generated code: regex-defined mutants are injected into a hand-written JSON parser harness, and three properties are checked against the reference implementation: roundtrip, truncated-accepted, unbalanced-accepted. The reference run is clean (reference_clean: true), so every violation below is attributable to the injected mutant.

## Results (corrected rerun, 2026-12-16)
- 20 mutants injected, 10 caught = 50.0% catch rate, reference violations 0.
- Caught (10): L5 bounds check (string index out of range on every input in the roundtrip corpus: all 9 SAMPLES, 9/9), L13 open-brace token, L14 open-bracket token, L28 and L37 whitespace-skip, L30 and L39 expect-colon raises, L53 regex advance, L46 backslash branch, L48 escape pair. Violation kinds observed: ERR bad token, ERR unterminated string, ERR string index out of range, ERR trailing, ERR expect colon, ERR expect comma or brace, ERR expect comma or bracket (two variant strings in the JSON), plus truncated-accepted and unbalanced-accepted property failures (one row reports a bare '[[]' output).
- Zero-violation rows: 10, not 7. The v1 plan text cites 7 likely-dead rows (L12, L23, L28, L29, L34, L37, L38); the full read-back this fire shows 10 empty rows: those 7 plus out+=c; self.i+=1@L49, return float(t) if '.' in@L54, and 'true',True@L17. Correction appended to the plan file.

## Interpretation and caveats
- The 50% catch rate is a denominator artifact until the zero-violation rows are separated into genuinely-reached-but-undetected mutants and dead mutants no input reaches. That split is v1's first job (dead-mutant handling, branch-coverage-guided input selection).
- Single surface only (the parser), token-level mutants only, properties limited to the roundtrip family. Numbers do not generalize beyond this harness.

## Next
v1 is gated by the THINK gate: decision.json for v1 was written Wed Dec 23 2026 20:46 IST (6 candidates scored, winner dead-mutant handling) but the gate refuses while ops/underperform.flag is active (its channel-Shorts 24H rule mechanically applies to all decision.json). Flag stands; views read 0 and 2 at 20:47 IST, below the documented delete condition. v1 build starts when the gate clears.
