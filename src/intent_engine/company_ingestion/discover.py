"""Open-world company discovery: find a company nobody registered.

WHY THIS EXISTS (measured 2026-11-28, supplemental unseen evaluation)
--------------------------------------------------------------------
Eight companies typed by name, none in the catalog: six returned nothing,
"Hex" offered Hexcel Corp, and only Workiva -- a current SEC registrant -- was
offered as itself. The type-ahead (`suggest.py`) knows the curated registry,
the validation manifest and the CURRENT SEC ticker table; a private company,
a delisted former filer (Thoughtworks) or an international firm without a US
listing was unfindable by name. Every journey still ran only because a
website was typed.

WHAT IT DOES
------------
`discover(typed)` asks four keyless public sources in parallel, inside one
time budget, and returns CANDIDATES WITH PROVENANCE plus the status of every
source -- never a silent pick:

  * SEC EDGAR entity index (efts.sec.gov) -- every entity that ever filed,
    current and former, then the submissions index for status, tickers,
    former names and the website the filer declared.
  * Wikidata (CirrusSearch over items carrying an official website, P856) --
    official website, SEC CIK (P5531), parent / owner (P749 / P127),
    dissolution (P576), country (P17). CC0.
  * GLEIF LEI records -- legal entities worldwide (CC0). It carries no
    website, so it can corroborate a legal name but never anchor an analysis
    on its own; matches are reported as `legal_entities`, not merged.
  * The company's own website -- `<name>.{com,ai,io,tech,co,app}` fetched
    through the product's SSRF-walled fetcher. A domain counts ONLY when its
    own homepage names the company as a brand segment of its title or
    og:site_name. A parked page, a for-sale page, a cross-domain redirect or
    a page that merely contains the string ("HEX.com went up 10,000x") does
    not.

THE RULES THAT MATTER
---------------------
* A NAME IS NOT AN IDENTITY. Candidates are joined only on a shared key the
  sources themselves state: a website host, a CIK, a Wikidata item. Two rows
  with the same name and different keys stay two companies.
* A LONGER NAME THAT MERELY STARTS WITH WHAT WAS TYPED IS NOT A MATCH.
  "Hexcel" for "Hex" is a STRING_PREFIX relation; it is shown under "other
  companies" and never ranked above an exact match.
* A SOURCE THAT DID NOT ANSWER IS NOT A SOURCE THAT FOUND NOTHING. Every
  source reports OK / NO_MATCH / UNAVAILABLE / TIMEOUT, and an outcome with a
  silent source and no match is INCOMPLETE, not NOT_FOUND.
* A site that refuses the reader (403) proves the domain answers, not who
  owns it: such a candidate is UNVERIFIED and labelled so.

Nothing here selects a company. The customer chooses; `admitted.py` decides
what of a chosen identity may be remembered.
"""
from __future__ import annotations

import concurrent.futures as _cf
import dataclasses
import html as _html
import json
import re
import time
import urllib.parse
from typing import Callable, Dict, List, Optional, Sequence, Tuple

CONTRACT = "company_discovery.v1"

# source names, as they appear on the page and in the audit trail
EDGAR = "SEC EDGAR entity index"
WIKIDATA = "Wikidata"
GLEIF = "GLEIF LEI records"
WEBSITE = "company website"

OK, NO_MATCH, UNAVAILABLE, TIMEOUT = "OK", "NO_MATCH", "UNAVAILABLE", "TIMEOUT"

# relation of a candidate's name to what was typed
EXACT = "EXACT"                 # same core words
SPACING_VARIANT = "SPACING"     # "High Touch" for "Hightouch"
STRING_PREFIX = "STRING_PREFIX"  # "Hexcel" for "Hex"
UNRELATED = "UNRELATED"

# overall outcome
FOUND = "FOUND"
AMBIGUOUS = "AMBIGUOUS"
NOT_FOUND = "NOT_FOUND"
INCOMPLETE = "INCOMPLETE"

TLDS = ("com", "ai", "io", "tech", "co", "app")
BUDGET_S = 9.0

