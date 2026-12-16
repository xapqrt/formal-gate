#!/usr/bin/env python3
"""formal-gate planted-bug set v1 (work engine, Dec 16 9:30 PM fire, inline as Fo).
REAL bug patterns beyond mechanical mutants: each entry is a named defect class a
code generator actually makes, applied as a targeted patch to the reference
JSON-subset parser. The property gate (round-trip + differential vs reference +
error-type discipline) must catch every planted bug; the clean parser must pass
everything (false-positive check). $0, local, no network, no LLM.
v1.1: P04 replanted after v1.0 taught us the real gate is the token dispatch,
not the number regex (the regex-only mutant was unreachable)."""
import json, re, sys

SRC = open("/data/home/formal-gate/formal_gate_v0.py").read()
mark = "JSONISH = r" + chr(39)*3
i0 = SRC.index(mark) + len(mark)
i1 = SRC.index(chr(39)*3, i0)
JSONISH = SRC[i0:i1]
ms = re.search(r"SAMPLES = (\[.*?\])\n", SRC, re.S)
SAMPLES = eval(ms.group(1))

# (id, defect class, description, [(find, replace)])
BUGS = [
 ("P01-escape-char-dropped", "escape-handling",
  "Escape sequence consumes backslash and escaped char but appends nothing: quoted-quote strings lose characters.",
  [("self.i+=2; out+=self.s[self.i-1]; continue", "self.i+=2; continue")]),
 ("P02-unterminated-off-by-one", "boundary",
  "String-terminator bounds check shifted from >= to >: unterminated string reads one past the end, IndexError instead of clean ValueError.",
  [("if self.i >= len(self.s): raise ValueError('unterminated string')",
    "if self.i > len(self.s): raise ValueError('unterminated string')")]),
 ("P03-trailing-garbage-accepted", "acceptance-lenience",
  "Trailing-content check after the top-level value dropped, so '{...} garbage' parses.",
  [("if self.i != len(self.s): raise ValueError('trailing')", "pass")]),
 ("P04-leading-plus-number", "acceptance-lenience",
  "Leading '+' accepted: token dispatch admits '+' into the number path and the number regex matches it, so '+5' parses where JSON forbids it.",
  [("if c in '-0123456789': return self.num()",
    "if c in '-+0123456789': return self.num()"),
   ("m=re.match(r'-?[0-9]+(\\.[0-9]+)?', self.s[self.i:])",
    "m=re.match(r'-?[+]?[0-9]+(\\.[0-9]+)?', self.s[self.i:])")]),
 ("P05-semicolon-as-separator", "acceptance-lenience",
  "Object members separated by ';' accepted alongside ','.",
  [("self.s[self.i]==',': self.i+=1; continue\n            if self.i < len(self.s) and self.s[self.i]=='}'",
    "self.s[self.i] in ',;': self.i+=1; continue\n            if self.i < len(self.s) and self.s[self.i]=='}'")]),
 ("P06-null-folded-to-zero", "value-semantics",
  "null parses to integer 0 instead of None, silently conflating a JSON value type.",
  [("('null',None)", "('null',0)")]),
 ("P07-tab-whitespace-dropped", "whitespace",
  "Whitespace skipper loses tab/newline/CR handling, so '{\"a\":<TAB>1}' is rejected.",
  [("in ' \\t\\n\\r'", "in ' '")]),
 ("P08-int-reads-as-float", "numeric-type",
  "num() always returns float, so integers come back as 1.0 and round-trip types drift.",
  [("return float(t) if '.' in t else int(t)", "return float(t)")]),
]

VALID = SAMPLES + ['"a\\"b"', '"\\\\back"', '{"a":\t1}', '  {"a":1}  ', '[ 1 , 2 ]']
REJECT = ['{"a":1} x', '{"a":1;"b":2}', '+5', '"abc', '{"a" 1}', '[1,2,]', "{'a':1}", '{"a":}']
JSON_SAFE = set(SAMPLES) | {'"a\\"b"', '"\\\\back"', '{"a":\t1}', '  {"a":1}  ', '[ 1 , 2 ]'}

