"""Supplemental unseen evaluation: typed name + website, frozen universe.

Same journey and harness as p98_pass (non-registered path). Refuses to run if
UNSEEN_SUPPLEMENT.json changed after freezing; writes only under sealed_*.
"""
import hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "docs/engineering/prospect98"
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts/prospect100"))
import public_journey_ten as PJT
import next40_qualification as NQ
import next40_owner as OWNER


def main():
    out = pathlib.Path(sys.argv[1])
    if not out.name.startswith("sealed_"):
        raise SystemExit("writes under sealed_* only")
    want = (D / "UNSEEN_SUPPLEMENT.sha256").read_text().split()[0]
    raw = (D / "UNSEEN_SUPPLEMENT.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise SystemExit("UNSEEN_SUPPLEMENT.json changed after it was frozen")
    rows = json.loads(raw)["companies"]
    out.mkdir(parents=True, exist_ok=True)
    domains = {c["typed"].lower(): c["primary_domain"] for c in rows}
    found, real = {}, PJT.suggest_live

    def suggest(op, t):
        res, took, st = real(op, t)
        dom = domains.get(t.strip().lower())
        if dom is None:
            return res, took, st
        hit = [r for r in res if dom in str(r.get("domain") or "")]
        found[t] = {"offered": len(res), "domain_hit": bool(hit),
                    "first": (res[0].get("legal_name") or res[0].get("common_name")) if res else None}
        if not hit:
            res = [{"legal_name": t, "common_name": t, "domain": dom, "entity_id": "", "cik": "",
                    "ticker": "", "country": "", "source": "typed website (no suggestion offered)"}]
        else:
            res = [dict(hit[0], entity_id="")]
        return res, took, st

    PJT.suggest_live = suggest
    order = [(c["position"], c["typed"], "", [c["typed"]], c["category"]) for c in rows]
    for _p, name, *_ in order:
        PJT.PREFIXES[name] = []
    NQ.FORTY = order; NQ.COHORTS = {"ALL": [r[0] for r in order]}
    NQ.STATE = out / "state.json"; NQ.ROOT = out; OWNER.LOCK = out / "owner.json"
    sys.argv = [sys.argv[0], "--cohort", "ALL"]
    rc = NQ.main()
    (out / "search_offers.json").write_text(json.dumps(found, indent=1))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