#: Words that do not distinguish one company from another. Legal suffixes,
#: plus the descriptors companies add to a brand ("Hex Technologies",
#: "Keelvar Systems", "Thoughtworks Holding").
_NOISE = frozenset({
    "inc", "incorporated", "corp", "corporation", "co", "company", "ltd",
    "limited", "plc", "llc", "lp", "nv", "sa", "ag", "se", "gmbh", "bv",
    "oy", "ab", "as", "pty", "srl", "spa", "group", "holdings", "holding",
    "the", "and", "technologies", "technology", "systems", "software",
    "labs", "solutions", "io", "ai", "hq", "global", "international",
})

_ORG_WORDS = re.compile(
    r"\b(company|business|firm|corporation|startup|enterprise|software|"
    r"provider|consultanc|manufacturer|bank|platform|developer|vendor|"
    r"subsidiary|conglomerate|retailer|insurer|agency|publisher|"
    r"technology|fintech|saas|services)", re.I)

_PARKED = re.compile(
    r"parked|domain (name )?(is )?for sale|buy this domain|"
    r"this domain (may be|is) for sale|hugedomains|sedo|godaddy|"
    r"under construction|coming soon|default web page|"
    r"account suspended", re.I)


def core(name: str) -> Tuple[str, ...]:
    """The distinguishing words of a name, lowercase, punctuation removed."""
    text = str(name or "").lower().replace("'", "").replace("’", "")
    # EDGAR appends the state of incorporation: "HEXCEL CORP /DE/"
    text = re.sub(r"/[a-z]{2,3}/", " ", text)
    text = re.sub(r"\.(com|ai|io|tech|co|app)\b", " ", text)
    words = re.findall(r"[a-z0-9]+", text)
    kept = tuple(w for w in words if w not in _NOISE)
    return kept or tuple(words)


def relation(typed: str, name: str) -> str:
    """How a candidate name relates to what was typed."""
    t, n = core(typed), core(name)
    if not t or not n:
        return UNRELATED
    if t == n:
        return EXACT
    if "".join(t) == "".join(n):
        return SPACING_VARIANT
    if "".join(n).startswith("".join(t)) or n[0].startswith(t[0]):
        return STRING_PREFIX
    return UNRELATED


_RELATION_RANK = {EXACT: 0, SPACING_VARIANT: 1, STRING_PREFIX: 2,
                  UNRELATED: 3}


@dataclasses.dataclass
class Candidate:
    """One company the customer could mean, with where each fact came from."""
    name: str
    relation: str
    domain: str = ""
    cik: str = ""
    wikidata: str = ""
    legal_name: str = ""
    country: str = ""
    description: str = ""
    status: str = ""                # CURRENT_FILER, FORMER_FILER, PART_OF, DISSOLVED
    status_detail: str = ""
    ticker: str = ""
    former_names: Tuple[str, ...] = ()
    homepage_title: str = ""
    domain_verified: bool = False   # its own homepage names it
    domain_refused: bool = False    # the domain answered but refused the reader
    sources: Tuple[str, ...] = ()
    evidence: Tuple[str, ...] = ()
    #: the homepage text, kept only to test a stated link (never rendered)
    page_text: str = dataclasses.field(default="", repr=False)
    joined_by: str = ""

    @property
    def key(self) -> str:
        return (f"cik:{self.cik}" if self.cik else
                f"dom:{self.domain}" if self.domain else
                f"wd:{self.wikidata}" if self.wikidata else
                f"name:{'-'.join(core(self.name))}")

    @property
    def verified(self) -> bool:
        """Identity established by the company's own site or a regulator."""
        return self.domain_verified or bool(self.cik)

    @property
    def corroboration(self) -> int:
        return len(set(self.sources))

    def describe(self) -> str:
        bits = [self.status_detail, self.ticker, self.country, self.domain]
        if self.domain_refused and not self.verified:
            bits.append("site refuses automated readers -- identity unverified")
        return " · ".join(b for b in bits if b)

    def as_dict(self) -> dict:
        return {"name": self.name, "legal_name": self.legal_name or self.name,
                "common_name": self.name, "relation": self.relation,
                "domain": self.domain, "cik": self.cik,
                "wikidata": self.wikidata, "country": self.country,
                "description": self.description, "status": self.status,
                "status_detail": self.status_detail, "ticker": self.ticker,
                "former_names": list(self.former_names),
                "homepage_title": self.homepage_title,
                "domain_verified": self.domain_verified,
                "domain_refused": self.domain_refused,
                "verified": self.verified,
                "sources": sorted(set(self.sources)),
                "evidence": list(self.evidence), "key": self.key,
                "joined_by": self.joined_by,
                "describe": self.describe()}


