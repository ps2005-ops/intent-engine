"""Verified identity for the 51 commercial positions.

Writes docs/engineering/commercial51/IDENTITY_REGISTRY.json (same row schema as
prospect-98, so the existing journey, scoring and catalog tooling apply).

Checked 2026-12-04:
  * SEC identity: sec.gov company_tickers_exchange.json (current listing) and
    data.sec.gov submissions for every public CIK (saved under
    reports/commercial51/identity/sec_submissions_<TICKER>.json);
  * corporate events since 2025-09: every 8-K with Item 2.01, or 1.01 with
    1.02/5.02/7.01, read (reports/commercial51/identity/material_8k_items.txt);
  * domain: fetched through the product's own safe_fetch
    (reports/commercial51/identity/domain_verification*.json);
  * private ownership: the acquirer's or company's own announcement first;
    a report that names no primary source is recorded UNCONFIRMED, never as
    an ownership change.

Position, batch, category and the as-listed name are the user's list and are
never edited. 51 positions = 51 companies; the 78 outreach addresses are not
companies and play no part here.
"""
from __future__ import annotations
import hashlib, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/engineering/commercial51"
ID = ROOT / "reports/commercial51/identity"
US = "United States"

CAT = {"A": "Security, IT and consulting", "B": "Finance and operations",
       "C": "Data and AI platforms", "D": "Supply chain and risk",
       "E": "Industrial equipment", "F": "Building products and metals",
       "G": "Food and consumer", "H": "Distribution and dealers",
       "I": "Trucking and logistics", "J": "Chemicals and materials"}


def S(state, effective="", counterparty="", summary="", evidence=()):
    return {"state": state, "effective": effective, "counterparty": counterparty,
            "summary": summary, "evidence": list(evidence)}


INDEP = S("INDEPENDENT", summary="no ownership change found in the 2026-12-04 sweep "
          "(absence of a finding, not proof that none exists)")
SEC = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={}"

