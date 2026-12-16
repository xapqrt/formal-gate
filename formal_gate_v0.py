#!/usr/bin/env python3
"""formal-gate v0 (surge Dec 14, $0 CPU): property gate on generated code.
Self-contained: embeds a small JSON-subset parser (system under test), generates
mechanical mutants (the planted-bug set), runs each through the property gate,
reports the catch rate. --selftest skips the prior-art network step."""
import json, os, re, sys, datetime

JSONISH = r'''
import re
class P:
    def __init__(self, s): self.s=s; self.i=0
    def ws(self):
        while self.i < len(self.s) and self.s[self.i] in ' \t\n\r': self.i+=1
    def parse(self):
        self.ws(); v=self.val(); self.ws()
        if self.i != len(self.s): raise ValueError('trailing')
        return v
    def val(self):
        self.ws()
        c=self.s[self.i] if self.i < len(self.s) else ''
        if c=='{': return self.obj()
        if c=='[': return self.arr()
        if c=='"': return self.str_()
        if c in '-0123456789': return self.num()
        for lit,py in (('true',True),('false',False),('null',None)):
            if self.s.startswith(lit,self.i): self.i+=len(lit); return py
        raise ValueError('bad token')
    def obj(self):
        self.i+=1; d={}
        self.ws()
        if self.i < len(self.s) and self.s[self.i]=='}': self.i+=1; return d
        while True:
            self.ws(); k=self.str_(); self.ws()
            if self.i >= len(self.s) or self.s[self.i]!=':': raise ValueError('expect colon')
            self.i+=1; d[k]=self.val(); self.ws()
            if self.i < len(self.s) and self.s[self.i]==',': self.i+=1; continue
            if self.i < len(self.s) and self.s[self.i]=='}': self.i+=1; return d
            raise ValueError('expect comma or brace')
    def arr(self):
        self.i+=1; a=[]
        self.ws()
        if self.i < len(self.s) and self.s[self.i]==']': self.i+=1; return a
        while True:
            a.append(self.val()); self.ws()
            if self.i < len(self.s) and self.s[self.i]==',': self.i+=1; continue
            if self.i < len(self.s) and self.s[self.i]==']': self.i+=1; return a
            raise ValueError('expect comma or bracket')
    def str_(self):
        self.i+=1; out=''
        while True:
            if self.i >= len(self.s): raise ValueError('unterminated string')
            c=self.s[self.i]
            if c=='"': self.i+=1; return out
            if c=='\\':
                if self.i+1 >= len(self.s): raise ValueError('bad escape')
                self.i+=2; out+=self.s[self.i-1]; continue
            out+=c; self.i+=1
    def num(self):
        m=re.match(r'-?[0-9]+(\.[0-9]+)?', self.s[self.i:])
        if not m: raise ValueError('bad num')
        self.i+=m.end(); t=m.group(0)
        return float(t) if '.' in t else int(t)

def serialize(v):
    if v is True: return 'true'
    if v is False: return 'false'
    if v is None: return 'null'
    if isinstance(v,(int,float)): return str(v)
    if isinstance(v,str): return '"'+v.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(v,list): return '['+','.join(serialize(x) for x in v)+']'
    if isinstance(v,dict): return '{'+','.join(serialize(k)+':'+serialize(x) for k,x in v.items())+'}'
    raise TypeError(type(v))
'''

SAMPLES = ['{"a":1}', '[1,2,3]', '{"a":[1,{"b":null}],"c":"x"}', '"hi"', '3.5',
           '{"nested":{"deep":[true,false,null]}}', '[]', '{}', '{"k":"a\\"b"}']