@dataclasses.dataclass
class Discovery:
    typed: str
    outcome: str
    candidates: List[Candidate]
    others: List[Candidate]           # STRING_PREFIX names, never first
    legal_entities: List[dict]
    sources: Dict[str, dict]
    took_s: float

    def as_dict(self) -> dict:
        return {"contract": CONTRACT, "typed": self.typed,
                "outcome": self.outcome,
                "candidates": [c.as_dict() for c in self.candidates],
                "others": [c.as_dict() for c in self.others],
                "legal_entities": self.legal_entities,
                "sources": self.sources, "took_s": round(self.took_s, 2)}


# ---------------------------------------------------------------- transport

class SourceUnavailable(Exception):
    """The source did not answer (429, 5xx, refused, unreachable)."""


import threading as _threading

#: Wikidata answers bursts with 429 (measured 2026-11-28: three back-to-back
#: discoveries). One request in flight per second from this process, and one
#: retry after a 429, keep a demo inside its etiquette.
_WD_LOCK = _threading.Lock()
_WD_LAST = [0.0]
_WD_SPACING_S = 1.0


def _space_wikidata(url: str):
    if "wikidata.org" not in url:
        return
    with _WD_LOCK:
        wait = _WD_LAST[0] + _WD_SPACING_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _WD_LAST[0] = time.monotonic()


def _json_fetch(transport=None, resolver=None):
    """GET a public JSON API through the product's SSRF-walled fetcher."""
    from intent_engine.company_ingestion.fetch import safe_fetch

    def get(url: str, timeout: float = 6.0):
        for attempt in (0, 1):
            try:
                return _get_once(url, timeout)
            except SourceUnavailable as exc:
                if attempt or "429" not in str(exc) or "wikidata" not in url:
                    raise
                time.sleep(1.2)

    def _get_once(url: str, timeout: float):
        _space_wikidata(url)
        r = safe_fetch(url, transport=transport, resolver=resolver,
                       timeout=timeout,
                       extra_mime_prefixes=("application/json",
                                            "application/vnd.api+json",
                                            "application/sparql-results"))
        if not r.get("ok"):
            raise SourceUnavailable(
                f"{r.get('status_code') or r.get('failure_type')}")
        body = r.get("body") or b""
        return json.loads(body if isinstance(body, str)
                          else body.decode("utf-8", "replace"))
    return get


def _sec_fetch(transport=None, resolver=None):
    from intent_engine.company_ingestion.edgar import _fetch_bytes

    def get(url: str, timeout: float = 6.0):
        try:
            raw = _fetch_bytes(url, transport=transport, resolver=resolver,
                               timeout=timeout)
        except Exception as exc:                            # noqa: BLE001
            raise SourceUnavailable(type(exc).__name__) from exc
        return json.loads(raw.decode("utf-8", "replace"))
    return get


def _page_fetch(transport=None, resolver=None):
    from intent_engine.company_ingestion.fetch import safe_fetch

    def get(url: str, timeout: float = 5.0) -> dict:
        r = safe_fetch(url, transport=transport, resolver=resolver,
                       timeout=timeout)
        body = r.get("body") or b""
        if isinstance(body, bytes):
            body = body[:300_000].decode("utf-8", "replace")
        return {"ok": bool(r.get("ok")), "status": r.get("status_code"),
                "failure": r.get("failure_type"), "body": body,
                "final_url": r.get("final_url") or url}
    return get


# ------------------------------------------------------------------ sources

