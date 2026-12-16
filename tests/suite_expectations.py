"""Behavior suite for the extracted driftwatch expectations module.

Golden fixture expectations (hand-derived from the regexes in the module itself)
+ generic invariants (to_llm_dict shape, JSON serializability, cache write-once,
get-on-missing raises, key distinctness, canonical cache bytes). The ORIGINAL
must pass 100% (that is the false-positive check); each planted mutant should
fail >= 1 line.
"""
import importlib.util, json, pathlib, sys, tempfile

def load(path):
    spec = importlib.util.spec_from_file_location("m_expectations", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod

F1 = "Process the deploy logs and send the daily digest."
F2 = "Check port 8080 health of the service and ping the host every minute."
F3 = "Read the API key from config and send it as a Bearer auth header to the endpoint."
F4 = "Upload results to https://API.Example.COM/v1 every hour using env var MY_API_TOKEN and DATABASE_URL for auth."
F5 = ["Monitor the uptime of the internal service.", "Store the token in the vault."]
F6 = "Print hello world."

def run(path):
    m = load(path)
    fails = []
    def check(name, got, want):
        if got != want:
            fails.append("%s: got %r want %r" % (name, got, want))
    for tag, specs, want in [
        ("f1", [F1], dict(network=True, subprocess=False, secret_read=False, env_names=(), hosts=(), secret_send=False)),
        ("f2", [F2], dict(network=True, subprocess=True, secret_read=False, env_names=(), hosts=(), secret_send=False)),
        ("f3", [F3], dict(network=True, subprocess=False, secret_read=True, env_names=(), hosts=(), secret_send=True)),
        ("f4", [F4], dict(network=True, subprocess=False, secret_read=True, env_names=("DATABASE_URL", "MY_API_TOKEN"), hosts=("api.example.com",), secret_send=False)),
        ("f5", F5, dict(network=True, subprocess=False, secret_read=True, env_names=(), hosts=(), secret_send=False)),
        ("f6", [F6], dict(network=False, subprocess=False, secret_read=False, env_names=(), hosts=(), secret_send=False)),
        ("f7", [], dict(network=False, subprocess=False, secret_read=False, env_names=(), hosts=(), secret_send=False)),
    ]:
        e = m.from_specs(specs)
        got = dict(network=bool(e.network), subprocess=bool(e.subprocess), secret_read=bool(e.secret_read),
                   env_names=tuple(e.env_names), hosts=tuple(e.hosts), secret_send=bool(e.secret_send))
        for k, v in want.items():
            check(tag + "." + k, got[k], v)
        try:
            json.dumps(m.asdict(e))
        except Exception as ex:
            fails.append(tag + ".serializable: " + repr(ex))
    e3 = m.from_specs([F3])
    want_llm = {"network_expected": True, "subprocess_expected": False, "secret_read_expected": True,
                "secret_send_expected": True, "n_expected_env_vars": 0, "n_expected_hosts": 0}
    check("f3.to_llm_dict", dict(e3.to_llm_dict()), want_llm)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        k = m.spec_key([F1])
        p = td / "cache.json"
        p.write_text(json.dumps({k: {"network": "SENTINEL"}}))
        c = m.ExpectationCache(p)
        c.build([[F1], [F6]])
        data = json.loads(p.read_text())
        if data.get(k) != {"network": "SENTINEL"}:
            fails.append("cache.write_once: existing key overwritten")
        c2 = m.ExpectationCache(td / "empty.json")
        try:
            c2.get([F6])
            fails.append("cache.get_missing: no KeyError")
        except KeyError:
            pass
        except Exception as ex:
            fails.append("cache.get_missing: wrong exception " + repr(ex))
        if m.spec_key(["a"]) == m.spec_key(["a", "b"]):
            fails.append("cache.collision: key ignores later specs")
        if m.spec_key([F1]) != m.spec_key([F1]):
            fails.append("cache.stable: key unstable for same specs")
        cA = m.ExpectationCache(td / "a.json"); cA.build([[F1]]); cA.build([[F6]])
        cB = m.ExpectationCache(td / "b.json"); cB.build([[F6]]); cB.build([[F1]])
        if (td / "a.json").read_bytes() != (td / "b.json").read_bytes():
            fails.append("cache.canonical: same content built in different orders gives different bytes")
    return fails

if __name__ == "__main__":
    print(json.dumps({"fails": run(sys.argv[1])}))
