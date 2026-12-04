"""The resource commitment a company has just made, read from its own 8-K.

WHY THIS EXISTS (measured 2026-12-04, commercial-51 baseline)
------------------------------------------------------------
Fifty-one executive demos produced decision questions that were class
templates with the name substituted: about twenty received "what to charge,
and for what, without losing more <unit> than the price gains?" -- three
trucking companies among them -- and ten industrials "fixed cost is committed
in large increments against demand that arrives in small ones". Meanwhile the
companies had just made the commitments that actually define their next
decision, each filed on Form 8-K: Astec agreed to sell Roadtec and Carlson to
Komatsu, JELD-WEN exchanged its 2027 notes, Lindsay signed a cooperation
agreement with an activist, Myers sold Myers Tire Supply. A commitment is the
strongest company-specific fact a public record holds: dated, filed under
legal obligation, and about resources, not words.

WHAT IT DOES
------------
`find(evidence_text, company)` reads ONLY segments marked by
`service._subject_evidence_text` as the subject's own 8-K text (the CIK was
checked there, so a rival's deal can never become this company's) and
returns the commitments it can quote, newest first. `lead(...)` returns the
one that decides the question. `question(c, company)` states the decision the
commitment puts in front of management, naming the company's own object.

WHAT IT MAY NOT DO
------------------
* Paraphrase the commitment: the basis is the filed sentence, verbatim.
* Infer a commitment from a mention: "completed the acquisition of" in a
  five-year-old 10-K narrative is history, which is why only dated 8-K
  segments inside the event window are read.
* Invent a counterparty, a price or a synergy figure. Where the object cannot
  be read cleanly, the question names the kind of commitment, never a guess.
"""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass
from typing import Optional, Tuple

CONTRACT = "commitments.v1"

#: Written by `company_ingestion.service._subject_evidence_text` around each
#: of the subject's own 8-K documents.
MARK_OPEN = "[[SUBJECT_8K filed={date}]]"
_SEGMENT = re.compile(r"\[\[SUBJECT_8K filed=(\d{4}-\d{2}-\d{2})\]\](.*?)\[\[/SUBJECT_8K\]\]", re.S)
MARK_CLOSE = "[[/SUBJECT_8K]]"

#: How long a commitment stays the decision in front of management.
WINDOW_DAYS = 365

DIVESTITURE = "DIVESTITURE"
ACQUISITION_COMPLETED = "ACQUISITION_COMPLETED"
ACQUISITION_AGREED = "ACQUISITION_AGREED"
SUBJECT_ACQUIRED = "SUBJECT_ACQUIRED"
DEBT_RESTRUCTURING = "DEBT_RESTRUCTURING"
ACTIVIST_AGREEMENT = "ACTIVIST_AGREEMENT"
LEADERSHIP_CHANGE = "LEADERSHIP_CHANGE"

#: Which commitment decides the question when one filing carries several.
#: A completed deal outranks an agreement in the same filing: a closing press
#: release recaps the earlier agreement ("announced on February 10, 2025 that it
#: had entered into a definitive agreement to acquire Kito Crosby").
_PRIORITY = (SUBJECT_ACQUIRED, DIVESTITURE, ACQUISITION_COMPLETED,
             ACQUISITION_AGREED, DEBT_RESTRUCTURING, ACTIVIST_AGREEMENT,
             LEADERSHIP_CHANGE)

