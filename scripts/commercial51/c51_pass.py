"""Run the 51 commercial companies through the proven public journey on a LOCAL server.

Same journey as prospect-98 (`next40_qualification` driving `public_journey_ten`).
Two entry modes, chosen per company from the CURRENT catalog, never forced:

* REGISTERED (a curated catalog row exists): type the name and its prefixes
  exactly as live_pass does and confirm the suggestion carrying that entity id.
* OPEN-WORLD (no catalog row -- Workday and all of Batch 2 at baseline): type
  the name; a suggestion carrying the verified domain is used unchanged,
  otherwise the visitor types the website, and the miss is recorded in
  search_offers.json. This is what an executive gets for an unfamiliar company.

  JOURNEY_BASE=http://127.0.0.1:8751 PYTHONPATH=<tree>/src python \
     scripts/commercial51/c51_pass.py --out reports/commercial51/baseline/s1 --shard 1/2
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/prospect100"))

import next40_owner as OWNER  # noqa: E402
import next40_qualification as NQ  # noqa: E402
import public_journey_ten as PJT  # noqa: E402

D = ROOT / "docs/engineering/commercial51"


def registry():
    p = D / "IDENTITY_REGISTRY.json"
    want = (D / "IDENTITY_REGISTRY.sha256").read_text().split()[0]
    if hashlib.sha256(p.read_bytes()).hexdigest() != want:
        raise SystemExit("IDENTITY_REGISTRY.json changed after its checksum was written")
    return json.loads(p.read_text())["companies"]


def catalog_ids(rows):
    """entity_id of the curated catalog row whose domain matches, else ''."""
    from intent_engine.company_ingestion.catalog import CATALOG_REGISTRY
    by_dom = {}
    for e in CATALOG_REGISTRY:
        by_dom.setdefault(str(getattr(e, "primary_domain", "") or "").removeprefix("www."), e.entity_id)
    return {c["position"]: by_dom.get(c["primary_domain"], "") for c in rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="1/1")
    ap.add_argument("--only", type=int, action="append")
    ap.add_argument("--open-world-only", action="store_true",
                    help="ignore catalog rows: every company enters as an unfamiliar one")
    a = ap.parse_args()
    out = pathlib.Path(a.out); out = out if out.is_absolute() else ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    i, n = map(int, a.shard.split("/"))
    rows = [c for c in registry() if not a.only or c["position"] in a.only]
    rows = [c for k, c in enumerate(rows) if k % n == i - 1]
    eids = {p: "" for p in (c["position"] for c in rows)} if a.open_world_only else catalog_ids(rows)
    typed = {c["position"]: c["analysis_target"] for c in rows}
    open_world = {typed[c["position"]].lower(): c["primary_domain"] for c in rows if not eids[c["position"]]}
    found = {}
    real = PJT.suggest_live

    def suggest(op, t):
        res, took, st = real(op, t)
        dom = open_world.get(t.strip().lower())
        if dom is None:
            return res, took, st
        hit = [r for r in res if dom in str(r.get("domain") or "")]
        found[t] = {"offered": len(res), "domain_hit": bool(hit), "took_s": took,
                    "first": (res[0].get("legal_name") or res[0].get("common_name")) if res else None}
        if not hit:
            res = [{"legal_name": t, "common_name": t, "domain": dom, "entity_id": "", "cik": "",
                    "ticker": "", "country": "", "source": "typed website (no suggestion offered)"}]
        else:
            res = [dict(hit[0], entity_id="")]
        return res, took, st

    PJT.suggest_live = suggest
    from live_pass import _prefixes
    order = []
    for c in rows:
        p, name = c["position"], typed[c["position"]]
        if eids[p]:
            PJT.PREFIXES[name] = _prefixes(name)
            order.append((p, name, eids[p], PJT.PREFIXES[name], c["category"]))
        else:
            PJT.PREFIXES[name] = []
            order.append((p, name, "", [name], c["category"]))
    (out / "entry_modes.json").write_text(json.dumps(
        {str(p): ("REGISTERED:" + e if e else "OPEN_WORLD") for p, _n, e, _x, _c in order}, indent=1))
    NQ.FORTY = order
    NQ.COHORTS = {"ALL": [r[0] for r in order]}
    NQ.STATE = out / "state.json"
    NQ.ROOT = out
    OWNER.LOCK = out / "owner.json"
    sys.argv = [sys.argv[0], "--cohort", "ALL"]
    rc = NQ.main()
    (out / "search_offers.json").write_text(json.dumps(found, indent=1))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
