"""Customer-safe provenance: where a claim came from, and who said it.

WHAT THIS IS
------------
A SANITIZED PROJECTION of documents already retrieved and already classified
by `independence`. It is not a second provenance store, and it computes no
lineage of its own -- two definitions of "independent" in one system is a
defect this codebase has already shipped and repaired twice.

WHY IT IS A PROJECTION AND NOT A COPY
-------------------------------------
The dossier withholds internal reference ids by design, and that is correct:
`source_id`, run ids and graph node ids are storage identity, not evidence.
But withholding the ids is not a reason to withhold the EVIDENCE, and a
product that cannot show a buyer where a claim came from is asking to be
taken on faith. So this carries the publicly checkable facts -- title, URL,
author, host, subject, dates, a bounded passage -- and never the identifiers.

THE ATTRIBUTION WALL (§10)
--------------------------
    HOST     who served the bytes
    AUTHOR   who wrote them
    SUBJECT  who they are about

Cloudflare's 10-K is hosted by the SEC, authored by Cloudflare, and about
Cloudflare. Presenting that as "independent government confirmation" is the
exact false claim this system published live, and the three fields are kept
apart here so no surface can collapse them again by accident.

ABSENCE IS A STATE (§13)
------------------------
An empty list must never read as "no evidence existed". The five states below
separate "we have it", "it exists and you may not see it", "we never had it",
"we had it and the source is gone", and "the question does not apply".
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Sequence

from intent_engine.adaptive.spans import (
    drop_rendering_artefacts, elide, end_on_an_idea,
    trim_to_word,
)
from intent_engine.company_ingestion import independence as IND
from intent_engine.company_ingestion import relevance as _REL

CONTRACT = "claim_provenance.v1"

# --- visibility states (closed) ---------------------------------------------
PROVENANCE_AVAILABLE = "PROVENANCE_AVAILABLE"
PROVENANCE_WITHHELD_PRIVATE = "PROVENANCE_WITHHELD_PRIVATE"
PROVENANCE_UNAVAILABLE = "PROVENANCE_UNAVAILABLE"
PROVENANCE_SOURCE_GONE = "PROVENANCE_SOURCE_GONE"
PROVENANCE_NOT_APPLICABLE = "PROVENANCE_NOT_APPLICABLE"

VISIBILITY_STATES = (PROVENANCE_AVAILABLE, PROVENANCE_WITHHELD_PRIVATE,
                     PROVENANCE_UNAVAILABLE, PROVENANCE_SOURCE_GONE,
                     PROVENANCE_NOT_APPLICABLE)

#: Source classes that are the company talking about itself. `competitor` and
#: `customer_voice` are NOT here: those documents are company-published too,
#: but published by a DIFFERENT company, which is the whole point.
_SELF_CLASSES = frozenset({"company_owned", "executive_statement",
                           "investor_material"})

#: The longest passage a dossier will carry. Long enough to show the sentence
#: a claim rests on, short enough that the dossier is a citation rather than a
#: republication of somebody's copyrighted page.
MAX_PASSAGE = 320

#: §16 -- what a reader is told, per lineage. The enum stays underneath; this
#: is what appears on the page, because "REGULATOR_OR_PRIMARY_FILING" tells a
#: CEO nothing and "a filing the company wrote itself" tells them everything.
_PLAIN = {
    IND.COMPANY_SELF_REPORT: "The company's own account of itself",
    IND.REGULATOR_OR_PRIMARY_FILING: "A regulatory filing written by a "
                                     "third party",
    IND.INDEPENDENT_EXTERNAL_SOURCE: "Third-party reporting",
    IND.SAME_ORIGIN: "Another document from a source already counted",
    IND.SAME_DOCUMENT: "A duplicate of a document already counted",
    IND.DERIVED_REPUBLICATION: "A republication of a document already counted",
    IND.UNKNOWN_LINEAGE: "A source whose origin could not be established",
}

#: The sentence for the case the product got wrong in production.
_SELF_FILING_PLAIN = "A filing the company wrote about itself, hosted by the "
_SELF_FILING_HOSTS = {"sec.gov": "SEC", "sedarplus.ca": "SEDAR+",
                      "sedar.com": "SEDAR"}


def _provenance_id(row: dict, document: dict) -> str:
    """Stable, and derived from CONTENT rather than from storage identity.

    Deriving it from `source_id` would export an internal id under a new
    name, which is the leak this projection exists to avoid.
    """
    basis = (str(document.get("content_hash") or "")
             or str(row.get("url") or "") or str(row.get("index")))
    return "prv_" + hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]


def _passage(document: dict) -> str:
    """A bounded excerpt, preferring the description the publisher wrote.

    TWO CUTS, NEITHER BY GRAMMAR. `text[:MAX_PASSAGE]` is arithmetic: it can
    end mid-word, which is the defect `trim_to_word` exists to prevent, and
    this producer never called it. And the budget is not the only way a
    fragment arrives -- measured live on Netskope at 591041b0, this passage
    was 148 characters against a 320-character budget, so nothing here
    truncated it and the evidence page still printed

        "...My job combines the usual CISO responsibilities alongside
         daily self and"

    because the publisher's own meta description ended on the conjunction.
    Both paths now end on an idea: the over-budget one through
    `trim_to_word`, the already-short one through `elide`, which marks the
    cut only when it makes one.
    """
    # A FILING'S FIRST CHARACTERS ARE ITS COVER PAGE. MEASURED 2026-11-28
    # (prospect-98 round 8): evidence rows quoted "(Mark One). ANNUAL REPORT
    # PURSUANT TO SECTION 13 OR 15(d)..." and "UNITED STATES SECURITIES AND
    # EXCHANGE COMMISSION" -- the same words on every 10-K, so the same
    # sentence printed under several sources. The substance is found by
    # POSITION (`filing_sections.best_excerpt`), the way the report already
    # quotes filings; a filing with no findable section falls through.
    if document.get("filing") or "/Archives/edgar/" in str(
            document.get("final_url") or document.get("original_url") or ""):
        try:
            from intent_engine.strategic_intelligence.filing_sections import (
                best_excerpt)
            excerpt, _label = best_excerpt(
                str(document.get("text_content") or ""),
                form=str(document.get("form") or ""))
        except Exception:                                   # noqa: BLE001
            excerpt = ""
        excerpt = " ".join(excerpt.split())
        if len(excerpt) >= 40:
            excerpt = (trim_to_word(excerpt, MAX_PASSAGE)
                       if len(excerpt) > MAX_PASSAGE else elide(excerpt))
        # IT MUST STAND AS A QUOTATION. MEASURED 2026-11-28 (previous-universe
        # regression, Emerson Electric): a Watsco 10-K excerpt began "and its
        # subsidiaries (collectively, Watsco...)" -- the section start dropped
        # the company name that opened the sentence. `spans.is_quotable` is the
        # rule every other quoting path uses; an excerpt that fails it falls
        # through to the page's own description below.
        from intent_engine.adaptive.spans import is_quotable as _quotable
        if len(excerpt) >= 40 and _quotable(excerpt):
            return excerpt
    for key in ("meta_description", "text_content"):
        text = " ".join(str(document.get(key) or "").split())
        # WHAT A BROWSER PRODUCED IS NOT WHAT A PUBLISHER SAID. Coveo's
        # citation at d1c9beae was, in its entirety, "Loading. x Sorry to
        # interrupt. CSS Error. Refresh." -- a Salesforce Community shell
        # scraped before client-side rendering replaced it -- printed under
        # the heading "Discusses the company directly".
        text = drop_rendering_artefacts(text)
        if len(text) >= 40:
            if len(text) > MAX_PASSAGE:
                return trim_to_word(text, MAX_PASSAGE)
            # Inside the budget this producer cut nothing, so an
            # ellipsis here would be a claim about text that is whole.
            # It is marked only when the joining-word rule had to
            # remove something the publisher had already cut.
            return text if end_on_an_idea(text) == text else elide(text)
    return ""


def _plain_label(row: dict, *, self_authored: bool, host: str) -> str:
    """What kind of source this is, in a sentence a CEO can act on.

    THE FILING BRANCHES COME FIRST, both of them. Lineage answers "does this
    add an independent observation"; it does not answer "what IS this". Live
    output labelled a third party's 10-K "Third-party reporting", because its
    lineage is INDEPENDENT_EXTERNAL_SOURCE and that is the phrase mapped to
    it -- but a sworn annual report is not journalism, and a buyer weighing
    the evidence needs the difference.
    """
    if row.get("is_filing"):
        regulator = next(
            (name for suffix, name in _SELF_FILING_HOSTS.items()
             if host == suffix or host.endswith("." + suffix)), "the regulator")
        if self_authored:
            return _SELF_FILING_PLAIN + regulator
        return f"A regulatory filing written by another company, hosted by " \
               f"the {regulator}" if regulator != "the regulator" else \
               "A regulatory filing written by another company"
    return _PLAIN.get(row.get("lineage", ""), "A source of unstated kind")


def project(documents: Sequence[dict], *, subject_filers=(),
            subject_domain: str = "", subject_name: str = "",
            aliases: Sequence[str] = ()) -> Dict[str, Any]:
    """One sanitized provenance record per retrieved document.

    Takes the SAME subject identification `independence.assess` takes, and
    passes it straight through, so the two can never disagree about whether a
    document is the subject's own.
    """
    if not documents:
        return {"contract": CONTRACT, "state": PROVENANCE_UNAVAILABLE,
                "reason": "no documents were retrieved for this company, so "
                          "there is nothing to attribute",
                "records": []}

    rows = IND.classify(documents, subject_filers=subject_filers,
                        subject_domain=subject_domain,
                        subject_name=subject_name, aliases=aliases)
    records: List[dict] = []
    for row, document in zip(rows, documents):
        url = str(row.get("url") or "")
        host = IND._host(url)
        self_authored = IND.subject_authored(
            document, subject_filers=subject_filers,
            subject_domain=subject_domain)
        # A document with no class recorded is not "company owned by default"
        # -- guessing here is how an unknown becomes corroboration upstream.
        source_class = str(row.get("source_class") or "")
        if not self_authored and source_class in _SELF_CLASSES and not url:
            self_authored = False

        filing = bool(document.get("filing")) or IND._is_primary_filing(
            document)
        enriched = dict(row, is_filing=filing)
        author = _author_of(document, host=host, url=url,
                            self_authored=self_authored,
                            subject_name=subject_name)
        records.append({
            "provenance_id": _provenance_id(row, document),
            "title": str(document.get("title") or "").strip(),
            "url": url,
            # THE THREE THAT MUST NOT COLLAPSE.
            "author": author,
            "host": host,
            "subject": subject_name or subject_domain,
            "self_authored": self_authored,
            "source_class": source_class,
            "evidence_type": "FILING" if filing else "WEB_DOCUMENT",
            "published_at": str(document.get("published_at") or ""),
            "retrieved_at": str(document.get("retrieved_at")
                                or document.get("known_at") or ""),
            "freshness": str(document.get("freshness") or ""),
            "lineage": row.get("lineage", ""),
            "independence_bearing": bool(row.get("independence_bearing")),
            # INDEPENDENCE AND RELEVANCE ARE REPORTED SEPARATELY. A reader
            # told a source was set aside must be able to see that it WAS an
            # independent voice, and why it still did not count.
            "independent_voice": bool(row.get("independent_voice")),
            "relevance": row.get("relevance", ""),
            "relevance_reason": row.get("relevance_reason", ""),
            "relevance_statement": _REL.plain_statement(
                {"state": row.get("relevance", "")}),
            "origin_group": row.get("origin_family", ""),
            "passage": _passage(document),
            "plain_statement": _plain_label(
                enriched, self_authored=self_authored, host=host),
            "visibility": (PROVENANCE_AVAILABLE if url
                           else PROVENANCE_WITHHELD_PRIVATE),
        })
    return {"contract": CONTRACT, "state": PROVENANCE_AVAILABLE,
            "reason": "", "records": records}


def _author_of(document: dict, *, host: str, url: str, self_authored: bool,
               subject_name: str) -> str:
    """Who WROTE it, never who served it.

    Reading the host here is the defect: it made every SEC-hosted document
    "SEC", which is how a company's own annual report came to look like
    government confirmation of that company.
    """
    stated = str(document.get("author") or document.get("publisher") or "")
    if stated.strip():
        return stated.strip()
    if self_authored and subject_name:
        return subject_name
    filer = IND.filing_author(url)
    if filer:
        return f"SEC filer {filer}"
    return host or ""


def for_claim(projection: dict, claim_refs: Sequence[str]) -> dict:
    """The subset of a projection supporting one claim (§14).

    An empty result is NOT_APPLICABLE rather than an empty bibliography: a
    claim that cites nothing has a different problem from a claim whose
    citations are withheld, and one empty list cannot say both.
    """
    if not isinstance(projection, dict) or not projection.get("records"):
        return {"contract": CONTRACT, "state": PROVENANCE_UNAVAILABLE,
                "reason": (projection or {}).get("reason", ""), "records": []}
    wanted = {str(r) for r in (claim_refs or ()) if str(r)}
    if not wanted:
        return {"contract": CONTRACT, "state": PROVENANCE_NOT_APPLICABLE,
                "reason": "this statement does not rest on a retrieved "
                          "document",
                "records": []}
    chosen = [r for r in projection["records"]
              if r["provenance_id"] in wanted]
    if not chosen:
        return {"contract": CONTRACT, "state": PROVENANCE_UNAVAILABLE,
                "reason": "the sources behind this statement are not in this "
                          "dossier",
                "records": []}
    return {"contract": CONTRACT, "state": PROVENANCE_AVAILABLE,
            "reason": "", "records": chosen}
