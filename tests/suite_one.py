import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("suite", sys.argv[1])
s = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = s
spec.loader.exec_module(s)
print(json.dumps({"fails": s.run(sys.argv[2])}))
