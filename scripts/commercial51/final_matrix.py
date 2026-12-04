"""The individual 51-company scorecard and executive readiness records for one scored round.

Reads only artifacts the round produced (qualification, strengthened view, private
history standard, journey state with captured surfaces) plus the verified identity
registry. Nothing is scored here: grades come from scripts/prospect100/qualify100.py
(original rubric, unchanged) and scripts/prospect98/strengthened98.py.

  python3 scripts/commercial51/final_matrix.py ROUND
writes docs/engineering/commercial51/FINAL_51_MATRIX_<ROUND>.{json,md} and
docs/engineering/commercial51/EXECUTIVE_READINESS_<ROUND>.json
"""
from __future__ import annotations
import collections, glob, json, pathlib, re, statistics, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
D = ROOT / "docs/engineering/commercial51"
G = {"PASS": "P", "BOUNDED": "b", "FAIL": "F", "NOT_MEASURED": "-", None: "-", "N/A": "n"}
DIMS = ("search", "identity", "coverage", "independence", "economics", "strategy",
        "presentation", "history", "visual", "performance")


def _load(p, default=None):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except Exception:                                        # noqa: BLE001
        return default


def _rows(rnd):
    out = {}
    for f in glob.glob(str(ROOT / f"reports/commercial51/{rnd}/s*/state.json")):
        for r in (_load(f, {}) or {}).get("rows", {}).values():
            out[r["n"]] = r
    return out


#: FROZEN 2026-12-04 before scoring c3: the class templates measured on the
#: baseline. A question matching one is not company-specific, whatever else passes.
TEMPLATES = (r"what to charge, and for what, without losing more",
             r"fixed cost is committed in large increments",
             r"the company has built, certified, or disclosed something it would only have",
             r"No option is safe to commit to yet",
             r"No strategic reading of .* cleared the evidence bar",
             r"how much capacity to commit, and when",
             r"how supply is secured, and at what cost",
             r"where the next increment of capital goes")
COMMERCIAL_READINESS = ("READY = existing commercial view C fully qualified AND a "
                        "DECISION_GRADE_READING AND the strategic question is not a class "
                        "template (TEMPLATES). Frozen before c3 was scored.")


def _templated(q: str) -> bool:
    return any(re.search(p, q or "") for p in TEMPLATES)


def _question(brief: str) -> str:
    m = re.search(r"The decision in front of management is (.*?\?)", brief or "") or \
        re.search(r"That is what puts (.*?) in front of management", brief or "")
    if m:
        return m.group(1)
    i = (brief or "").find("The answer")
    return (brief[i + 11:i + 260] if i >= 0 else "").strip()


