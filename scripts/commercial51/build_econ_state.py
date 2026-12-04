"""Publish an ISOLATED economic state for qualification: production's measured
conditions plus the candidate's new channels, written to a fresh runtime root.

Production (~/intent-engine-market) is READ, never written: its learning ledger
supplies the macro observations and belief rows exactly as the scheduled cycle
uses them (`steps._econ_publish`). The candidate adds the keyless channels
built on this branch (industrial production + dollar from econ/channels-fx-indpro,
and the physical-economy series). The state is published with the same
`econ_bridge.publish_state` the cycle calls, so it passes the same contract.

  PYTHONPATH=src python scripts/commercial51/build_econ_state.py --out reports/commercial51/econ_runtime
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, pathlib

from intent_engine.market import econ_bridge as EB
from intent_engine.market import learning_store as LS
from intent_engine.market import macro_ingest as MI
from intent_engine.market import macro_state as MS

PROD = pathlib.Path.home() / "intent-engine-market"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--as-of", default=datetime.date.today().isoformat())
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    if (out / "econ" / "state_snapshot.jsonl").exists():
        raise SystemExit(f"{out} already holds a state; use a fresh directory")
    out.mkdir(parents=True, exist_ok=True)
    ledger = PROD / LS.DEFAULT_PATH
    before = hashlib.sha256(ledger.read_bytes()).hexdigest()
    store = LS.LearningStore(ledger)
    prod_obs = [MS.from_dict(r) for r in store.macro_observations()]
    rows = list(store.rows())
    got = MI.collect(retrieved_at=a.as_of, only=["federal_reserve_alfred", "federal_reserve_physical"])
    new = list(got["observations"])
    (out / "new_observations.jsonl").write_text(
        "".join(json.dumps(o.as_dict() if hasattr(o, "as_dict") else o.__dict__, default=str) + "\n" for o in new))
    current = MS.as_known_at(prod_obs + new, a.as_of)
    report = EB.publish_state(observations=current, as_of=a.as_of, ledger_rows=rows,
                              runtime_root=out)
    after = hashlib.sha256(ledger.read_bytes()).hexdigest()
    report.update({
        "production_ledger_sha256_before": before, "production_ledger_sha256_after": after,
        "production_untouched": before == after,
        "production_observations": len(prod_obs), "new_observations": len(new),
        "new_series_failed": got["series_failed"], "new_failures": got["failures"]})
    (out / "build_report.json").write_text(json.dumps(report, indent=1, default=str))
    print(json.dumps({k: report[k] for k in ("nodes_published", "conditions_measured",
                                             "unmapped_kinds", "new_observations",
                                             "new_series_failed", "production_untouched")
                      if k in report}, indent=1, default=str))
    return 0 if before == after and not got["series_failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
