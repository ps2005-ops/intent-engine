"""Registrant names as an executive types and reads them (commercial-51, 2026-12-04).

Measured on the baseline server: "Jeld Wen" found nothing, "John B. Sanfilippo &
Son" found nothing, and the companies that WERE offered read "Columbus Mckinnon",
"J&j Snack Foods", "Ufp Technologies", "Rush Enterprises Tx", "GLOBAL INDUSTRIAL".
"""
import pytest

from intent_engine.company_ingestion import suggest as S


@pytest.mark.parametrize("title, shown", [
    ("COLUMBUS MCKINNON CORP", "Columbus McKinnon Corp"),
    ("J&J SNACK FOODS CORP", "J&J Snack Foods Corp"),
    ("UFP TECHNOLOGIES INC", "UFP Technologies Inc"),
    ("RUSH ENTERPRISES INC \\TX\\", "Rush Enterprises Inc"),
    ("RUSH ENTERPRISES INC TX", "Rush Enterprises Inc"),
    ("GLOBAL INDUSTRIAL Co", "Global Industrial Co"),
    ("DXP ENTERPRISES INC", "DXP Enterprises Inc"),
    ("COCA-COLA CO", "Coca-Cola Co"),
    # correctly cased titles are never re-cased
    ("JELD-WEN Holding, Inc.", "JELD-WEN Holding, Inc."),
    ("Vale S.A.", "Vale S.A."),
    # ordinary words are not mistaken for acronyms
    ("THE NEW YORK TIMES CO", "The New York Times Co"),
    ("BIG LOTS INC", "Big Lots Inc"),
    ("HAWKINS INC", "Hawkins Inc"),
])
def test_an_edgar_title_reads_as_the_company_writes_it(title, shown):
    assert S._readable(title) == shown


@pytest.mark.parametrize("typed, name", [
    ("Jeld Wen", "JELD-WEN Holding, Inc."),
    ("jeldwen", "JELD-WEN Holding, Inc."),
    ("JELD-WEN", "JELD-WEN Holding, Inc."),
    ("John B. Sanfilippo & Son", "SANFILIPPO JOHN B & SON INC"),
    ("John B Sanfilippo", "SANFILIPPO JOHN B & SON INC"),
    ("Coca Cola", "COCA-COLA CO"),
])
def test_the_spelling_an_executive_types_finds_the_registrant(typed, name):
    assert S._match(typed, name) is not None


@pytest.mark.parametrize("typed, name", [
    ("ufptech", "UFP TECHNOLOGIES INC"),        # a compact form that stops mid-word
    ("John Smith", "SANFILIPPO JOHN B & SON INC"),  # one shared common word is not a name
])
def test_loosening_does_not_make_coincidences_into_matches(typed, name):
    assert S._match(typed, name) is None


def test_a_hyphen_split_query_still_uses_the_index():
    # "t-mobile" splits into a one-letter word; the bucket must come from "mobile"
    words = S._words("t-mobile")
    assert words == ["t", "mobile"]
    key = next((w[:2] for w in words if len(w) >= 2), "")
    assert key == "mo"
