"""Re-run the 12 regressed previous-universe companies ONE AT A TIME on c5."""
import json, pathlib, sys
sys.path.insert(0, "scripts"); sys.path.insert(0, "scripts/prospect100"); sys.path.insert(0, "scripts/prospect100/resume")
import regression75_pass as R
import live_pass as LP
import next40_qualification as NQ
import public_journey_ten as PJT
W75 = {"Commvault", "Emerson Electric", "FiscalNote", "Material Security", "Rubrik", "Samsara"}
W100 = {"BILL", "BlackLine", "FactSet", "Morningstar", "N-able", "Torq"}
rows = [r for r in R.universe() if r[1] in W75]
p100, _stops = LP.cohort_rows()
rows += [r for r in p100 if r[1] in W100]
sha = NQ._sha(); out = {}
for n, name, eid, prefixes, cat in rows:
    PJT.PREFIXES[name] = prefixes
    r = NQ.run_one(n, name, eid, prefixes, cat, sha)
    out[name] = r
    print(name, r.get("final_class"), (r.get("discovery") or {}).get("independent_origins"), r.get("history_level"), r.get("core_s"), flush=True)
pathlib.Path(sys.argv[1]).write_text(json.dumps({"rows": {k: v for k, v in out.items()}}, indent=1, default=str))
