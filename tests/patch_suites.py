import pathlib
p = pathlib.Path("suite_expectations.py"); s = p.read_text()
s = s.replace('module.\nimport sys\n\n', 'module.\n\n')
if 'import sys' not in s.split('"""')[2] if s.count('"""') >= 4 else True:
    s = s.replace('import importlib.util, json, pathlib, tempfile',
                  'import importlib.util, json, pathlib, sys, tempfile')
p.write_text(s)
p = pathlib.Path("suite_logs.py"); s = p.read_text()
old = '"runs/long.eval", "runs/main.eval"])'
if old in s:
    s = s.replace(old, '"runs/main.eval"])', 1)
p.write_text(s)
print("patched")
