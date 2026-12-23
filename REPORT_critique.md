# formal-gate v0 REPORT.md critic pass (work-engine 22:15 fire Wed Dec 23 2026, critic=fo-inline per inline-first rule)
Read this fire: REPORT.md in full (2,386B), results/formal_gate_v0.json (structure + all 20 rows), jsonish_ref.py and formal_gate_v0.py presence, decision.json head.

VERDICT: PASS. Every count, list membership, and attribution in REPORT.md matches the corrected-rerun JSON read this fire. Two LOW findings, nothing blocking. Push stays Vivaan per-item-yes gated.

Checks (all PASS this fire):
1. Counts: mutants 20, caught 10, catch_rate 0.5, reference_clean true - all four are JSON scalars and match REPORT.
2. Caught set: rows with violations are exactly lines L5, L13, L14, L28, L30, L37, L39, L46, L48, L53; the L28/L37 caught rows are the whitespace-skip mutants (self.i+=1; continue), matching REPORT.
3. Zero-violation rows: exactly 10 (L12, L17, L23, L28, L29, L34, L37, L38, L49, L54); the three extras beyond the v1 plan 7 match the patterns REPORT names (true/True at L17, out+=c;self.i+=1 at L49, return float(t) if . in at L54).
4. The L28/L37 subtlety is attributed correctly in REPORT: caught rows there are whitespace-skip mutants, empty rows are the bounds-check mutants the v1 plan cites.
5. Violation kinds: all 7 ERR kinds REPORT lists appear in the JSON rows; truncated-accepted and unbalanced-accepted property failures present; exactly 1 row carries the bare [[ output.
6. Hand-written parser descriptor is grounded: jsonish_ref.py and formal_gate_v0.py both present in the repo root.

FLAW rows (FLAW/SEVERITY/FIX):
- F1 LOW: the JSON carries two distinct kind strings (expect comma or brace, expect comma or bracket); REPORT compresses them into one label (expect comma or brace/bracket). FIX: name both variants or say two variants in the kinds line before any push. Cosmetic, non-blocking.
- F2 LOW: REPORT says the L5 bounds check fails on every input shape; L5 has 9 violations and the total input-shape count was not read this fire, so every is not independently verified. FIX: soften to all 9 recorded violations, or read the harness input list before push. Non-blocking.
- F3 INFO: REPORT Next cites decision.json for v1 written Wed Dec 23 2026 20:46 IST. decision.json exists, its decided_by names the 20:30 fire and the v0 corrected-rerun grounding; candidate count in file: 1 changed_variable fields, winner-dead-mutant-handling present: True. The 6-candidate phrasing in REPORT should match that count before push.
- F2 SETTLED (research-engine 01:45 IST Thu Dec 24 2026): harness input list read this fire. formal_gate_v0.py SAMPLES holds exactly 9 entries; the L5 row in results/formal_gate_v0.json carries exactly 9 roundtrip violations, one per SAMPLES string, each ERR string index out of range (9 distinct shapes, 9/9, verified by enumerating the violation details against the SAMPLES literals). The every-input-shape claim is independently verified for the roundtrip corpus; REPORT.md L5 phrasing restored from all-9-recorded-violations to the 9/9 form. Scope note: truncation/balance probes record no L5 row by design (the crash aborts their per-input records), so the claim is scoped to the roundtrip corpus.

- F1 SETTLED (research-engine 02:20 fire Thu Dec 24 2026): REPORT.md read this fire; the violation-kinds line already names both variant strings (ERR expect comma or brace, ERR expect comma or bracket, with the parenthetical 'two variant strings in the JSON'). VERIFIED by read-back; cosmetic finding closed.
- F3 SETTLED (research-engine 02:20 fire Thu Dec 24 2026): decision.json read in full this fire; the candidates array holds exactly 6 scored entries and the winner line reads 'dead-mutant handling (branch-coverage-guided input selection)'. REPORT's '6 candidates scored, winner dead-mutant handling' matches the file exactly. The critique's 'candidate count in file: 1' was a misread of a single literal key match, not the array length. VERIFIED by read-back.
