#!/usr/bin/env python3
"""formal-gate v1-a (research-engine fire Wed Dec 23 evening, $0 CPU):
dead-mutant handling via coverage-guided input selection. ONE variable vs v0:
every mutant is traced line-by-line over an expanded corpus; a mutant whose
mutated line NO corpus input ever reaches is marked dead_mutant=true and drops
out of the catch-rate denominator (reported separately, never as a miss).
The SAME 20 v0 mutants are rerun for a like-for-like delta; raw rate is reported
beside the adjusted rate. Decision gate: /data/home/formal-gate/decision.json,
winner dead-mutant handling; pre-registered prediction: adjusted >= 0.75 with
dead exclusions individually justified, raw rate unchanged-ish, reference
violations 0; adjusted < 0.60 kills the lane at this checkpoint."""
import json, os, re, sys, datetime, importlib.util, tempfile, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import formal_gate_v0 as v0

BAL_STRINGS = ['{','[','{[',']}','[}','{]}','[]]','[[]','{}}','}','{]','"a":1',
               '[1,2','"a"','"a":}','"a" 1}','[1,]','"a":1,}','[,1]','{,}',
               '"a":{"b":','"abc','"ab"junk','01','+1','.5','1.','tru','nul',
               '"a":01}','"\\q"']
EXTRA = ['  {"a" : 1 }  ', '\n\t{"a":1}\n', '{"a":"\\u00e9"}', '{"a":"\\n\\t"}',
         '{"a":"\\\\"}', '{"a":"a\\"b"}', '[null,true,false]', '{"":0}',
         '{"a":1,"b":2,"c":3}', '[[[[1]]]]', '{"a":{"b":{"c":[1]}}}',
         '[{"a":[1]}]', '-0', '-0.5', '0.0', '1e5',
         '123456789012345678901234567890', '007', 'true false', '{}{}',
         '{"a":1}x', '[1,2,]', ',1]', '["a" "b"]', '{"a"1}', '{"a"::1}',
         '{"a":1,,}', '{,}', '[,]', '"unterminated', '{"a"', '{"a":', '[1,',
         '"\\z"', '"\\u12"', '"a\tb"', '"a\nb"', '', ' ', '[ ]', '{ }',
         '"a""b"', '[]]', '}', ']', 'x', 't', 'n', 'f']

def build_corpus():
    corpus = list(v0.SAMPLES)
    for s in v0.SAMPLES:
        corpus += [s[:k] for k in range(1, len(s))]
    corpus += BAL_STRINGS + EXTRA
    return corpus

CORPUS = build_corpus()

RUNNER = r'''
import json, sys, importlib.util
src_path = sys.argv[1]
mut_lineno = int(sys.argv[2])
spec = importlib.util.spec_from_file_location("variantmod", src_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
P = mod.P
covered_union = set()
first_reach = None
for s in CORPUS:
    seen = set()
    def tracer(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == src_path:
            seen.add(frame.f_lineno)
        return tracer
    sys.settrace(tracer)
    try:
        P(s).parse()
    except Exception:
        pass
    sys.settrace(None)
    covered_union |= seen
    if mut_lineno in seen and first_reach is None:
        first_reach = s[:60]
print(json.dumps({"covered": sorted(covered_union), "first_reach": first_reach}))
'''
RUNNER = "CORPUS = " + repr(CORPUS) + "\n" + RUNNER

def coverage_of(src_path, mut_idx):
    lineno = mut_idx + 1
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as f:
        f.write(RUNNER)
        runner = f.name
    try:
        r = subprocess.run([sys.executable, runner, src_path, str(lineno)],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return None, None, (r.stderr.strip() or 'runner failed')[:200]
        d = json.loads(r.stdout)
        return d['covered'], d['first_reach'], None
    finally:
        os.unlink(runner)

def main():
    outdir = os.path.join(HERE, 'results')
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(HERE, 'jsonish_ref.py'), 'w').write(v0.JSONISH)
    ref_viol = v0.gate_variant('reference', v0.JSONISH)
    print('reference violations:', ref_viol)
    if ref_viol:
        print('HALT: reference violation, kill_criteria')
        sys.exit(3)
    mutants = v0.make_mutants()
    print('mutants generated:', len(mutants))
    rows, caught, live = [], 0, 0
    for name, src in mutants:
        m = re.search(r'@L(\d+)$', name)
        idx = int(m.group(1))
        with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as f:
            f.write(src)
            spath = f.name
        try:
            covered, first_reach, cerr = coverage_of(spath, idx)
        finally:
            os.unlink(spath)
        reached = bool(covered) and (idx + 1 in covered)
        row = {'mutant': name, 'mutated_line': idx + 1,
               'line_text': src.split('\n')[idx].strip()[:80], 'reached': reached}
        if not reached:
            row['dead_mutant'] = True
            row['justification'] = ('mutated line never executed by any of %d corpus inputs'
                                    % len(CORPUS)) + ('; coverage runner error: %s' % cerr if cerr else '')
            v = v0.gate_variant(name, src)
            row['violations'] = v
            if v:
                row['note'] = ('violations reported despite no traced reach: '
                               'coverage/gate input mismatch, kept OUT of denominator, flagged for review')
        else:
            row['dead_mutant'] = False
            row['first_reaching_input'] = first_reach
            v = v0.gate_variant(name, src)
            row['violations'] = v
            live += 1
            if v:
                caught += 1
                row['caught_by'] = sorted({t for t, _ in v})
        rows.append(row)
        print('%-42s reached=%-5s viol=%d' % (name[:42], reached, len(v)))
    total = len(mutants)
    dead = total - live
    raw_rate = caught / total
    adj_rate = caught / live if live else 0.0
    report = {'date': datetime.date.today().isoformat(),
              'variant': 'v1-a dead-mutant handling (one variable vs v0)',
              'corpus_size': len(CORPUS), 'mutants': total,
              'reference_clean': not ref_viol, 'reference_violations': ref_viol,
              'reached': live, 'dead_mutants': dead, 'caught': caught,
              'raw_catch_rate': round(raw_rate, 3),
              'adjusted_catch_rate': round(adj_rate, 3),
              'prediction': 'adjusted >= 0.75 with dead exclusions justified; raw unchanged-ish; reference 0',
              'prediction_verdict': ('PASS' if adj_rate >= 0.75 else
                                     ('KILL' if adj_rate < 0.60 else 'BETWEEN')),
              'dead_mutant_names': [r['mutant'] for r in rows if r['dead_mutant']],
              'rows': rows}
    out = os.path.join(outdir, 'formal_gate_v1.json')
    json.dump(report, open(out, 'w'), indent=1)
    print('caught %d/%d live (raw %d/%d = %.1f%%); adjusted %.1f%%; verdict %s'
          % (caught, live, caught, total, 100 * raw_rate, 100 * adj_rate,
             report['prediction_verdict']))
    print('report:', out)

if __name__ == '__main__':
    main()
