"""Name-only open-world discovery, scored against a frozen identity list.

Discovery never reads the catalog, so a known universe measures the
MECHANISM; the result is labelled post-exposure for any company already
researched. Website entry is not counted; a catalog row is not counted.

  PYTHONPATH=<tree>/src python scripts/prospect98/discovery_eval.py --universe U.json --out OUT.json
U.json: {"companies":[{"typed":..., "primary_domain":..., "cik": optional}]}
"""
import argparse, json, pathlib, statistics, sys, time
from intent_engine.company_ingestion import discover as CD


def reg(host):
    h = CD._host(host)
    return ".".join(h.split(".")[-2:]) if h else ""


def score(row, r):
    want, wcik = reg(row["primary_domain"]), str(row.get("cik") or "").lstrip("0")
    def hit(c):
        return (want and reg(c.domain) == want) or (wcik and c.cik == wcik)
    cands = r.candidates
    pos = next((i for i, c in enumerate(cands) if hit(c)), None)
    first = cands[0] if cands else None
    return {"typed": row["typed"], "want": want, "outcome": r.outcome,
            "discovered": pos is not None, "first_correct": pos == 0,
            "position": pos, "n_candidates": len(cands),
            "resolved_verified": pos is not None and cands[pos].verified,
            "false_positive_first": bool(first and pos != 0 and first.verified),
            "ambiguous": r.outcome == CD.AMBIGUOUS,
            "silent_sources": [k for k, v in r.sources.items() if v["status"] in (CD.UNAVAILABLE, CD.TIMEOUT)],
            "first": first.as_dict() if first else None, "took_s": round(r.took_s, 2),
            "candidates": [{"name": c.name, "domain": c.domain, "cik": c.cik, "sources": sorted(set(c.sources)),
                            "verified": c.verified} for c in cands]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--universe", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="post-exposure"); a = ap.parse_args()
    rows = json.loads(pathlib.Path(a.universe).read_text())["companies"]
    out = pathlib.Path(a.out); done = json.loads(out.read_text())["rows"] if out.exists() else []
    seen = {d["typed"] for d in done}
    for row in rows:
        if row["typed"] in seen:
            continue
        r = CD.discover(row["typed"], use_cache=False)
        done.append(score(row, r))
        out.write_text(json.dumps({"rows": done}, indent=1))
        print(done[-1]["typed"], done[-1]["outcome"], done[-1]["position"], done[-1]["took_s"], flush=True)
        time.sleep(0.5)
    n = len(done); t = sorted(d["took_s"] for d in done)
    summ = {"label": a.label, "companies": n,
            "discovered": sum(d["discovered"] for d in done),
            "first_correct": sum(d["first_correct"] for d in done),
            "resolved_verified": sum(d["resolved_verified"] for d in done),
            "false_positive_first": sum(d["false_positive_first"] for d in done),
            "missed": [d["typed"] for d in done if not d["discovered"]],
            "ambiguous": sum(d["ambiguous"] for d in done),
            "incomplete_runs": sum(d["outcome"] == CD.INCOMPLETE for d in done),
            "runs_with_a_silent_source": sum(bool(d["silent_sources"]) for d in done),
            "p50_s": statistics.median(t), "p90_s": t[int(.9 * (n - 1))], "max_s": t[-1]}
    out.write_text(json.dumps({"summary": summ, "rows": done}, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
