"""A filed resource commitment decides the decision question (commercial-51).

Sentences are quoted from the companies' own 8-K exhibits (public SEC filings,
read 2026-12-04). The controls are what make the properties falsifiable: an
undated mention, an expired filing and a routine earnings release must decide
nothing, and the class template must survive where nothing was filed.
"""
import pytest

from intent_engine.company_ingestion.service import _subject_evidence_text
from intent_engine.executive import commitments as C

TODAY = "2026-12-04"
ASTEC = ("KNOXVILLE, Tenn. (November 12, 2026) - Astec Industries, Inc. (Nasdaq: ASTE) "
         "(“Astec” or the “Company”) today announced that it has entered into a "
         "definitive agreement to sell its road construction equipment business, including the "
         "Roadtec and Carlson brands (the “Roadtec Business”), to Komatsu America Corp., a "
         "subsidiary of Komatsu Ltd. The transaction is expected to close in 2027.")
GIBRALTAR = ("Gibraltar Industries, Inc., a leading manufacturer, today announced that it has entered "
             "into an agreement to sell its Infrastructure business, D.S. Brown, to Saint-Gobain for "
             "$208 million in cash, subject to customary post-closing adjustments.")
CMCO = ("Columbus McKinnon Corporation announced today that it has completed its acquisition (the "
        "“Acquisition”) of Kito Crosby Limited (“Kito Crosby”) from funds managed by KKR. "
        "Columbus McKinnon announced on February 10, 2025, that it had entered into a definitive "
        "agreement to acquire Kito Crosby.")
TRANSCAT = ("Transcat, a leader in calibration, today announced the appointment of Jaime Irick as "
            "President and Chief Executive Officer, effective March 29, 2026.")
LINDSAY = ("Lindsay has entered into a cooperation agreement with Vision One Fund, LP (collectively "
           "with its affiliates, “Vision One”).")
EARNINGS = "Astec Industries today reported results for the third quarter. Net sales rose 4%."


@pytest.mark.parametrize("text, filed, kind, obj, cp", [
    (ASTEC, "2026-11-12", C.DIVESTITURE, "road construction equipment business, including the Roadtec "
     "and Carlson brands", "Komatsu America Corp."),
    (GIBRALTAR, "2026-10-15", C.DIVESTITURE, "Infrastructure business, D.S. Brown", "Saint-Gobain"),
    (CMCO, "2026-02-04", C.ACQUISITION_COMPLETED, "Kito Crosby Limited", ""),
    (TRANSCAT, "2026-03-09", C.LEADERSHIP_CHANGE, "Jaime Irick", ""),
    (LINDSAY, "2026-11-05", C.ACTIVIST_AGREEMENT, "", "Vision One Fund"),
])
def test_the_commitment_is_read_from_the_filed_sentence(text, filed, kind, obj, cp):
    c = C.lead(C.mark(text, filed), today=TODAY)
    assert (c.kind, c.obj, c.counterparty) == (kind, obj, cp)
    assert c.filed == filed
    # quoted, never paraphrased -- only listing and defined-term furniture removed
    assert "Nasdaq" not in c.sentence and "“Company”" not in c.sentence


def test_a_completed_deal_outranks_the_recap_of_its_agreement():
    assert C.lead(C.mark(CMCO, "2026-02-04"), today=TODAY).kind == C.ACQUISITION_COMPLETED


def test_the_question_names_the_companys_own_transaction():
    q = C.question(C.lead(C.mark(ASTEC, "2026-11-12"), today=TODAY), "Astec Industries")
    assert "Roadtec and Carlson" in q and "Komatsu" in q and q.endswith("?")
    q2 = C.question(C.lead(C.mark(GIBRALTAR, "2026-10-15"), today=TODAY), "Gibraltar Industries")
    assert q != q2


@pytest.mark.parametrize("evidence", [
    ASTEC,                                          # unmarked: a mention, not a dated 8-K
    C.mark(ASTEC, "2025-10-01"),                    # outside the window
    C.mark(EARNINGS, "2026-11-05"),                 # a routine 8-K commits nothing
    C.mark(ASTEC, "2027-01-01"),                    # dated after "today": refused
])
def test_controls_decide_nothing(evidence):
    assert C.lead(evidence, today=TODAY) is None


def test_only_the_subjects_own_8k_is_marked():
    docs = [
        {"title": "SEC 8-K exhibit (2026-11-12)", "text_content": ASTEC,
         "final_url": "https://www.sec.gov/Archives/edgar/data/792987/1/ex99.htm",
         "source_class": "investor_material"},
        {"title": "SEC 8-K exhibit (2026-11-01)", "text_content": GIBRALTAR,
         "final_url": "https://www.sec.gov/Archives/edgar/data/912562/2/ex99.htm",
         "source_class": "investor_material"},
    ]
    text = _subject_evidence_text(docs, "792987")
    found = C.find(text, today=TODAY)
    assert [c.obj for c in found] == ["road construction equipment business, including the Roadtec "
                                      "and Carlson brands"]


def test_selection_uses_the_commitment_and_keeps_the_class_question_as_comparator():
    from intent_engine.executive.analysis_selection import select
    marked = C.mark(ASTEC, "2026-11-12")
    with_event = select("astec", name="Astec Industries", domain="astecindustries.com",
                        evidence_text=marked)
    without = select("astec", name="Astec Industries", domain="astecindustries.com",
                     evidence_text=EARNINGS)
    assert "Komatsu" in with_event.decision_question
    assert with_event.commitment["kind"] == C.DIVESTITURE
    assert "8-K" in with_event.why_this_question
    assert "Komatsu" not in without.decision_question and without.commitment == {}


def test_an_8k_is_marked_from_its_form_and_date_not_its_page_title():
    docs = [{"title": "exhibit991toformxfinalse", "form": "8-K", "filed": "2026-11-12",
             "text_content": ASTEC, "source_class": "investor_material",
             "final_url": "https://www.sec.gov/Archives/edgar/data/792987/3/ex991.htm"}]
    assert C.lead(_subject_evidence_text(docs, "792987"), today=TODAY).kind == C.DIVESTITURE