def main(rnd: str) -> None:
    reg = {c["position"]: c for c in _load(D / "IDENTITY_REGISTRY.json")["companies"]}
    qual = {t["prospect_id"]: t for t in _load(D / f"qualification_{rnd}.json")["companies"]}
    strong = _load(D / f"strengthened_{rnd}.json", {}) or {}
    srows = {r.get("prospect_id"): r for r in (strong.get("companies") or strong.get("rows") or [])}
    hist = _load(D / f"history_expanded_{rnd}.json", {}) or {}
    hrows = {r.get("prospect_id") or r.get("n"): r for r in (hist.get("companies") or hist.get("rows") or [])}
    state = _rows(rnd)
    table, ready = [], []
    for pos in sorted(reg):
        c, q, s, st = reg[pos], qual.get(pos, {}), srows.get(pos, {}), state.get(pos, {})
        g = q.get("grades", {})
        brief = (st.get("decision_text") or {}).get("brief", "")
        question = _question(brief)
        commitment = "8-K" in brief and "filed a current report" in brief
        h = hrows.get(pos, {})
        row = {
            "position": pos, "company": c["name_as_listed"], "batch": c["batch"], "category": c["category_name"],
            "identity_status": c["identity_status"], "ownership": c["ownership"]["state"],
            **{d: g.get(d) for d in DIMS},
            "history_private_standard": h.get("grade") or h.get("status") or h.get("level"),
            "score_original": q.get("score"), "verdict": q.get("verdict"), "class": q.get("class"),
            "strengthened_B": bool(s.get("B_fully_qualified")),
            "commercial_C": bool(s.get("C_fully_qualified")),
            "decision_grade": q.get("class") == "DECISION_GRADE_READING",
            "question_from_filed_commitment": commitment,
            "question_is_class_template": _templated(question),
            "decision_question": question[:400],
            "core_s": q.get("core_s"), "run_id": st.get("run_id"),
            "demo_route": f"/runs/{st.get('run_id')}/brief" if st.get("run_id") else "",
            "limitations": q.get("blocker", ""),
        }
        table.append(row)
        ready.append({
            "company": c["name_as_listed"], "verified_identity": {
                "legal_name": c["legal_name"], "domain": c["primary_domain"],
                "listing": c.get("public_listing"), "ownership": c["ownership"],
                "events": c["corporate_events_2025_09_on"]},
            "relevant_executive_functions": ["CEO", "CFO"] + (
                ["COO / operations", "supply chain"] if c["batch"] == 2 else ["CTO / product"]),
            "strongest_strategic_question": question[:400],
            "question_basis": "filed resource commitment (Form 8-K)" if commitment else
                              "business-model reading of the public record (class-level; not company-specific enough)",
            "key_uncertainty": q.get("blocker", ""),
            "commercial_readiness": ("READY" if row["commercial_C"] and row["decision_grade"]
                                     and not row["question_is_class_template"]
                                     else "REVIEW_BEFORE_OUTREACH"),
            "demo_route": row["demo_route"], "round": rnd})
    scores = [r["score_original"] for r in table if r["score_original"] is not None]
    by = lambda key: {k: round(statistics.mean(v), 3) for k, v in  # noqa: E731
                      collections.defaultdict(list, {kk: [r["score_original"] for r in table if r[key] == kk]
                                                     for kk in {r[key] for r in table}}).items() if v}
    summary = {
        "round": rnd, "companies": len(table), "complete_journeys": len(state),
        "original_10_of_10": sum(1 for s in scores if s == 10.0),
        "strengthened_B": sum(r["strengthened_B"] for r in table),
        "commercial_C": sum(r["commercial_C"] for r in table),
        "decision_grade": sum(r["decision_grade"] for r in table),
        "evidence_limited": sum(1 for r in table if r["verdict"] == "FUNCTIONAL_EVIDENCE_LIMITED"),
        "question_from_filed_commitment": sum(r["question_from_filed_commitment"] for r in table),
        "question_is_class_template": sum(r["question_is_class_template"] for r in table),
        "commercially_ready_frozen_criterion": sum(1 for x in ready if x["commercial_readiness"] == "READY"),
        "commercial_readiness_criterion": COMMERCIAL_READINESS,
        "mean": round(statistics.mean(scores), 3), "median": statistics.median(scores),
        "min": min(scores), "max": max(scores),
        "pass_counts": {d: sum(1 for r in table if r[d] == "PASS") for d in DIMS},
        "by_batch": by("batch"), "by_category": by("category"),
    }
    (D / f"FINAL_51_MATRIX_{rnd}.json").write_text(json.dumps({"summary": summary, "companies": table}, indent=1))
    (D / f"EXECUTIVE_READINESS_{rnd}.json").write_text(json.dumps(ready, indent=1))
    md = [f"# Commercial-51 scorecard, round {rnd}", "",
          "P pass, b bounded, F fail. Original rubric = `qualify100.grade`, imported unchanged.", "",
          "```", json.dumps(summary, indent=1), "```", "",
          "| # | Company | B | Cat | " + " | ".join(d[:5] for d in DIMS) + " | Score | B | C | 8-K Q | Limitation |",
          "|" + "---|" * (len(DIMS) + 9)]
    for r in table:
        md.append(f"| {r['position']} | {r['company']} | {r['batch']} | {r['category'][:12]} | "
                  + " | ".join(G.get(r[d], "?") for d in DIMS)
                  + f" | {r['score_original']} | {'Y' if r['strengthened_B'] else ''} | "
                  f"{'Y' if r['commercial_C'] else ''} | {'Y' if r['question_from_filed_commitment'] else ''} | "
                  f"{r['limitations'][:90]} |")
    (D / f"FINAL_51_MATRIX_{rnd}.md").write_text("\n".join(md) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