#: An object may carry an abbreviation ("D.S. Brown") or a short parenthetical
#: ("Myers Tire Supply (MTS) North America business").
_OBJ = r"([A-Z0-9](?:[^.;:()]|\.(?=\w)|(?<=\b[A-Z])\.\s?|\([^()]{0,40}\)){2,140}?)"
_PAREN = r"(?:\s*\([^()]{0,80}\))?"
_PATTERNS = (
    (SUBJECT_ACQUIRED, re.compile(
        r"(?:completion of|completed) (?:the|its) (?:previously announced )?(?:merger|acquisition)"
        r"[^.]{0,200}?(?:indirect |direct )?wholly[- ]owned subsidiary of " + _OBJ + r"(?=[.,;(]|\s+\()", re.I)),
    (DIVESTITURE, re.compile(
        r"(?:agreement|agreed) (?:to|for the) (?:sell|sale of) (?:its |the )?" + _OBJ + _PAREN +
        r",?\s+to\s+([A-Z][\w&' -]{2,60}?\.?)(?=,|;|\(|\s+for\b|\.\s+[A-Z]|\s+subject\b)", re.I)),
    (DIVESTITURE, re.compile(
        r"(?:completed|announced|completion of) the (?:sale|divestiture) of (?:its |the )?" + _OBJ +
        r"(?=[.,;(]|\s+to\b|\s+for\b)", re.I)),
    (ACQUISITION_AGREED, re.compile(
        r"(?:entered into|signed) (?:a|an) (?:definitive )?(?:agreement|merger agreement|"
        r"agreement and plan of merger) (?:to acquire|under which it will acquire) " + _OBJ +
        r"(?=[.,;(]|\s+for\b)", re.I)),
    (ACQUISITION_COMPLETED, re.compile(
        r"(?:completed|closed|completion of) (?:its|the) (?:previously announced )?acquisition"
        + _PAREN + r" of " + _OBJ + r"(?=[.,;(]|\s+for\b|\s+from\b|\s+pursuant\b)", re.I)),
    (ACQUISITION_COMPLETED, re.compile(
        r"(?:announced|announces) (?:that )?(?:the Company|it) (?:has )?acquired " + _OBJ +
        r"(?=[.,;(]|\s+for\b|\s+from\b)", re.I)),
    (DEBT_RESTRUCTURING, re.compile(
        r"\b(exchange offer|debt exchange|extend(?:ed|s|ing)? (?:its )?debt maturities|"
        r"new money (?:financing|offering)|consent solicitation|first lien term loan|"
        r"second lien term loan|credit and guaranty agreement)\b", re.I)),
    (ACTIVIST_AGREEMENT, re.compile(
        r"cooperation agreement (?:\(the [^)]*\) )?with ([A-Z][\w&.,' -]{2,60}?)(?=[.,;(]|\s+and\b)")),
    (LEADERSHIP_CHANGE, re.compile(
        r"(?:appointed|named|appoint|appoints|appointment of) ([A-Z][a-z]+(?: [A-Z]\.)? [A-Z][\w'-]+)(?: as)? (?:the Company's |its )?"
        r"(?:President and )?Chief Executive Officer")),
)


@dataclass(frozen=True)
class Commitment:
    kind: str
    filed: str            # 8-K filing date (ISO)
    sentence: str         # the filed sentence, verbatim
    obj: str = ""         # what was bought, sold, or who the counterparty is
    counterparty: str = ""

    def as_dict(self) -> dict:
        return {"contract": CONTRACT, "kind": self.kind, "filed": self.filed,
                "sentence": self.sentence, "object": self.obj,
                "counterparty": self.counterparty}


def mark(text: str, filed: str) -> str:
    """Wrap one of the subject's own 8-K texts so `find` can date it."""
    return f"{MARK_OPEN.format(date=filed)}\n{text}\n{MARK_CLOSE}"


_ABBREV_END = re.compile(r"(?:\b[A-Z]|\b(?:Mr|Ms|Mrs|Dr|Inc|Co|Corp|Ltd|No|St|Jr|Sr))\.$")


def _sentence_around(text: str, start: int, end: int) -> str:
    left = max(text.rfind(". ", 0, start), text.rfind("\n", 0, start))
    # "Mr. Washington's nomination" is not a sentence start (c3, Lindsay).
    while left > 0 and _ABBREV_END.search(text[max(0, left - 6):left + 1]):
        left = max(text.rfind(". ", 0, left), text.rfind("\n", 0, left))
    # A release with no sentence break before the deal (exhibit headers, a
    # dateline) would otherwise be quoted from its letterhead onward.
    if start - left > 220:
        left = text.find(" ", start - 220)
    right_candidates = [i for i in (text.find(". ", end), text.find("\n", end)) if i != -1]
    right = min(right_candidates) if right_candidates else len(text)
    return " ".join(text[left + 1:right + 1].split()).strip()


_DEFINED_TERM = re.compile(r"\s*\((?:collectively[^)]*|the |each, )?[\u201c\"][^)]{0,80}\)")
_LISTING = re.compile(r"\((?:NYSE|Nasdaq|NASDAQ)[^)]{0,30}\)\s*")


def _clean_quote(s: str) -> str:
    """The filed sentence without ticker and defined-term furniture.

    Removing a parenthetical never changes what the company said; it removes
    "(Nasdaq: ASTE) (\u201cAstec\u201d or the \u201cCompany\u201d)", which is how the
    first sentence of every release is written and how none should be read.
    """
    s = _LISTING.sub("", s)
    s = _DEFINED_TERM.sub("", s)
    s = re.sub(r"\s+([,.;])", r"\1", " ".join(s.split())).strip(" ,;-\u2013\u2014\u2022")
    if s and s[0].islower():
        s = "\u2026" + s
    return s


