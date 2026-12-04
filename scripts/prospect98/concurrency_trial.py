"""Controlled concurrency trial: the same companies at 1, 2 or 4 at once.

Each trial: a FRESH server (its own store, an EMPTY research memory), the
same tree, the same companies. Records per company the decision class,
independent origins, the discovery coverage and why, journey time; and the
server's CPU and RSS sampled every second.

  python scripts/prospect98/concurrency_trial.py --tree T --port P --concurrency N \
      --companies "FactSet,BlackLine,Samsara,Morningstar" --out DIR
"""
import argparse, concurrent.futures as cf, json, os, pathlib, shutil, subprocess, sys, threading, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
PY = os.path.expanduser("~/intent-engine/.venv/bin/python")

CHILD = r'''
import json, sys
sys.path[:0] = ["scripts", "scripts/prospect100", "scripts/prospect100/resume"]
import live_pass as LP, next40_qualification as NQ, public_journey_ten as PJT, regression75_pass as R
name = sys.argv[1]
rows = [r for r in LP.cohort_rows()[0] + list(R.universe()) if r[1] == name][:1]
n, nm, eid, pre, cat = rows[0]
PJT.PREFIXES[nm] = pre
r = NQ.run_one(n, nm, eid, pre, cat, NQ._sha())
print("RESULT " + json.dumps({"final_class": r.get("final_class"), "origins": (r.get("discovery") or {}).get("independent_origins"),
       "core_s": r.get("core_s"), "history": r.get("history_level")}, default=str))
'''


def sample(pid, stop, out):
    while not stop.is_set():
        try:
            v = subprocess.run(["ps", "-o", "%cpu=,rss=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
            if v: out.append((time.time(), float(v[0]), int(v[1]) // 1024))
        except Exception: pass
        time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    for k in ("--tree", "--port", "--concurrency", "--companies", "--out"): ap.add_argument(k, required=True)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=False)
    rnd = f"conc_{out.name}"; mem = out / "memory"; mem.mkdir()
    env = dict(os.environ, P98_MEMORY=str(mem.resolve()))
    srv = subprocess.Popen(["bash", "scripts/prospect98/serve98.sh", rnd, a.port, a.tree], cwd=ROOT, env=env,
                           stdout=open(out / "server.log", "w"), stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{a.port}"
    for _ in range(90):
        if subprocess.run(["curl", "-s", "-m", "2", base + "/version"], capture_output=True).returncode == 0: break
        time.sleep(1)
    spid = int(subprocess.run(["lsof", "-ti", f"tcp:{a.port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()[0])
    stop, samples = threading.Event(), []
    threading.Thread(target=sample, args=(spid, stop, samples), daemon=True).start()
    names = a.companies.split(","); began = time.time()

    def one(name):
        t = time.time()
        p = subprocess.run([PY, "-c", CHILD, name], cwd=ROOT, capture_output=True, text=True,
                           env=dict(os.environ, JOURNEY_BASE=base, PYTHONPATH=f"{a.tree}/src"), timeout=900)
        line = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
        res = json.loads(line[-1][7:]) if line else {"error": p.stderr[-400:]}
        res.update(company=name, journey_s=round(time.time() - t, 1), started_offset_s=round(t - began, 1))
        return res

    with cf.ThreadPoolExecutor(int(a.concurrency)) as pool:
        results = list(pool.map(one, names))
    stop.set(); time.sleep(1.2)
    store = ROOT / f"reports/prospect98/{rnd}_store/runtime/demo_dossiers"
    for r in results:
        for f in store.glob("*.jsonl"):
            d = json.loads(f.read_text().splitlines()[-1]); b = d.get("founder_block") or {}
            if r["company"].lower().split()[0] in f.name:
                dc = b.get("discovery_coverage") or {}
                r["discovery_coverage"] = dc.get("coverage"); r["discovery_reasons"] = dc.get("rejection_reasons")
                r["budget_exhausted"] = dc.get("budget_exhausted")
    srv.terminate()
    cpu = [s[1] for s in samples]; rss = [s[2] for s in samples]
    summ = {"concurrency": int(a.concurrency), "tree": a.tree, "wall_s": round(time.time() - began, 1),
            "server_cpu_mean": round(sum(cpu) / max(1, len(cpu)), 1), "server_cpu_max": max(cpu or [0]),
            "server_rss_max_mb": max(rss or [0]),
            "decision_grade": sum(r.get("final_class") == "DECISION_GRADE_READING" for r in results),
            "budget_spent": sum(bool(r.get("budget_exhausted")) for r in results), "results": results}
    (out / "trial.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps({k: v for k, v in summ.items() if k != "results"}))
    for r in results: print(r)


if __name__ == "__main__":
    main()