MUTATORS = [
    (r"self\.i < len\(self\.s\)", "self.i <= len(self.s)"),
    (r"if c=='\{'", "if c=='['"),
    (r"if c=='\['", "if c=='{'"),
    (r"self\.i\+=1; continue", "self.i+=2; continue"),
    (r"out\+=c; self\.i\+=1", "out+=c.upper(); self.i+=1"),
    (r"raise ValueError\('expect comma or brace'\)", "return d"),
    (r"raise ValueError\('expect comma or bracket'\)", "return a"),
    (r"return float\(t\) if '\.' in t else int\(t\)", "return float(t)"),
    (r"self\.i\+=m\.end\(\)", "self.i+=m.end()-1"),
    (r"if c=='\\\\':", "if c=='x':"),
    (r"self\.i\+=2; out\+=self\.s\[self\.i-1\]", "self.i+=1; out+=self.s[self.i-1]"),
    (r"'true',True", "'true',1"),
]

def make_mutants():
    lines = JSONISH.split('\n')
    out = []
    for pat, rep in MUTATORS:
        rx = re.compile(pat)
        for idx, ln in enumerate(lines):
            if rx.search(ln):
                m = list(lines); m[idx] = rx.sub(rep, ln, count=1)
                if '\n'.join(m) != JSONISH:
                    out.append((f"{pat[:28]}@L{idx}", '\n'.join(m)))
    return out

def run_module(src, snippet):
    """Run a snippet against a parser variant in an isolated subprocess."""
    import subprocess, tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as f:
        f.write(src + '\n' + snippet)
        path = f.name
    try:
        r = subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=15)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    finally:
        os.unlink(path)

RT_SNIPPET = '''
res=[]
for s in SAMPLES:
    try:
        v=P(s).parse(); res.append((s, serialize(v)==s or P(serialize(v)).parse()==v, 'ok'))
    except Exception as e:
        res.append((s, False, 'ERR '+str(e)[:40]))
print(json.dumps(res))
'''
# samples must be defined inside the subprocess too
RT_SNIPPET = "import json\nSAMPLES=" + repr(SAMPLES) + "\n" + RT_SNIPPET.split('\n',1)[1]

TRUNC_SNIPPET = '''
import json
bad=[]
for s in SAMPLES:
    for k in range(1, len(s)):
        p = s[:k]
        try:
            json.loads(p)  # a prefix that is itself complete valid JSON is not truncation
            continue
        except Exception:
            pass
        try:
            P(p).parse(); bad.append(p)
        except Exception:
            pass
print(json.dumps(bad))
'''
TRUNC_SNIPPET = "SAMPLES=" + repr(SAMPLES) + "\n" + TRUNC_SNIPPET

BAL_SNIPPET = '''
import json
acc=[]
for s in ['{','[','{[',']}','[}','{]}','[]]','[[]','{}}','}','{]','[}','"a":1','[1,2','"a"','"a":}','"a" 1}','[1,]','"a":1,}','[,1]','{,}','"a":{"b":','"abc','"ab"junk','01','+1','.5','1.','tru','nul','"a":01}','"\q"']:
    try:
        P(s).parse(); acc.append(s)
    except Exception:
        pass
print(json.dumps(acc))
'''


def z3_balanced_witness(accepted):
    """Real z3 refutation of the accepted-strings-are-balanced invariant.

    For every accepted string the bracket-depth walk is encoded as an SMT
    constraint chain (depth_0 == 0; depth_{i+1} == depth_i + step(char)), and
    the solver is asked to satisfy the NEGATION of the invariant: some depth
    dips below zero or the final depth is nonzero. sat means the invariant is
    violated and the z3 model IS the counterexample witness; unsat means z3
    proved the string balanced. Returns a witness string for the first
    violating input, None when every accepted string is proven balanced, or
    "z3-unavailable".
    """
    try:
        import z3
    except ImportError:
        return "z3-unavailable"
    for s in accepted:
        if not s:
            continue
        depths = [z3.Int("d_%d" % i) for i in range(len(s) + 1)]
        cons = [depths[0] == 0]
        for i, c in enumerate(s):
            step = 1 if c in "{[" else (-1 if c in "}]" else 0)
            cons.append(depths[i + 1] == depths[i] + step)
        props = z3.And([d >= 0 for d in depths] + [depths[-1] == 0])
        solver = z3.Solver()
        for c in cons:
            solver.add(c)
        solver.add(z3.Not(props))
        if solver.check() == z3.sat:
            m = solver.model()
            vals = [m.eval(d).as_long() for d in depths]
            first_neg = next((i for i, v in enumerate(vals) if v < 0), None)
            if first_neg is not None:
                return "idx=%d depth=%d :: %r" % (first_neg, vals[first_neg], s[:40])
            return "final-depth=%d :: %r" % (vals[-1], s[:40])
    return None