# pos: (as_listed, batch, cat, target, legal, domain, ticker, cik, ownership, prior, notes, events)
R = [
 (1, "Illumio", 1, "A", "Illumio", "Illumio, Inc.", "illumio.com", "", "", INDEP, "regression75",
  "private; IPO talk only -- an S-1 claim from one aggregator is unconfirmed and conflicts with others", []),
 (2, "ReliaQuest", 1, "A", "ReliaQuest", "ReliaQuest, LLC", "reliaquest.com", "", "", INDEP, "prospect100#85",
  "private; last round Mar 2025 ($500M+ at $3.4B, EQT Growth lead)", []),
 (3, "Barracuda", 1, "A", "Barracuda Networks", "Barracuda Networks, Inc.", "barracuda.com", "", "",
  S("PE_OWNED", "2022", "KKR", "owned by KKR since 2022 (bought from Thoma Bravo)", []), "prospect100#81",
  "acquired Evo Security 2026-07-07 (identity/PAM for MSPs)",
  ["https://siliconangle.com/2026/07/07/barracuda-networks-acquires-access-management-startup-evo-security/"]),
 (4, "Rubrik", 1, "A", "Rubrik", "Rubrik, Inc.", "rubrik.com", "RBRK", "1943896", INDEP, "regression75",
  "rubrik.com refuses the product fetcher (403); SEC filings readable; FY ends Jan 31", []),
 (5, "Dragos", 1, "A", "Dragos", "Dragos, Inc.", "dragos.com", "", "",
  S("MAJORITY_OWNED_OPERATING", "2026-09", "Accenture plc",
    "Accenture took a majority stake (announced Jun 2026, $3.25B valuation); Dragos operates independently under CEO Robert M. Lee; completed NetRise and runZero acquisitions (Sep 2026)",
    ["https://www.securityweek.com/dragos-completes-netrise-and-runzero-acquisitions-following-accenture-deal/",
     "https://www.dragos.com/press-release/dragos-acquires-runzero-netrise"]), "regression75",
  "catalog lacks the Accenture majority status -- a stale-ownership gap", []),
 (6, "Okta", 1, "A", "Okta", "Okta, Inc.", "okta.com", "OKTA", "1660134", INDEP, "regression75", "FY ends Jan 31", []),
 (7, "OneTrust", 1, "A", "OneTrust", "OneTrust LLC", "onetrust.com", "", "",
  S("INDEPENDENT", summary="sale talks reported (The Information, Nov 2025); a $4.3B Thoma Bravo deal claimed by one site is UNCONFIRMED by any primary source; John Heyman CEO from 2026-02-09",
    evidence=["https://www.onetrust.com/news/onetrust-appoints-john-heyman-as-chief-executive-officer-to-drive-ai-ready-governance-platform-innovation"]),
  "regression75", "ownership UNCONFIRMED_CHANGE_REPORTED: do not state a sale", []),
 (8, "Ramp", 1, "B", "Ramp", "Ramp Business Corporation", "ramp.com", "", "", INDEP, "prospect100#64",
  "private; Oct 2026 round reported at $60B (Dragoneer lead) -- reported, basis unsettled", []),
 (9, "FactSet", 1, "B", "FactSet", "FactSet Research Systems Inc.", "factset.com", "FDS", "1013237", INDEP, "prospect100#36", "FY ends Aug 31", []),
 (10, "Workday", 1, "B", "Workday", "Workday, Inc.", "workday.com", "WDAY", "1327811", INDEP, "prospect100#58",
  "FY ends Jan 31; NOT in the curated catalog (prospect-100 ran it unregistered)", []),
 (11, "Brex", 1, "B", "Brex", "Brex Inc.", "brex.com", "", "",
  S("ACQUIRED_OPERATING", "2026-04-07", "Capital One Financial Corporation",
    "part of Capital One since 2026-04-07 (~$4.5B per Capital One 10-Q); Pedro Franceschi remains CEO",
    ["https://www.capitalone.com/about/newsroom/capital-one-completes-acquisition-of-brex/"]), "prospect100#65",
  "analyse the Brex business; Capital One's results are not Brex's", []),
 (12, "Deel", 1, "B", "Deel", "Deel, Inc.", "deel.com", "", "", INDEP, "prospect100#62",
  "private; IPO filing claims unconfirmed", []),
 (13, "ServiceTitan", 1, "B", "ServiceTitan", "ServiceTitan, Inc.", "servicetitan.com", "TTAN", "1638826", INDEP, "regression75", "FY ends Jan 31", []),
 (14, "Gong", 1, "C", "Gong", "Gong.io Inc.", "gong.io", "", "", INDEP, "regression75",
  "private; ARR > $500M (company, May 2026)", []),
 (15, "Fivetran", 1, "C", "Fivetran", "Fivetran, Inc.", "fivetran.com", "", "",
  S("MERGED_OPERATING", "2026-06-01", "dbt Labs",
    "all-stock merger with dbt Labs completed (announced 2025-10-13); George Fraser CEO, Tristan Handy president",
    ["https://www.fivetran.com/press/fivetran-dbt-labs-complete-merger-to-create-the-data-infrastructure-for-trusted-ai-agents"]),
  "regression75", "combined company; the catalog already routes 'dbt Labs' here", []),
 (16, "Ataccama", 1, "C", "Ataccama", "Ataccama Corporation", "ataccama.com", "", "", INDEP, "prospect100#4",
  "private (Bain Capital Tech Opportunities; Snowflake Ventures Dec 2025)", []),
 (17, "Alation", 1, "C", "Alation", "Alation, Inc.", "alation.com", "", "", INDEP, "regression75", "private", []),
 (18, "SnapLogic", 1, "C", "SnapLogic", "SnapLogic, Inc.", "snaplogic.com", "", "", INDEP, "regression75",
  "private; a 2025-11-01 Datasite transaction listing names no buyer (unresolved)", []),
 (19, "Dun & Bradstreet", 1, "D", "Dun & Bradstreet", "Dun & Bradstreet Holdings, Inc.", "dnb.com", "", "1799208",
  S("TAKEN_PRIVATE", "2025-08-26", "Clearlake Capital Group",
    "taken private by Clearlake; NYSE delisting 25-NSE 2025-08-26; Form 15-12G 2025-09-08",
    [SEC.format("1799208")]), "prospect100#50",
  "FORMER filer: filings to Feb 2025 are history, not current reporting", []),
 (20, "Benchmark Gensuite", 1, "D", "Benchmark Gensuite", "Benchmark Digital Partners LLC", "benchmarkgensuite.com", "", "",
  S("PE_BACKED", "2023", "Vista Equity Partners (minority growth investment)", "privately held; Vista minority investment", []),
  "prospect100#46", "", []),
 (21, "Columbus McKinnon", 2, "E", "Columbus McKinnon", "Columbus McKinnon Corporation", "cmco.com", "CMCO", "1005229", INDEP, "none",
  "columbusmckinnon.com now 301s to cmco.com, which refuses the fetcher (403); FY ends Mar 31",
  ["Kito Crosby acquisition completed 2026-02-03 (8-K 2026-02-04 Item 2.01)",
   "US power chain hoist and chain manufacturing operations sold to Star Hoist (agreement 2026-01-13; closed 8-K 2026-03-04)"]),
 (22, "Astec Industries", 2, "E", "Astec Industries", "Astec Industries, Inc.", "astecindustries.com", "ASTE", "792987", INDEP, "none", "",
  ["agreed 2026-11-12 to sell Roadtec and Carlson Paving Products to Komatsu America (8-K Item 1.01) -- signed, not closed"]),
 (23, "Lindsay Corporation", 2, "E", "Lindsay", "Lindsay Corporation", "lindsay.com", "LNN", "836157", INDEP, "none", "FY ends Aug 31",
  ["cooperation agreement with Vision One (activist) 2026-11-04 (8-K Item 1.01)"]),
 (24, "Hurco", 2, "E", "Hurco", "Hurco Companies, Inc.", "hurco.com", "HURC", "315374", INDEP, "none", "FY ends Oct 31", []),
 (25, "Mayville Engineering", 2, "E", "Mayville Engineering", "Mayville Engineering Company, Inc.", "mecinc.com", "MEC", "1766368", INDEP, "none", "",
  ["underwritten offering of 4,348,000 shares (8-K 2026-05-21)", "8-K Item 2.01 2025-07-01 (acquisition)"]),
 (26, "Twin Disc", 2, "E", "Twin Disc", "Twin Disc, Incorporated", "twindisc.com", "TWIN", "100378", INDEP, "none", "FY ends Jun 30", []),
 (27, "Helios Technologies", 2, "E", "Helios Technologies", "Helios Technologies, Inc.", "heliostechnologies.com", "HLIO", "1024795", INDEP, "none", "", []),
 (28, "Standex International", 2, "E", "Standex", "Standex International Corporation", "standex.com", "SXI", "310354", INDEP, "none", "FY ends Jun 30",
  ["bought the remaining 9.90% minority interest in Narayan (8-K 2026-07-02)"]),
 (29, "Quanex", 2, "F", "Quanex", "Quanex Building Products Corporation", "quanex.com", "NX", "1423221", INDEP, "none", "FY ends Oct 31; FY2026 10-K not yet filed on 2026-12-04", []),
 (30, "Gibraltar Industries", 2, "F", "Gibraltar Industries", "Gibraltar Industries, Inc.", "gibraltar1.com", "ROCK", "912562", INDEP, "none", "",
  ["acquisition completed 2026-02-02 under the 2025-11-16 securities purchase agreement (8-K Item 2.01)",
   "agreed 2026-10-14 to sell The D.S. Brown Company to GCP Applied Technologies / Saint-Gobain (8-K Item 1.01) -- signed"]),
 (31, "Insteel Industries", 2, "F", "Insteel Industries", "Insteel Industries Inc.", "insteel.com", "IIIN", "764401", INDEP, "none", "FY ends ~Oct 3", []),
 (32, "LSI Industries", 2, "F", "LSI Industries", "LSI Industries Inc.", "lsicorp.com", "LYTS", "763532", INDEP, "none", "FY ends Jun 30",
  ["acquired SRR Holdings (Royston) -- merger agreement 2026-02-20, closed 2026-03-24 (8-K Item 2.01)"]),
 (33, "JELD-WEN", 2, "F", "JELD-WEN", "JELD-WEN Holding, Inc.", "jeld-wen.com", "JELD", "1674335", INDEP, "none", "",
  ["debt exchange closed 2026-11-20: 2027 notes exchanged for first-lien notes due 2031 (8-K); management had cited going-concern risk if not completed"]),
 (34, "J&J Snack Foods", 2, "G", "J&J Snack Foods", "J&J Snack Foods Corp.", "jjsnack.com", "JJSF", "785956", INDEP, "none", "FY ends late Sep; FY2026 10-K filed 2026-11-25", []),
 (35, "John B. Sanfilippo & Son", 2, "G", "John B. Sanfilippo & Son", "John B. Sanfilippo & Son, Inc.", "jbssinc.com", "JBSS", "880117", INDEP, "none", "FY ends late Jun", []),
 (36, "Utz Brands", 2, "G", "Utz Brands", "Utz Brands, Inc.", "utzbrands.com", "", "1739566",
  S("ACQUIRED_OPERATING", "2026-11-20", "Intersnack Group GmbH & Co. KG",
    "acquired for $14.25 per Class A share in cash (merger agreement 2026-07-20); NYSE delisting 25-NSE 2026-11-20; Form 15-12G 2026-11-30; now an indirect wholly-owned subsidiary of Intersnack",
    ["https://www.sec.gov/Archives/edgar/data/1739566/000119312526470261/d165801d8k.htm"]), "none",
  "FORMER filer since 2026-11-30: the last 10-Q (2026-09-27) is the final public financial record; consumer site utzsnacks.com", []),
 (37, "Vita Coco", 2, "G", "Vita Coco", "The Vita Coco Company, Inc.", "vitacoco.com", "COCO", "1482981", INDEP, "none",
  "thevitacococompany.com refuses the fetcher (403); vitacoco.com readable",
  ["merger with Copra closed 2026-07-22 with stock consideration (8-K Items 1.01/2.01/3.02)"]),
 (38, "Lifeway Foods", 2, "G", "Lifeway Foods", "Lifeway Foods, Inc.", "lifewaykefir.com", "LWAY", "814586", INDEP, "none",
  "lifewayfoods.com redirects to lifewaykefir.com",
  ["cooperation agreement with Danone North America 2025-09-30; rights plan amended 2025-10-29 (Danone is a major holder)"]),
 (39, "DXP Enterprises", 2, "H", "DXP Enterprises", "DXP Enterprises, Inc.", "dxpe.com", "DXPE", "1020710", INDEP, "none", "", []),
 (40, "Global Industrial", 2, "H", "Global Industrial", "Global Industrial Company", "globalindustrial.com", "GIC", "945114", INDEP, "none",
  "globalindustrial.com refuses the fetcher (403); SEC filings readable", []),
 (41, "Transcat", 2, "H", "Transcat", "Transcat, Inc.", "transcat.com", "TRNS", "99302", INDEP, "none", "FY ends late Mar",
  ["CEO transition 2026-03-06 (8-K Item 5.02)", "acquisition 8-K Item 2.01 2025-08-05"]),
 (42, "Titan Machinery", 2, "H", "Titan Machinery", "Titan Machinery Inc.", "titanmachinery.com", "TITN", "1409171", INDEP, "none", "FY ends Jan 31", []),
 (43, "Rush Enterprises", 2, "H", "Rush Enterprises", "Rush Enterprises, Inc.", "rushenterprises.com", "RUSHA", "1012019", INDEP, "none",
  "two share classes RUSHA/RUSHB, one CIK", []),
 (44, "Heartland Express", 2, "I", "Heartland Express", "Heartland Express, Inc.", "heartlandexpress.com", "HTLD", "799233", INDEP, "none", "", []),
 (45, "Marten Transport", 2, "I", "Marten Transport", "Marten Transport, Ltd.", "marten.com", "MRTN", "799167", INDEP, "none", "", []),
 (46, "Covenant Logistics", 2, "I", "Covenant Logistics", "Covenant Logistics Group, Inc.", "covenantlogistics.com", "CVLG", "928658", INDEP, "none", "", []),
 (47, "Hawkins", 2, "J", "Hawkins", "Hawkins, Inc.", "hawkinsinc.com", "HWKN", "46250", INDEP, "none", "FY ends late Mar", []),
 (48, "Core Molding Technologies", 2, "J", "Core Molding Technologies", "Core Molding Technologies, Inc.", "coremt.com", "CMT", "1026655", INDEP, "none", "", []),
 (49, "Myers Industries", 2, "J", "Myers Industries", "Myers Industries, Inc.", "myersindustries.com", "MYE", "69488", INDEP, "none", "",
  ["sold Myers Tire Supply to TAPS Holdings 2026-08-31 (8-K Item 1.01): the Distribution segment's main business left"]),
 (50, "UFP Technologies", 2, "J", "UFP Technologies", "UFP Technologies, Inc.", "ufpt.com", "UFPT", "914156", INDEP, "none", "", []),
 (51, "American Vanguard", 2, "J", "American Vanguard", "American Vanguard Corporation", "american-vanguard.com", "AVD", "5981", INDEP, "none",
  "operating subsidiary AMVAC Chemical Corporation (amvac.com)",
  ["first-lien term loan led by Centerbridge Partners 2026-03-13 (8-K Items 1.01/1.02/2.03)"]),
]