def _edgar(typed: str, get_json) -> List[Candidate]:
    q = urllib.parse.quote(typed)
    data = get_json(f"https://efts.sec.gov/LATEST/search-index?keysTyped={q}")
    hits = ((data.get("hits") or {}).get("hits") or [])[:8]
    rows = []
    for h in hits:
        name = _title_case(str((h.get("_source") or {}).get("entity") or ""))
        cik = "".join(ch for ch in str(h.get("_id") or "") if ch.isdigit())
        rel = relation(typed, name)
        if cik and rel != UNRELATED:
            rows.append((rel, name, cik))
    rows.sort(key=lambda r: _RELATION_RANK[r[0]])
    out = []
    for rel, name, cik in rows[:4]:
        c = Candidate(name=_title_case(name), legal_name=_title_case(name),
                      relation=rel, cik=cik, sources=(EDGAR,),
                      evidence=(f"https://www.sec.gov/cgi-bin/browse-edgar"
                                f"?action=getcompany&CIK={cik}",))
        if rel in (EXACT, SPACING_VARIANT):
            try:
                _edgar_status(c, get_json)
            except SourceUnavailable:
                c.status_detail = "SEC filer (status not read)"
        out.append(c)
    return out


def _edgar_status(c: Candidate, get_json, today: Optional[str] = None):
    sub = get_json(f"https://data.sec.gov/submissions/CIK{int(c.cik):010d}.json")
    c.legal_name = str(sub.get("name") or c.legal_name)
    c.ticker = ",".join(sub.get("tickers") or [])
    c.former_names = tuple(str(f.get("name")) for f in
                           (sub.get("formerNames") or []) if f.get("name"))
    site = str(sub.get("website") or "").strip()
    if site:
        c.domain = c.domain or _host(site)
    addr = ((sub.get("addresses") or {}).get("business") or {})
    c.country = c.country or str(addr.get("stateOrCountryDescription") or "")
    recent = ((sub.get("filings") or {}).get("recent") or {})
    dates = [d for d in (recent.get("filingDate") or []) if d]
    forms = recent.get("form") or []
    last = max(dates) if dates else ""
    today = today or time.strftime("%Y-%m-%d")
    deregistered = any(f in ("15-12B", "15-12G", "25-NSE", "15-15D")
                       for f in forms[:12])
    stale = bool(last) and (int(today[:4]) * 12 + int(today[5:7])
                            - int(last[:4]) * 12 - int(last[5:7])) > 15
    # FORM D IS NOT A LISTING. A private company that raised money files
    # offering notices (Form D) and nothing else; calling it a "former SEC
    # filer" told a reader it had once been public (Drata, Pactum AI,
    # measured 2026-11-28).
    if forms and all(str(f).startswith("D") for f in forms):
        c.status = "PRIVATE_OFFERING_FILER"
        c.status_detail = ("Private company: Form D offering notices"
                           + (f", last {last}" if last else ""))
        return c
    if c.ticker and not deregistered and not stale:
        c.status, c.status_detail = "CURRENT_FILER", "Current SEC filer"
    else:
        c.status = "FORMER_FILER"
        c.status_detail = (f"Former SEC filer, last filing {last}"
                           if last else "Former SEC filer")
    return c