def gate_variant(mut_name, src):
    """Run all properties against one variant; return (violations, witnesses)."""
    viol = []
    rc, out, err = run_module(src, RT_SNIPPET)
    if rc != 0:
        viol.append(('roundtrip-crash', (err or 'crash')[:80])); 
    else:
        for s, ok, msg in json.loads(out):
            if not ok: viol.append(('roundtrip', f"{s} :: {msg}"))
    rc, out, err = run_module(src, TRUNC_SNIPPET)
    if rc == 0:
        bad = json.loads(out)
        if bad: viol.append(('truncated-accepted', str(bad[:3])))
    rc, out, err = run_module(src, BAL_SNIPPET)
    if rc == 0:
        acc = json.loads(out)
        w = z3_balanced_witness(acc)
        if w: viol.append(('unbalanced-accepted', str(w)[:80]))
    return viol

def prior_art(outdir):
    path = os.path.join(outdir, 'docs', 'prior_art.md')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ["# formal-gate prior-art scan (surge %s)" % datetime.date.today().isoformat(), ""]
    try:
        import arxiv
        search = arxiv.Search(query="formal verification LLM generated code property checking",
                              max_results=8, sort_by=arxiv.SortCriterion.SubmittedDate)
        for r in search.results():
            lines.append("- %s (%s) %s" % (r.title.replace('\n', ' '), r.published.date(), r.entry_id))
    except Exception as e:
        lines.append("- arxiv scan unavailable this run: %s" % str(e)[:120])
    try:
        from semanticscholar import SemanticScholar
        sch = SemanticScholar(timeout=20)
        for r in (sch.search_paper("z3 property checks LLM generated code gate") or [])[:8]:
            lines.append("- %s (%s) citations=%s" % (r.title, getattr(r, 'year', '?'), getattr(r, 'citationCount', '?')))
    except Exception as e:
        lines.append("- semanticscholar scan unavailable this run: %s" % str(e)[:120])
    lines += ["", "NOTE: leads only, read before citing (Vivaan rule). Applied-gate-for-own-repos angle per bigbets.md."]
    open(path, 'w').write('\n'.join(lines) + '\n')
    print('prior_art written:', path)

def main():
    selftest = '--selftest' in sys.argv
    outdir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(outdir, 'results'), exist_ok=True)
    if not selftest:
        try: prior_art(outdir)
        except Exception as e: print('prior-art step failed:', e)
    ref = outdir and os.path.join(outdir, 'jsonish_ref.py')
    open(ref, 'w').write(JSONISH)
    # sanity: the reference must pass every property
    ref_viol = gate_variant('reference', JSONISH)
    print('reference violations:', ref_viol)
    mutants = make_mutants()
    print('mutants generated:', len(mutants))
    rows = []
    caught = 0
    for name, src in mutants:
        v = gate_variant(name, src)
        rows.append({'mutant': name, 'violations': v})
        if v: caught += 1
    report = {'date': datetime.date.today().isoformat(),
              'mutants': len(mutants), 'caught': caught,
              'catch_rate': round(caught / len(mutants), 3) if mutants else 0,
              'reference_clean': not ref_viol, 'rows': rows}
    out = os.path.join(outdir, 'results', 'formal_gate_v0.json')
    json.dump(report, open(out, 'w'), indent=1)
    print('catch rate: %d/%d = %.1f%%' % (caught, len(mutants), 100 * report['catch_rate']))
    print('report:', out)

if __name__ == '__main__':
    main()
