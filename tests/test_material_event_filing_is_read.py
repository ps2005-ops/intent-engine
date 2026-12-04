"""A recent material 8-K is read, not ranked out by the periodic reports.

MEASURED 2026-12-04 (commercial-51 baseline): 30 8-Ks were proposed across 51
runs and 27 were rejected at source selection, because every SEC filing shared
one two-slot "investor" bucket that the 10-K and 10-Q always won. Astec's run
therefore never read that it had agreed, a week after its last 10-Q, to sell
Roadtec and Carlson Paving to Komatsu.
"""
import datetime
import json

from intent_engine.company_ingestion import edgar as E
from intent_engine.webapp.app import WebApp

CIK = "792987"


def _filing(form, n, *, material=False, items=()):
    url = f"https://www.sec.gov/Archives/edgar/data/{CIK}/{n}/doc.htm"
    return {"candidate_id": f"f-{form}-{n}", "url": url,
            "discovery_method": "external_proposed",
            "source_type": "external_approved",
            "source_class": "investor_material", "same_domain": False,
            "why_relevant": f"official {form} filing from SEC EDGAR",
            "title": f"SEC {form}", "form": form,
            "material_event": material, "event_items": list(items)}


def _page(kind, n):
    return {"candidate_id": f"p-{kind}-{n}", "url": f"https://astec.example/{kind}/{n}",
            "discovery_method": "homepage_link", "source_type": kind,
            "source_class": "company_owned", "same_domain": True,
            "why_relevant": "linked from the homepage", "title": kind}


def _independent(n):
    return {"candidate_id": f"i-{n}", "url": f"https://press{n}.example/astec-{n}",
            "discovery_method": "independent_search", "source_type": "article",
            "source_class": "independent_reporting", "same_domain": False,
            "why_relevant": "names the company", "title": "article",
            "relevance": "DIRECTLY_RELEVANT"}


# A saturated pool, as in production (~49 candidates for 14 slots), so the
# leftover fill cannot hand the 8-K a slot by default.
POOL = ([_filing("10-K", 1), _filing("10-Q", 2),
         _filing("8-K", 3, material=True, items=("1.01",)), _filing("DEF 14A", 4)]
        + [_page("product", i) for i in range(10)] + [_page("about", i) for i in range(3)]
        + [_page("customers", i) for i in range(4)] + [_page("blog", i) for i in range(4)]
        + [_page("pricing", i) for i in range(2)] + [_page("careers", i) for i in range(2)]
        + [_independent(i) for i in range(8)])


def test_the_material_8k_is_selected_beside_both_periodic_reports():
    chosen = set(WebApp._recommended_candidate_ids(POOL, subject_cik=CIK))
    assert {"f-10-K-1", "f-10-Q-2", "f-8-K-3"} <= chosen


def test_a_routine_8k_gains_nothing():
    pool = [dict(c, material_event=False) for c in POOL]
    chosen = set(WebApp._recommended_candidate_ids(pool, subject_cik=CIK))
    # the control: without the flag the two periodic reports take the bucket
    assert {"f-10-K-1", "f-10-Q-2"} <= chosen and "f-8-K-3" not in chosen


def _submissions(today):
    d = lambda n: (today - datetime.timedelta(days=n)).isoformat()  # noqa: E731
    return {"filings": {"recent": {
        "form": ["8-K", "10-Q", "8-K", "8-K", "10-K"],
        "accessionNumber": ["0001-26-000005", "0001-26-000004", "0001-26-000003",
                            "0001-25-000002", "0001-26-000001"],
        "primaryDocument": ["a.htm", "q.htm", "b.htm", "c.htm", "k.htm"],
        "filingDate": [d(5), d(20), d(30), d(400), d(280)],
        "items": ["2.02,9.01", "", "1.01,7.01,9.01", "2.01,9.01", ""]}}}


def test_edgar_marks_only_recent_commitment_items_as_material(monkeypatch):
    today = datetime.date.today()
    sub = json.dumps(_submissions(today)).encode()

    def fetch(url, **_kw):
        if "submissions" in url:
            return sub
        raise OSError("no index in this test")

    monkeypatch.setattr(E, "_fetch_bytes", fetch)
    out = E.filing_candidates({"cik": CIK, "cik10": CIK.zfill(10)}, limit=5)
    by_doc = {c["url"].rsplit("/", 1)[1]: c for c in out}
    assert by_doc["b.htm"]["material_event"] is True          # 1.01, 30 days old
    assert by_doc["b.htm"]["event_items"] == ["1.01"]
    assert by_doc["a.htm"]["material_event"] is False         # earnings release
    if "c.htm" in by_doc:
        assert by_doc["c.htm"]["material_event"] is False     # 2.01 but 400 days old
    # the material 8-K leads the current-report family over the newer earnings 8-K
    eights = [c["url"].rsplit("/", 1)[1] for c in out if c["form"] == "8-K"]
    assert eights[0] == "b.htm"


def test_the_event_slot_does_not_cost_an_independent_account():
    with_event = set(WebApp._recommended_candidate_ids(POOL, subject_cik=CIK))
    without = set(WebApp._recommended_candidate_ids(
        [dict(c, material_event=False) for c in POOL], subject_cik=CIK))
    independent = lambda s: {c for c in s if c.startswith("i-")}  # noqa: E731
    assert independent(with_event) == independent(without)
    assert len({c for c in with_event if c.startswith("p-customers")}) == \
        len({c for c in without if c.startswith("p-customers")}) - 1


def test_a_deal_outranks_a_newer_officer_change(monkeypatch):
    today = datetime.date.today()
    d = lambda n: (today - datetime.timedelta(days=n)).isoformat()  # noqa: E731
    sub = json.dumps({"filings": {"recent": {
        "form": ["8-K", "8-K", "10-Q", "10-K"],
        "accessionNumber": ["0001-26-000009", "0001-26-000008", "0001-26-000007", "0001-26-000006"],
        "primaryDocument": ["officer.htm", "sale.htm", "q.htm", "k.htm"],
        "filingDate": [d(10), d(60), d(30), d(200)],
        "items": ["5.02,9.01", "1.01,7.01,9.01", "", ""]}}}).encode()
    monkeypatch.setattr(E, "_fetch_bytes", lambda url, **_k: sub if "submissions" in url
                        else (_ for _ in ()).throw(OSError("no index")))
    out = E.filing_candidates({"cik": CIK, "cik10": CIK.zfill(10)}, limit=4)
    eights = [c["url"].rsplit("/", 1)[1] for c in out if c["form"] == "8-K"]
    assert eights[0] == "sale.htm"
