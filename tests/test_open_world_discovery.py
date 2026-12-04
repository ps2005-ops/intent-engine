"""Open-world discovery: unfamiliar companies found without registration.

Regression families from the supplemental unseen evaluation (2026-11-28):
"Hex" offered Hexcel; a delisted filer (Thoughtworks) was unsearchable; six
private names returned nothing. These tests use SYNTHETIC companies that
reproduce each family, so they prove the mechanism, not eight catalog rows.
"""
import json

import pytest

from intent_engine.company_ingestion import admitted as CA
from intent_engine.company_ingestion import discover as CD
from intent_engine.company_ingestion import suggest as SG


def _page(title, body="", ok=True, status=200, final=None, site_name=""):
    og = (f'<meta property="og:site_name" content="{site_name}">'
          if site_name else "")
    html = (f"<html><head><title>{title}</title>{og}</head><body>"
            + body + "x" * 3000 + "</body></html>")
    return {"ok": ok, "status": status, "failure": None if ok else "http_status",
            "body": html if ok else "", "final_url": final}


class World:
    """A fake internet: EDGAR, Wikidata, GLEIF and homepages."""

    def __init__(self, *, edgar=(), subs=None, wikidata=(), wd_entities=None,
                 gleif=(), pages=None, silent=()):
        self.edgar, self.subs = list(edgar), subs or {}
        self.wikidata, self.wd_entities = list(wikidata), wd_entities or {}
        self.gleif, self.pages, self.silent = list(gleif), pages or {}, silent

    def get_sec(self, url, timeout=6.0):
        if "EDGAR" in self.silent:
            raise CD.SourceUnavailable("429")
        if "search-index" in url:
            return {"hits": {"hits": [{"_id": cik, "_source": {"entity": n}}
                                      for n, cik in self.edgar]}}
        cik = str(int(url.split("CIK")[1].split(".")[0]))
        return self.subs[cik]

    def get_json(self, url, timeout=6.0):
        if "wikidata" in url:
            if "Wikidata" in self.silent:
                raise CD.SourceUnavailable("429")
            if "list=search" in url:
                return {"query": {"search": [{"title": q} for q in self.wikidata]}}
            return {"entities": self.wd_entities}
        if "gleif" in url:
            if "GLEIF" in self.silent:
                raise CD.SourceUnavailable("503")
            return {"data": [{"attributes": {"value": n},
                              "relationships": {"lei-records": {"data": {"id": lei}}}}
                             for n, lei in self.gleif]}
        raise AssertionError(url)

    def get_page(self, url, timeout=5.0):
        host = url.split("//")[1].strip("/")
        p = self.pages.get(host)
        if p is None:
            return {"ok": False, "status": None, "failure": "connection",
                    "body": "", "final_url": url}
        return dict(p, final_url=p.get("final_url") or url)

    def run(self, typed):
        return CD.discover(typed, get_json=self.get_json, get_sec=self.get_sec,
                           get_page=self.get_page, budget_s=6.0,
                           use_cache=False)


def _wd(label, desc, site="", cik="", parent=None, aliases=()):
    claims = {}
    if site:
        claims["P856"] = [{"mainsnak": {"datavalue": {"value": site}}}]
    if cik:
        claims["P5531"] = [{"mainsnak": {"datavalue": {"value": cik}}}]
    if parent:
        claims["P749"] = [{"mainsnak": {"datavalue": {"value": {"id": parent}}}}]
    return {"labels": {"en": {"value": label}},
            "descriptions": {"en": {"value": desc}},
            "aliases": {"en": [{"value": a} for a in aliases]},
            "claims": claims}


def _subs(name, *, tickers=(), forms=(), dates=(), website="", state="CA"):
    return {"name": name, "tickers": list(tickers), "website": website,
            "formerNames": [],
            "addresses": {"business": {"stateOrCountryDescription": state}},
            "filings": {"recent": {"form": list(forms), "filingDate": list(dates)}}}


# ------------------------------------------------------------ name relation

@pytest.mark.parametrize("typed,name,want", [
    ("Hex", "Hexcel Corp", CD.STRING_PREFIX),
    ("Hexcel", "HEXCEL CORP /DE/", CD.EXACT),
    ("Hightouch", "High Touch Technologies", CD.SPACING_VARIANT),
    ("Keelvar", "Keelvar Systems Limited", CD.EXACT),
    ("Quillmark", "Quillmark Technologies, Inc.", CD.EXACT),
    ("Quill", "Quillmark", CD.STRING_PREFIX),
    ("Acme", "Zenith Corp", CD.UNRELATED),
])
def test_a_longer_name_that_starts_the_same_is_not_a_match(typed, name, want):
    assert CD.relation(typed, name) == want


def test_a_homepage_must_name_the_company_as_a_brand():
    named = lambda t, b="": CD.homepage_names("Quill", _page(t, b)["body"])[0]
    assert named("Quill: Analytics for teams")
    assert named("Sourcing, run autonomously | Quill")
    assert not named("QUILL.com went up 10,000x in 2 years")     # a domain string
    assert not named("Parked Domain name on Hostinger DNS system")
    assert not named("Parameter | AI Pentesting")                 # redirected elsewhere
    assert CD.homepage_names("Quill", _page("Home", site_name="Quill")["body"])[0]