def _wikidata(typed: str, get_json) -> List[Candidate]:
    q = urllib.parse.quote(f"{typed} haswbstatement:P856")
    found = get_json("https://www.wikidata.org/w/api.php?action=query"
                     f"&list=search&srlimit=8&format=json&srsearch={q}")
    ids = [x.get("title") for x in ((found.get("query") or {})
                                    .get("search") or []) if x.get("title")]
    if not ids:
        return []
    ents = get_json("https://www.wikidata.org/w/api.php?action=wbgetentities"
                    f"&ids={'|'.join(ids[:8])}&props=labels|descriptions|"
                    "claims|aliases&languages=en&format=json")
    out, linked = [], {}
    for qid, e in (ents.get("entities") or {}).items():
        label = (((e.get("labels") or {}).get("en") or {}).get("value") or "")
        desc = (((e.get("descriptions") or {}).get("en") or {})
                .get("value") or "")
        aliases = [a.get("value") for a in
                   ((e.get("aliases") or {}).get("en") or [])]
        rel = min((relation(typed, n) for n in [label] + aliases if n),
                  key=lambda r: _RELATION_RANK[r], default=UNRELATED)
        if rel == UNRELATED or not _ORG_WORDS.search(desc):
            continue
        claims = e.get("claims") or {}
        site = _claim_str(claims, "P856")
        c = Candidate(name=label, relation=rel, wikidata=qid,
                      description=desc, domain=_host(site) if site else "",
                      cik=(_claim_str(claims, "P5531") or "").lstrip("0"),
                      sources=(WIKIDATA,),
                      evidence=(f"https://www.wikidata.org/wiki/{qid}",))
        if _claim_str(claims, "P576", kind="time"):
            c.status, c.status_detail = "DISSOLVED", "Dissolved (Wikidata)"
        for prop in ("P749", "P127"):
            pid = _claim_str(claims, prop, kind="item")
            if pid:
                linked.setdefault(pid, []).append(c)
                c.status = c.status or "PART_OF"
                break
        cid = _claim_str(claims, "P17", kind="item")
        if cid:
            linked.setdefault(cid, []).append(("country", c))
        out.append(c)
    if linked:
        try:
            labels = get_json("https://www.wikidata.org/w/api.php?action="
                              f"wbgetentities&ids={'|'.join(list(linked)[:20])}"
                              "&props=labels&languages=en&format=json")
        except SourceUnavailable:
            labels = {}
        for pid, users in linked.items():
            lab = ((((labels.get("entities") or {}).get(pid) or {})
                    .get("labels") or {}).get("en") or {}).get("value", "")
            for u in users:
                if isinstance(u, tuple):
                    u[1].country = u[1].country or lab
                elif lab and u.status == "PART_OF":
                    if core(lab) == core(u.name):
                        # "Hexcel (United States)" is part of "Hexcel": a
                        # national unit of the same company, not an owner
                        u.status, u.status_detail = "", ""
                    else:
                        u.status_detail = f"Part of {lab} (Wikidata)"
    for c in out:
        # "Hexcel (United States)", "Hex (company)": the qualifier is
        # Wikidata's disambiguation, and the description already carries it
        c.name = re.sub(r"\s*\([^)]*\)\s*$", "", c.name).strip() or c.name
    return out


def _gleif(typed: str, get_json) -> List[dict]:
    q = urllib.parse.quote(typed)
    data = get_json("https://api.gleif.org/api/v1/fuzzycompletions"
                    f"?field=entity.legalName&q={q}")
    out = []
    for row in (data.get("data") or [])[:10]:
        name = str((row.get("attributes") or {}).get("value") or "")
        lei = (((row.get("relationships") or {}).get("lei-records") or {})
               .get("data") or {}).get("id", "")
        if lei and relation(typed, name) == EXACT:
            out.append({"legal_name": name, "lei": lei, "source": GLEIF,
                        "evidence": f"https://search.gleif.org/#/record/{lei}"})
    return out[:3]


def _brand_segments(title: str, site_name: str) -> List[str]:
    parts = re.split(r"\s+[|–—:·-]\s+|\s*[|–—·]\s*"
                     r"|:\s", title or "")
    return [p.strip() for p in parts + [site_name or ""] if p.strip()]


def homepage_names(typed: str, body: str) -> Tuple[bool, str, bool]:
    """(names the company, title, looks parked). Read from its own page."""
    t = re.search(r"<title[^>]*>(.*?)</title>", body or "", re.S | re.I)
    title = " ".join(_html.unescape(t.group(1) if t else "").split())[:160]
    og = re.search(r"<meta[^>]+property=[\"']og:site_name[\"'][^>]+"
                   r"content=[\"']([^\"']+)", body or "", re.I) or \
        re.search(r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+"
                  r"property=[\"']og:site_name", body or "", re.I)
    site = _html.unescape(og.group(1)).strip() if og else ""
    parked = bool(_PARKED.search(title)) or (
        len(body or "") < 2500 and bool(_PARKED.search(body or "")))
    if parked:
        return False, title, True
    for seg in _brand_segments(title, site):
        # "HEX.com went up 10,000x" names a domain string, not a company
        if re.search(r"\b[a-z0-9-]+\.(com|ai|io|tech|co|app)\b", seg, re.I):
            continue
        if relation(typed, seg) == EXACT:
            return True, title, False
    return False, title, False