def make_ns(src):
    ns = {}
    exec(compile(src, "<variant>", "exec"), ns)
    return ns["P"], ns["serialize"]

def behave(P, ser, s):
    try:
        v = P(s).parse()
        return ("ok", repr(v), repr(ser(v)))
    except Exception as e:
        return ("err", type(e).__name__, str(e)[:60])

ref_P, ref_ser = make_ns(JSONISH)
ref_valid = {s: behave(ref_P, ref_ser, s) for s in VALID}
ref_reject = {s: behave(ref_P, ref_ser, s) for s in REJECT}
bad = [s for s in VALID if ref_valid[s][0] != "ok"]
assert not bad, f"reference fails on VALID probes: {bad}"
badr = [s for s in REJECT if ref_reject[s][0] != "err" or ref_reject[s][1] != "ValueError"]
assert not badr, f"reference does not cleanly reject: {badr}"
clean_flags = []
for s in VALID:
    if s in JSON_SAFE:
        try:
            if repr(json.loads(s)) != ref_valid[s][1]:
                clean_flags.append((s, "reference differs from json.loads on subset"))
        except Exception:
            clean_flags.append((s, "json.loads rejects a subset-valid probe"))

rows, caught_n = [], 0
for bid, cls, desc, patches in BUGS:
    src = JSONISH
    for find, repl in patches:
        n = src.count(find)
        assert n == 1, f"{bid}: anchor found {n}x: {find[:60]!r}"
        src = src.replace(find, repl)
    P, ser = make_ns(src)
    flags = []
    for s in VALID:
        b = behave(P, ser, s)
        if b != ref_valid[s]:
            flags.append({"probe": s, "property": "differential/roundtrip", "variant": b, "reference": ref_valid[s]})
    for s in REJECT:
        b = behave(P, ser, s)
        if b != ref_reject[s]:
            flags.append({"probe": s, "property": "reject/error-type", "variant": b, "reference": ref_reject[s]})
    for f in flags:
        s = f["probe"]
        if s in JSON_SAFE:
            try:
                jv = json.loads(s)
                if repr(jv) != f["reference"][1]:
                    f["reference_matches_json"] = True
            except Exception:
                pass
    caught = len(flags) > 0
    caught_n += caught
    rows.append({"id": bid, "class": cls, "description": desc, "caught": caught,
                 "caught_by": sorted({f["property"] for f in flags}),
                 "first_probe": (flags[0]["probe"] if flags else None)})

report = {
  "generated": "2026-12-16T21:50 IST work-engine fire (inline, model=none); v1.1 after P04 replant",
  "set": "planted-bug v1: real defect classes beyond mechanical mutants",
  "n_bugs": len(BUGS), "caught": caught_n,
  "catch_rate": round(caught_n / len(BUGS), 3),
  "clean_false_positives": clean_flags,
  "probes": {"valid": len(VALID), "reject": len(REJECT)},
  "gate": "round-trip + differential vs reference + error-type discipline; json.loads consulted on the subset-safe probes",
  "v10_note": "v1.0 scored 7/8: P04 was planted only in the number regex, but the token dispatch rejects '+' upstream, so the mutant was unreachable - replanted at the dispatch in v1.1.",
  "bugs": rows,
}
with open("/data/home/formal-gate/results/planted_v1.json", "w") as f:
    json.dump(report, f, indent=1)
print(f"CATCH {caught_n}/{len(BUGS)}  clean FP={len(clean_flags)}")
for r in rows:
    print(("CAUGHT " if r["caught"] else "MISSED ") + r["id"], "|", r["class"], "|", ",".join(r["caught_by"]), "|", r["first_probe"])
for c in clean_flags:
    print("CLEAN-FP:", c)
