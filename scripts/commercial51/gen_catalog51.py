"""Generate src/intent_engine/company_ingestion/catalog_commercial51.py from the
verified commercial-51 IDENTITY_REGISTRY.json and attested source discovery.

Only companies with NO existing catalog row get one (the 31 of Batch 2 and
Workday); a Batch 1 row already in `CATALOG` is never duplicated. Identity and
the company's own publishing surface only, never analysis. Open-world discovery
is measured separately, on the baseline tree, without these rows.

  PYTHONPATH=src python scripts/commercial51/gen_catalog51.py
"""
from __future__ import annotations
import json, pathlib, pprint, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prospect100"))
from gen_catalog import _keep, _KIND, _AUTH  # noqa: E402

OUT = ROOT / "src/intent_engine/company_ingestion/catalog_commercial51.py"
#: Already resolved by the validation manifest (company_id "workday"); a catalog
#: row would shadow it and break name entry, so it gets none.
SKIP = {10}
#: Measured on 2026-12-04, not guessed: why a readable host yielded no attested source.
SITE_NOTES = {22: ("astecindustries.com links only localized (/br/) about and news pages from its "
                   "homepage; English pages are discovered at run time and its SEC filings are "
                   "the primary source"),
              33: ("www.jeld-wen.com answers 200 but its homepage exposes no navigable "
                   "links to the source finder (script-rendered navigation); its SEC "
                   "filings are the primary source")}
import re as _re
_LOCALE = _re.compile(r"^https?://[^/]+/(?:de|fr|es|it|ja|jp|ko|kr|zh|cn|pt|nl|sv|se|da|dk|fi|pl|ru|tr|cs|"
                      r"hu|ro|he|ar|el|th|vi|br|mx)(?:[-_][a-z]{2})?(?:/|$)", _re.I)
CORP = {"ACQUIRED_OPERATING", "TAKEN_PRIVATE", "MAJORITY_OWNED_OPERATING", "MERGED_OPERATING"}


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main():
    reg = json.loads((ROOT / "docs/engineering/commercial51/IDENTITY_REGISTRY.json").read_text())["companies"]
    found = {r["prospect_id"]: r for r in json.loads(
        (ROOT / "reports/commercial51/identity/source_discovery.json").read_text())}
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from intent_engine.company_ingestion.catalog_commercial51 import COMMERCIAL51_CATALOG as _OWN
    except Exception:                                        # noqa: BLE001
        _OWN = ()
    from intent_engine.company_ingestion.catalog import CATALOG_REGISTRY
    own_ids = {r["entity_id"] for r in _OWN}
    existing = {p.entity_id for p in CATALOG_REGISTRY} - own_ids
    existing_domains = {str(p.primary_domain).removeprefix("www.") for p in CATALOG_REGISTRY
                        if p.entity_id not in own_ids}
    blocks = []
    for c in reg:
        if c["position"] in SKIP or c["primary_domain"] in existing_domains:
            continue                                   # already curated (Batch 1)
        p, eid = c["position"], _slug(c["analysis_target"])
        assert eid not in existing, (p, eid)
        st = c["ownership"]
        notes = "; ".join(x for x in [c["notes"]] + c["collision_risks"] + c["corporate_events_2025_09_on"] if x)
        L = ["    {", f'        "entity_id": {eid!r},', f'        "legal_name": {c["legal_name"]!r},',
             f'        "common_name": {c["analysis_target"]!r},', f'        "country": {c["hq_country"]!r},',
             f'        "primary_domain": {c["primary_domain"]!r},', f'        "aliases": {tuple(c["aliases"])!r},',
             f'        "commercial51_position": {p!r},']
        if c.get("public_listing"):
            pl = c["public_listing"]
            L += [f'        "listings": (({pl["exchange"]!r}, {pl["ticker"]!r}),),',
                  f'        "sec_cik": {pl["cik"]!r},',
                  '        "sec_relationship": "US domestic filer: Form 10-K annual, 10-Q quarterly.",']
        if c["site_access"] != "readable by safe_fetch":
            L.append(f'        "retrieval_note": {c["site_access"]!r},')
        elif p in SITE_NOTES:
            L.append(f'        "retrieval_note": {SITE_NOTES[p]!r},')
        if notes:
            L.append(f'        "ambiguity_notes": {notes!r},')
        if st["state"] in CORP:
            status = {"state": st["state"], "effective": st["effective"], "counterparty": st["counterparty"],
                      "summary": st["summary"], "evidence": tuple(st["evidence"])}
            body = pprint.pformat(status, width=70, sort_dicts=False).replace("\n", "\n        ")
            L.append(f'        "corporate_status": {body},')
        # ENGLISH PAGES ONLY. MEASURED c2 (2026-12-04): Astec's homepage links
        # its /br/ (Portuguese) about and news pages first, and the readiness
        # gate rightly sets non-English text aside -- the slots were spent for
        # nothing. Same explicit locale list as the source selector.
        srcs = [s for s in (found.get(p) or {}).get("accepted", []) if _keep(s)
                and not _LOCALE.search(s["url"])]
        if srcs:
            L.append('        "sources": (')
            for s in srcs:
                L.append(f'            ({s["url"]!r}, {_KIND[s["kind"]]}, {s["label"]!r}, {_AUTH[s["kind"]]}),')
            L.append("        ),")
        L.append("    },")
        blocks.append("\n".join(L))
    header = '''"""Catalog rows for the commercial-51 universe (2026-12-04). GENERATED -- edit
docs/engineering/commercial51/IDENTITY_REGISTRY.json (scripts/commercial51/identity_registry.py)
and re-run scripts/commercial51/gen_catalog51.py.

Same contract as `catalog.CATALOG`: identity and the company's own publishing
surface only, never analysis. Rows exist only for companies the catalog did not
already carry. Every source URL came from a link on the company's own homepage
and answered 200 through `safe_fetch` on 2026-12-04. A former SEC filer (Utz
Brands, deregistered 2026-11-30) carries no `sec_cik`.
"""
from __future__ import annotations

_CORPORATE = "corporate"
_SEGMENT = "segment"
_CUSTOMERS = "customers"
_NEWSROOM = "newsroom"
_PRICING = "pricing"
_P = "official_primary"
_S = "official_secondary"

COMMERCIAL51_CATALOG_VERSION = "commercial51.v1"

COMMERCIAL51_CATALOG = (
'''
    OUT.write_text(header + "\n".join(blocks) + "\n)\n")
    print(f"wrote {len(blocks)} rows to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