def _websites(typed: str, get_page, budget_s: float) -> List[Candidate]:
    slug = "".join(core(typed)) or re.sub(r"[^a-z0-9]", "", typed.lower())
    if not slug or len(slug) < 2:
        return []
    hosts = [f"{slug}.{t}" for t in TLDS]
    out: Dict[str, Candidate] = {}
    pool = _cf.ThreadPoolExecutor(max_workers=len(hosts))
    if True:
        futs = {pool.submit(get_page, f"https://{h}", min(4.0, budget_s)): h
                for h in hosts}
        # A SLOW HOST MUST NOT DISCARD THE FAST ONES. Measured 2026-11-28:
        # one of six TLDs hanging made the whole probe report TIMEOUT, and Hex
        # and Tipalti lost the homepage that had already answered.
        done = []
        try:
            for fut in _cf.as_completed(futs, timeout=max(1.0, budget_s)):
                done.append(fut)
        except _cf.TimeoutError:
            pass
        pool.shutdown(wait=False, cancel_futures=True)
        for fut in done:
            h = futs[fut]
            try:
                page = fut.result()
            except Exception:                               # noqa: BLE001
                continue
            final = _host(page.get("final_url") or "") or h
            if page.get("ok"):
                named, title, _parked = homepage_names(typed, page["body"])
                if named and final not in out:
                    out[final] = Candidate(
                        name=_name_from_title(typed, title), relation=EXACT,
                        domain=final, homepage_title=title,
                        domain_verified=True, sources=(WEBSITE,),
                        evidence=(f"https://{final}",),
                        page_text=page["body"][:300_000])
            elif page.get("status") in (401, 403, 429) and final not in out:
                out[final] = Candidate(
                    name=typed, relation=EXACT, domain=final,
                    domain_refused=True, sources=(),
                    evidence=(f"https://{final}",))
    return sorted(out.values(), key=lambda c: TLDS.index(c.domain.rsplit(
        ".", 1)[-1]) if c.domain.rsplit(".", 1)[-1] in TLDS else 9)


# ------------------------------------------------------------------- merge

def merge(groups: Sequence[Candidate]) -> List[Candidate]:
    """Join candidates ONLY on a key a source stated: host, CIK, item."""
    merged: List[Candidate] = []
    for c in groups:
        home = None
        for m in merged:
            if ((c.domain and m.domain and _same_host(c.domain, m.domain)) or
                    (c.cik and m.cik and c.cik == m.cik) or
                    (c.wikidata and m.wikidata and c.wikidata == m.wikidata)):
                # a stated key that DISAGREES keeps them apart
                if (c.cik and m.cik and c.cik != m.cik) or (
                        c.domain and m.domain
                        and not _same_host(c.domain, m.domain)):
                    continue
                home = m
                break
        if home is None:
            merged.append(dataclasses.replace(c))
            continue
        for f in ("domain", "cik", "wikidata", "legal_name", "country",
                  "description", "status", "status_detail", "ticker",
                  "homepage_title"):
            if not getattr(home, f) and getattr(c, f):
                setattr(home, f, getattr(c, f))
        home.former_names = tuple(dict.fromkeys(home.former_names +
                                                c.former_names))
        home.page_text = home.page_text or c.page_text
        home.domain_verified = home.domain_verified or c.domain_verified
        home.domain_refused = home.domain_refused or c.domain_refused
        home.sources = tuple(dict.fromkeys(home.sources + c.sources))
        home.evidence = tuple(dict.fromkeys(home.evidence + c.evidence))
        if _RELATION_RANK[c.relation] < _RELATION_RANK[home.relation]:
            home.relation = c.relation
        if c.sources and WEBSITE not in c.sources and home.sources == (WEBSITE,):
            home.name = c.name
    return merged


_LEGAL_SUFFIX = (r"(inc|incorporated|corp|corporation|ltd|limited|plc|llc|"
                 r"company|holdings?|group|n\.?v|s\.?a|ag|se|gmbh|b\.?v|oy|ab)")


def _legal_pattern(legal: str):
    """The filer's core name FOLLOWED BY A LEGAL SUFFIX ("Hexcel
    Corporation", "Cloudflare, Inc."). The suffix is what makes the mention a
    statement about the legal entity rather than the brand."""
    words = core(legal)
    if not words:
        return None
    return re.compile(r"\b" + r"[\s\-]*".join(map(re.escape, words)) +
                      r"[\s,.]*" + _LEGAL_SUFFIX + r"\b", re.I)