def _tidy(obj: str) -> str:
    obj = " ".join(str(obj or "").split()).strip(" ,;")
    obj = re.sub(r"^(?:all of the (?:issued and )?outstanding (?:membership interests|equity interests|"
                 r"shares|stock) (?:of|in) )", "", obj, flags=re.I)
    obj = re.sub(r",?\s*(?:a|an) [A-Z]?[a-z]+ (?:corporation|limited liability company|company)\b.*$",
                 "", obj)
    obj = re.sub(r"\s+pursuant to\b.*$", "", obj)
    obj = re.sub(r"\s*\((?:the )?[\u201c\"][^)]*\)\s*$", "", obj)      # trailing (the "Defined Term")
    return obj.strip(" ,;")


def find(evidence_text: str, *, today: str = "") -> Tuple[Commitment, ...]:
    """Every commitment quotable from the subject's dated 8-K segments, newest first."""
    today = today or _dt.date.today().isoformat()
    horizon = (_dt.date.fromisoformat(today) - _dt.timedelta(days=WINDOW_DAYS)).isoformat()
    out = []
    for m in _SEGMENT.finditer(str(evidence_text or "")):
        filed, body = m.group(1), m.group(2)
        if filed < horizon or filed > today:
            continue
        body = " ".join(body.split())
        seen = set()
        for kind, pattern in _PATTERNS:
            if kind in seen:
                continue
            hit = pattern.search(body)
            if not hit:
                continue
            seen.add(kind)
            groups = [g for g in hit.groups() if g] if hit.groups() else []
            obj = _tidy(groups[0]) if groups and kind != DEBT_RESTRUCTURING else ""
            cp = _tidy(groups[1]) if len(groups) > 1 else ""
            if kind in (SUBJECT_ACQUIRED, ACTIVIST_AGREEMENT):
                cp, obj = obj, ""
            sentence = _clean_quote(_sentence_around(body, hit.start(), hit.end()))
            if len(sentence) > 420:
                sentence = sentence[:417].rsplit(" ", 1)[0] + "..."
            out.append(Commitment(kind, filed, sentence, obj, cp))
    out.sort(key=lambda c: (c.filed, -_PRIORITY.index(c.kind)), reverse=True)
    return tuple(out)


def lead(evidence_text: str, *, today: str = "") -> Optional[Commitment]:
    found = find(evidence_text, today=today)
    if not found:
        return None
    newest = found[0].filed
    same_day = [c for c in found if c.filed == newest]
    return min(same_day, key=lambda c: _PRIORITY.index(c.kind))


def question(c: Commitment, company: str) -> str:
    """The decision this commitment puts in front of management."""
    name = company or "the company"
    obj = c.obj.replace(", including ", " (including ")
    if obj.count("(") > obj.count(")"):
        obj += ")"
    elif ", " in obj and "(" not in obj:
        head, _, tail = obj.partition(", ")
        obj = f"{head} ({tail})"                    # appositive: "business, D.S. Brown"
    if obj and (obj[0].islower() or obj.endswith(" business")) \
            and not obj.lower().startswith(("its ", "the ")):
        obj = "its " + obj
    if c.kind == SUBJECT_ACQUIRED:
        owner = c.counterparty or "its new owner"
        return (f"what {name}'s strategy and capital allocation become now that it is owned by "
                f"{owner} -- which of its own commitments the new owner keeps, and which it reopens?")
    if c.kind == DIVESTITURE:
        sold = obj or "the business it agreed to sell"
        if c.counterparty:
            sold += f" to {c.counterparty.rstrip('.')}"
        return (f"what the businesses {name} keeps must earn once the sale of {sold} is done, and "
                f"where the proceeds go -- debt, buybacks, or reinvestment in what remains?")
    if c.kind == ACQUISITION_AGREED:
        target = obj or "the business it agreed to buy"
        return (f"whether the agreed purchase of {target} still earns its price on today's demand "
                f"and financing conditions, before it closes?")
    if c.kind == ACQUISITION_COMPLETED:
        target = obj or "the business it bought"
        return (f"whether {target} is delivering what {name} paid for -- the margin, the "
                f"cross-selling and the cost savings its price assumed -- and what the next four "
                f"quarters of integration must show?")
    if c.kind == DEBT_RESTRUCTURING:
        return (f"how much room the new debt terms leave {name} to invest, and which investment it "
                f"defers to protect liquidity until its end markets recover?")
    if c.kind == ACTIVIST_AGREEMENT:
        who = c.counterparty or "its shareholder"
        return (f"which changes behind the cooperation agreement with {who} management adopts on its "
                f"own terms, and how it shows the board that its plan beats the alternative?")
    return (f"which commitments of the previous strategy the new chief executive keeps, and which "
            f"are reopened?")


def basis(c: Commitment, company: str) -> str:
    """Why this question, in one sentence that quotes the filing."""
    return (f"On {c.filed} {company or 'the company'} filed a current report (Form 8-K): "
            f"“{c.sentence.rstrip('.')}.” A filed resource commitment outranks a reading "
            f"inferred from the business model.")