# ------------------------------------------------------------- the families

def test_a_private_company_is_found_from_its_own_site_and_ranked_above_a_namesake():
    w = World(edgar=[("QUILLMARKER CORP", "777")],
              subs={"777": _subs("QUILLMARKER CORP", tickers=["QMK"],
                                 forms=["10-K"], dates=["2026-03-01"])},
              pages={"quill.tech": _page("Quill: The analytics platform"),
                     "quill.com": _page("QUILL.com went up 10,000x")})
    r = w.run("Quill")
    assert r.outcome == CD.FOUND
    assert [c.domain for c in r.candidates] == ["quill.tech"]
    assert r.candidates[0].verified and r.candidates[0].domain_verified
    assert [c.name for c in r.others] == ["Quillmarker Corp"]   # never first


def test_a_delisted_filer_is_found_and_joined_to_its_site_by_the_legal_name_it_publishes():
    w = World(edgar=[("BRIGHTVANE HOLDING, INC.", "1866")],
              subs={"1866": _subs("Brightvane Holding, Inc.", forms=["15-12B", "25-NSE", "10-Q"],
                                  dates=["2024-11-25", "2024-11-20", "2024-08-01"])},
              pages={"brightvane.com": _page("Brightvane | Technology consultancy",
                                             "<footer>&copy; 2026 Brightvane Holding, Inc.</footer>")})
    r = w.run("Brightvane")
    assert len(r.candidates) == 1, [c.as_dict() for c in r.candidates]
    c = r.candidates[0]
    assert (c.cik, c.domain, c.status) == ("1866", "brightvane.com", "FORMER_FILER")
    assert "Former SEC filer" in c.status_detail and "2024-11-25" in c.status_detail
    assert "names the filer" in c.joined_by
    assert set(c.sources) == {CD.EDGAR, CD.WEBSITE}


def test_form_d_only_is_a_private_company_not_a_former_listing():
    w = World(edgar=[("LUMENAR INC.", "42")],
              subs={"42": _subs("Lumenar Inc.", forms=["D", "D/A", "D"],
                                dates=["2025-03-07", "2024-01-01", "2023-01-01"])})
    c = w.run("Lumenar").candidates[0]
    assert c.status == "PRIVATE_OFFERING_FILER"
    assert "Form D" in c.status_detail and "Former" not in c.status_detail


def test_a_shared_brand_without_a_stated_link_stays_two_companies():
    """Two filers share the core name: the homepage cannot say which it is."""
    w = World(edgar=[("ORBITAL INC", "1"), ("ORBITAL HOLDING, INC.", "2")],
              subs={"1": _subs("Orbital Inc", forms=["10-K"], dates=["2002-01-01"]),
                    "2": _subs("Orbital Holding, Inc.", forms=["15-12B"], dates=["2024-01-01"])},
              pages={"orbital.com": _page("Orbital | Consulting", "Orbital, Inc. and Orbital Holding, Inc.")})
    r = w.run("Orbital")
    assert r.outcome == CD.AMBIGUOUS
    assert len(r.candidates) == 3
    assert r.candidates[0].domain == "orbital.com"      # the operating business first


def test_a_site_that_refuses_the_reader_is_an_unverified_lead_not_a_match():
    w = World(pages={"veilcorp.com": {"ok": False, "status": 403, "failure": "http_status",
                                      "body": "", "final_url": None}})
    r = w.run("Veilcorp")
    c = r.candidates[0]
    assert not c.verified and c.domain_refused
    assert "identity unverified" in c.describe()
    assert CA.assess(c)[0] == CA.REFUSED


def test_a_silent_source_with_no_match_is_incomplete_not_not_found():
    assert World(silent=("Wikidata",)).run("Nobodyheard").outcome == CD.INCOMPLETE
    assert World().run("Nobodyheard").outcome == CD.NOT_FOUND


def test_wikidata_supplies_the_site_the_cik_and_the_owner():
    w = World(wikidata=["Q1", "Q2", "Q9"], wd_entities={
        "Q1": _wd("Tarnwell", "British software company", site="https://www.tarnwell.io/",
                  parent="Q9"),
        "Q2": _wd("Tarnwell", "album by a band", site="https://band.example"),
        "Q9": _wd("Parentco", "conglomerate")},
        pages={"tarnwell.io": _page("Tarnwell - fraud analytics")})
    r = w.run("Tarnwell")
    assert [c.domain for c in r.candidates] == ["tarnwell.io"]  # the album is dropped
    c = r.candidates[0]
    assert set(c.sources) == {CD.WIKIDATA, CD.WEBSITE}
    assert c.status == "PART_OF" and c.status_detail == "Part of Parentco (Wikidata)"