#: hq_country left EMPTY where sources conflict (a wrong country renders a falsehood).
HQ = {16: ""}

COLLISIONS = {
    "Ramp": ["generic word 'ramp' (ramp-up, ramp metering); Ramp Network (crypto on-ramp) is a different company"],
    "Gong": ["generic word 'gong'"], "Deel": ["'deel' is Dutch for 'part'"],
    "Hawkins": ["Hawkins Cookers (India), Hawkins Delafield & Wood (law firm) are different companies"],
    "Lindsay": ["Lindsay is a common surname and place name"],
    "Covenant Logistics": ["Covenant Health, Covenant Physician Partners are unrelated"],
    "Global Industrial": ["generic phrase; Global Industries Ltd (offshore construction, acquired 2011) is unrelated"],
    "Standex": [], "Quanex": ["Quanex Corporation (pre-2008 parent, steel) is the predecessor, not this company"],
    "Helios Technologies": ["Helios (many unrelated firms)"], "Twin Disc": [],
    "Myers Industries": ["Myers Tire Supply now belongs to TAPS Holdings"],
    "Barracuda Networks": ["barracuda (fish)"], "Dragos": ["Dragoș (Romanian given name)"],
}


def main():
    dv = {}
    for f in ("domain_verification.json", "domain_verification_2.json"):
        for r in json.loads((ID / f).read_text()):
            dv.setdefault(r["prospect_id"], []).append(
                {k: r.get(k) for k in ("candidate_domain", "final_host", "safe_fetch_status",
                                        "safe_fetch_failure", "title")})
    scan = json.loads((ID / "sec_scan_20261204.json").read_text())
    rows = []
    for (pos, listed, batch, cat, target, legal, dom, tk, cik, own, prior, notes, events) in R:
        probes = dv.get(pos, [])
        ok = any(p["safe_fetch_status"] == 200 and (p["candidate_domain"] or "").removeprefix("www.") == dom for p in probes)
        listing = None
        if tk:
            s = scan[tk]
            listing = {"ticker": tk, "cik": cik, "exchange": "NYSE" if tk in {
                "RBRK", "FDS", "SXI", "GIC", "HLIO", "MYE", "LNN", "NX", "CVLG", "IIIN", "MEC", "CMT", "JELD", "AVD"} else "Nasdaq",
                "sec_name": s["name"], "sic": s["sic"], "fiscal_year_end": s["fye"], "last_annual_report": s["last10k"]}
        former = {"cik": cik, "until": own["effective"]} if (cik and not tk) else None
        rows.append({
            "position": pos, "batch": batch, "category": cat, "category_name": CAT[cat],
            "name_as_listed": listed, "split": "COMMERCIAL", "analysis_target": target,
            "legal_name": legal, "primary_domain": dom, "hq_country": HQ.get(pos, US),
            "public_listing": listing, "former_sec_filer": former, "ownership": own,
            "corporate_events_2025_09_on": events, "prior_exposure": prior,
            "aliases": sorted({a for a in (target.lower(), listed.lower(), legal.lower(),
                                           (tk or "").lower()) if a} - {""}),
            "collision_risks": COLLISIONS.get(target, []), "notes": notes,
            "site_access": "readable by safe_fetch" if ok else "REFUSES the product fetcher (403/redirect) -- recorded, not bypassed",
            "domain_probes": probes,
            "identity_status": ("VERIFIED_WITH_CHANGE" if own["state"] not in ("INDEPENDENT",) or events
                                else "VERIFIED"),
            "identity_confidence": "HIGH" if (tk or ok) else "MEDIUM",
            "last_verified": "2026-12-04"})
    assert len(rows) == 51 and [r["position"] for r in rows] == list(range(1, 52))
    doc = {"program": "commercial51", "generated_by": "scripts/commercial51/identity_registry.py",
           "rules": __doc__, "companies": rows}
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "IDENTITY_REGISTRY.json"
    p.write_text(json.dumps(doc, indent=1))
    (OUT / "IDENTITY_REGISTRY.sha256").write_text(hashlib.sha256(p.read_bytes()).hexdigest() + "  IDENTITY_REGISTRY.json\n")
    from collections import Counter
    print(Counter(r["identity_status"] for r in rows), Counter(r["site_access"][:8] for r in rows),
          Counter(r["ownership"]["state"] for r in rows))


if __name__ == "__main__":
    main()
