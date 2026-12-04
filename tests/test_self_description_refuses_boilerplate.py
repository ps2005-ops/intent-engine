"""Boilerplate is not what a company IS (commercial-51 baseline, 2026-12-04).

Three executives would have read their company described as an equal-opportunity
employer, a product-liability defendant and a holding company. The filter must
refuse each AND keep looking: the real description was the next sentence."""
import pytest

from intent_engine.adaptive import profile as P

CASES = [
    ("Marten is an equal opportunity employer. Marten is a temperature-sensitive truckload "
     "carrier serving food and consumer packaged goods shippers.", "Marten", "truckload carrier"),
    ("Twin Disc is a defendant in certain product liability or related claims. Twin Disc is a "
     "leading designer of marine and heavy-duty off-highway power transmission equipment.",
     "Twin Disc", "power transmission"),
    ("Insteel is the parent holding company of two wholly-owned subsidiaries. Insteel is the "
     "nation's largest manufacturer of steel wire reinforcing products for concrete construction.",
     "Insteel", "steel wire reinforcing"),
]


@pytest.mark.parametrize("text, company, want", CASES)
def test_boilerplate_is_refused_and_the_real_description_is_found(text, company, want):
    said, _quote = P._self_description(text, company)
    assert want in said
    assert not P._NOT_A_BUSINESS.search(said)


def test_boilerplate_alone_yields_no_self_description():
    assert P._self_description("Marten is an equal opportunity employer. " * 3, "Marten") is None
