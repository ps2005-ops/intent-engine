"""Previous-universe regression on the final candidate, compared company by
company with the program's own earlier record (journey-level fields, the same
fields the earlier regression recorded).

  python3 scripts/prospect98/compare_regression.py NEW_GLOB OLD_SOURCE OUT.json
OLD_SOURCE: a regression75_r*.json record, or a glob of earlier state.json files.
"""
import glob, json, sys, collections

RANK = {"DECISION_GRADE_READING": 3, "DEFENSIBLE_ABSTENTION": 2,
        "INSUFFICIENT_EVIDENCE_HANDLED_CORRECTLY": 2, "RETRIEVAL_LIMITATION_HANDLED_CORRECTLY": 2}
HIST = {"A": 3, "B": 2, "C": 1}


def rows_from_states(pattern):
    out = {}
    for f in glob.glob(pattern):
        for r in json.load(open(f))["rows"].values():
            if r.get("final_class"):
                out[r["company"]] = {"final_class": r["final_class"], "history_level": r.get("history_level"),
                                     "independent_origins": (r.get("discovery") or {}).get("independent_origins"),
                                     "core_s": r.get("core_s"), "defects": [d["kind"] + ":" + d["detail"][:60] for d in r.get("defects") or []]}
    return out


def main():
    new = rows_from_states(sys.argv[1])
    src = sys.argv[2]
    if src.endswith(".json") and "regression75" in src:
        old = {c["company"]: c for c in json.load(open(src))["companies"]}
    else:
        old = rows_from_states(src)
    table, C = [], collections.Counter()
    for name in sorted(set(old) | set(new)):
        o, n = old.get(name), new.get(name)
        if not n:
            C["missing_in_new"] += 1; table.append({"company": name, "status": "NOT_RUN"}); continue
        if not o:
            C["new_only"] += 1; continue
        d = {"class": RANK.get(n["final_class"], 0) - RANK.get(o["final_class"], 0),
             "history": HIST.get(n.get("history_level"), 0) - HIST.get(o.get("history_level"), 0),
             "origins": (n.get("independent_origins") or 0) - (o.get("independent_origins") or 0)}
        worse = [k for k, v in d.items() if v < 0] + (["product_defect"] if n["defects"] and not o.get("defects") else [])
        better = [k for k, v in d.items() if v > 0]
        status = "REGRESSED" if worse else "IMPROVED" if better else "UNCHANGED"
        C[status] += 1
        table.append({"company": name, "status": status, "old": o, "new": n, "delta": d, "worse": worse})
    summ = {"compared": sum(C[k] for k in ("REGRESSED", "IMPROVED", "UNCHANGED")), **C,
            "new_decision_grade": sum(1 for r in new.values() if r["final_class"] == "DECISION_GRADE_READING"),
            "old_decision_grade": sum(1 for r in old.values() if r.get("final_class") == "DECISION_GRADE_READING"),
            "new_core_max": max((r["core_s"] or 0) for r in new.values()) if new else None}
    json.dump({"summary": summ, "companies": table}, open(sys.argv[3], "w"), indent=1, default=str)
    print(json.dumps(summ))
    for r in table:
        if r["status"] == "REGRESSED": print("  REGRESSED", r["company"], r["worse"], r["old"].get("final_class"), "->", r["new"]["final_class"])


if __name__ == "__main__":
    main()