def _join_site_to_filer(rows: List[Candidate]) -> List[Candidate]:
    """Join a verified website to a regulator row ONLY when the site itself
    names the filer's legal entity ("(c) 2026 Cloudflare, Inc."). A shared
    brand name is not enough: "Pactum AI, Inc." in California and pactum.com
    may or may not be one company, and only a statement on the page says so.
    """
    sites = [c for c in rows if c.domain_verified and c.page_text
             and not c.cik]
    filers = [c for c in rows if c.cik and not c.domain]
    used = set()
    for site in sites:
        hits = []
        for f in filers:
            pat = _legal_pattern(f.legal_name or f.name)
            if (pat and f.relation in (EXACT, SPACING_VARIANT)
                    and pat.search(site.page_text)):
                hits.append(f)
        if len(hits) != 1 or id(hits[0]) in used:
            continue                       # none, or two filers named: no join
        f = hits[0]
        used.add(id(f))
        site.cik, site.legal_name = f.cik, f.legal_name
        for fld in ("status", "status_detail", "ticker", "country"):
            setattr(site, fld, getattr(site, fld) or getattr(f, fld))
        site.former_names = f.former_names
        site.sources = tuple(dict.fromkeys(site.sources + f.sources))
        site.evidence = tuple(dict.fromkeys(site.evidence + f.evidence))
        site.joined_by = f"its homepage names the filer \"{f.legal_name}\""
    return [c for c in rows if id(c) not in used]


def _rank(c: Candidate):
    current = {"CURRENT_FILER": 0, "": 1, "PART_OF": 2, "FORMER_FILER": 2,
               "PRIVATE_OFFERING_FILER": 3, "DISSOLVED": 4}.get(c.status, 3)
    # an operating website the company names itself on outranks a bare
    # regulator row: it is the thing an analysis can actually read
    return (_RELATION_RANK[c.relation], 0 if c.verified else 1,
            0 if c.domain_verified else 1, -c.corroboration, current,
            len(c.name))


#: One discovery per typed name per hour per process. The sources are
#: public goods; a demo that asks four of them the same question on every
#: page load is a bad guest. An INCOMPLETE outcome is never cached: a source
#: that was silent may answer next time.
_CACHE: Dict[str, Tuple[float, "Discovery"]] = {}
_CACHE_TTL_S = 3600.0
_CACHE_MAX = 256


def discover(typed: str, *, transport=None, resolver=None,
             budget_s: float = BUDGET_S, get_json=None, get_sec=None,
             get_page=None, use_cache: bool = True) -> Discovery:
    """Find the companies `typed` could mean. Never raises; never picks."""
    injected = any(x is not None for x in (transport, get_json, get_sec,
                                           get_page))
    key = " ".join(str(typed or "").lower().split())
    if use_cache and not injected:
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL_S:
            return hit[1]
    found = _discover(typed, transport=transport, resolver=resolver,
                      budget_s=budget_s, get_json=get_json, get_sec=get_sec,
                      get_page=get_page)
    if use_cache and not injected and found.outcome != INCOMPLETE:
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = (time.monotonic(), found)
    return found


def find_candidate(typed: str, key: str) -> Optional[Candidate]:
    """The candidate a customer picked, from THIS process's discovery of the
    same name -- the server never trusts a client-posted identity blind."""
    hit = _CACHE.get(" ".join(str(typed or "").lower().split()))
    if not hit:
        return None
    for c in hit[1].candidates + hit[1].others:
        if c.key == key:
            return c
    return None