def test_gleif_corroborates_a_legal_name_but_never_anchors_an_analysis():
    w = World(gleif=[("Keelson Systems Limited", "LEI1"), ("Keelsonar Oy", "LEI2")])
    r = w.run("Keelson")
    assert r.candidates == [] and r.outcome == CD.NOT_FOUND
    assert [e["lei"] for e in r.legal_entities] == ["LEI1"]


# ---------------------------------------------------------------- admission

def _cand(**kw):
    base = dict(name="Quill", relation=CD.EXACT, domain="quill.tech",
                domain_verified=True, sources=(CD.WEBSITE,))
    base.update(kw)
    return CD.Candidate(**base)


def test_admission_needs_two_sources_to_verify_and_serves_only_verified(tmp_path, monkeypatch):
    path = tmp_path / "admitted.jsonl"
    monkeypatch.setenv("ADMITTED_ENTITIES_PATH", str(path))
    one = CA.admit(_cand(), typed="Quill", now="2026-11-29T00:00:00+00:00")
    assert one["state"] == CA.PROVISIONAL
    assert CA.servable(now="2026-11-29T01:00:00+00:00") == []
    two = CA.admit(_cand(wikidata="Q5", sources=(CD.WEBSITE, CD.WIKIDATA)),
                   typed="Quill", now="2026-11-29T02:00:00+00:00")
    assert two["state"] == CA.VERIFIED and two["entity_key"] == one["entity_key"]
    assert [e["domain"] for e in CA.servable(now="2026-11-29T03:00:00+00:00")] == ["quill.tech"]
    # and the type-ahead now knows it, labelled by where it came from
    rows = SG.suggest("Quill", allow_registrant=False)
    assert any(r.source == SG.ADMITTED and r.domain == "quill.tech" for r in rows)
    # past its revalidation window it is not served
    assert CA.servable(now="2027-11-29T00:00:00+00:00") == []
    # every change is an appended event
    assert len(path.read_text().splitlines()) == 2


def test_a_contradicting_key_withdraws_both_identities(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMITTED_ENTITIES_PATH", str(tmp_path / "a.jsonl"))
    CA.admit(_cand(cik="11", sources=(CD.WEBSITE, CD.EDGAR)), typed="Quill",
             now="2026-11-29T00:00:00+00:00")
    out = CA.admit(_cand(cik="22", sources=(CD.WEBSITE, CD.EDGAR)), typed="Quill",
                   now="2026-11-29T01:00:00+00:00")
    assert out["state"] == CA.CONFLICTING and out["conflict"]["keys"] == ["cik"]
    assert CA.servable(now="2026-11-29T02:00:00+00:00") == []


def test_admission_is_off_without_a_store_and_says_so(monkeypatch):
    monkeypatch.delenv("ADMITTED_ENTITIES_PATH", raising=False)
    monkeypatch.delenv("ACQUISITION_MEMORY_DIR", raising=False)
    assert CA.admit(_cand(), typed="Quill")["state"] == CA.NOT_PERSISTED


def test_the_server_admits_only_what_its_own_discovery_established(tmp_path, monkeypatch):
    from intent_engine.webapp.app import WebApp
    monkeypatch.setenv("ADMITTED_ENTITIES_PATH", str(tmp_path / "a.jsonl"))
    found = CD.Discovery("Quill", CD.FOUND, [_cand(wikidata="Q5", sources=(CD.WEBSITE, CD.WIKIDATA))],
                         [], [], {}, 0.1)
    monkeypatch.setitem(CD._CACHE, "quill", (__import__("time").monotonic(), found))
    admit = WebApp._admit_discovered_pick
    good = admit(None, {"suggest_discovery_key": "dom:quill.tech",
                        "suggest_discovery_query": "Quill"})
    assert good["state"] == CA.VERIFIED
    forged = admit(None, {"suggest_discovery_key": "dom:evil.example",
                          "suggest_discovery_query": "Quill"})
    assert forged == {"state": "UNKNOWN_CANDIDATE"}


def test_the_entry_page_offers_discovery_and_carries_the_pick():
    from intent_engine.webapp import autocomplete as AC
    assert 'name="suggest_discovery_key"' in AC.MARKUP
    assert "/api/companies/discover?q=" in AC.SCRIPT
    assert "Search public records for" in AC.SCRIPT
    assert "did not answer" in AC.SCRIPT          # a silent source is named


def test_a_brand_mention_without_a_legal_suffix_does_not_join_a_filer():
    """The homepage says "Zentrel" everywhere; the filer is "Zentrel AI, Inc."
    in another state. Only a statement naming the LEGAL ENTITY joins them."""
    w = World(edgar=[("ZENTREL AI, INC.", "9")],
              subs={"9": _subs("Zentrel AI, Inc.", forms=["D"], dates=["2025-01-01"])},
              pages={"zentrel.com": _page("Zentrel | Procurement", "Zentrel helps buyers. Zentrel AI.")})
    r = w.run("Zentrel")
    assert len(r.candidates) == 2 and not any(c.joined_by for c in r.candidates)