def _discover(typed: str, *, transport=None, resolver=None,
              budget_s: float = BUDGET_S, get_json=None, get_sec=None,
              get_page=None) -> Discovery:
    began = time.monotonic()
    typed = " ".join(str(typed or "").split())[:120]
    sources: Dict[str, dict] = {}
    if len(typed) < 2:
        return Discovery(typed, NOT_FOUND, [], [], [], sources, 0.0)
    get_json = get_json or _json_fetch(transport, resolver)
    get_sec = get_sec or _sec_fetch(transport, resolver)
    get_page = get_page or _page_fetch(transport, resolver)
    jobs: Dict[str, Callable] = {
        EDGAR: lambda: _edgar(typed, get_sec),
        WIKIDATA: lambda: _wikidata(typed, get_json),
        GLEIF: lambda: _gleif(typed, get_json),
        WEBSITE: lambda: _websites(typed, get_page, budget_s - 2.0),
    }
    results: Dict[str, list] = {}
    pool = _cf.ThreadPoolExecutor(max_workers=len(jobs))
    futs = {pool.submit(fn): name for name, fn in jobs.items()}
    try:
        for fut in _cf.as_completed(futs, timeout=budget_s):
            name = futs[fut]
            t = round(time.monotonic() - began, 2)
            try:
                rows = fut.result()
                results[name] = rows
                sources[name] = {"status": OK if rows else NO_MATCH,
                                 "found": len(rows), "took_s": t}
            except SourceUnavailable as exc:
                sources[name] = {"status": UNAVAILABLE, "detail": str(exc),
                                 "took_s": t}
            except Exception as exc:                        # noqa: BLE001
                sources[name] = {"status": UNAVAILABLE,
                                 "detail": type(exc).__name__, "took_s": t}
    except _cf.TimeoutError:
        pass
    for name in jobs:
        sources.setdefault(name, {"status": TIMEOUT, "took_s": budget_s})
    pool.shutdown(wait=False, cancel_futures=True)

    legal = results.get(GLEIF, [])
    pool_rows = results.get(EDGAR, []) + results.get(WIKIDATA, []) + \
        results.get(WEBSITE, [])
    merged = _join_site_to_filer(merge(pool_rows))
    # a refused domain with no other source behind it is still shown, but
    # only as an unverified lead
    for c in merged:
        if not c.sources:
            c.sources = (WEBSITE,)
    primary = sorted([c for c in merged if c.relation in (EXACT,
                                                         SPACING_VARIANT)],
                     key=_rank)
    others = sorted([c for c in merged if c.relation == STRING_PREFIX],
                    key=_rank)[:4]
    exact_verified = [c for c in primary if c.relation == EXACT and c.verified]
    silent = any(s["status"] in (UNAVAILABLE, TIMEOUT)
                 for s in sources.values())
    if len(exact_verified) == 1 and len(primary) == 1:
        outcome = FOUND
    elif primary:
        outcome = AMBIGUOUS if len(primary) > 1 else FOUND
    else:
        outcome = INCOMPLETE if silent else NOT_FOUND
    return Discovery(typed, outcome, primary[:6], others, legal, sources,
                     time.monotonic() - began)


# ----------------------------------------------------------------- helpers

def _claim_str(claims: dict, prop: str, kind: str = "string") -> str:
    for c in claims.get(prop) or []:
        dv = ((c.get("mainsnak") or {}).get("datavalue") or {})
        v = dv.get("value")
        if kind == "item" and isinstance(v, dict):
            return str(v.get("id") or "")
        if kind == "time" and isinstance(v, dict):
            return str(v.get("time") or "")
        if isinstance(v, str):
            return v
    return ""


def _host(url: str) -> str:
    u = str(url or "").strip()
    if "://" not in u:
        u = "https://" + u
    h = (urllib.parse.urlparse(u).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def _same_host(a: str, b: str) -> bool:
    return _host(a) == _host(b)


def _title_case(name: str) -> str:
    """EDGAR spells entities "WORKIVA INC  (WK)"; show "Workiva Inc"."""
    name = re.sub(r"\s*\([A-Z0-9.\-, ]{1,24}\)\s*$", "", str(name or "")).strip()
    name = re.sub(r"\s*/[A-Za-z]{2,3}/\s*", " ", name).strip()
    words = name.split()
    if not any(w.isupper() and len(w) > 3 for w in words):
        return " ".join(w.capitalize() if w in ("INC", "CORP", "LTD") else w
                        for w in words)
    return " ".join(w.upper() if w in ("LLC", "PLC") else w.capitalize()
                    for w in words)


def _name_from_title(typed: str, title: str) -> str:
    for seg in _brand_segments(title, ""):
        if relation(typed, seg) == EXACT:
            return seg
    return typed
