"""Once the market engine publishes the dollar and industrial production
(branch econ/channels-fx-indpro), a company whose OWN material evidences the
matching exposure receives the measured channel; one that does not, does not."""
from types import SimpleNamespace as NS

from intent_engine.executive import exposure_map as XM
from intent_engine.external_intel import founder_economy as FE

GLOBAL = ("Netstock serves customers in over 40 countries across EMEA, APAC and Latin America, "
          "billing international customers in local currency. ") * 3
PROCURE = ("Our platform runs procurement, sourcing and supplier onboarding, and connects "
           "demand planning to inventory and spend management for manufacturers. ") * 3


def _economy(*kinds):
    return NS(available=True, area="US", as_of="2026-11-28",
              conditions={k: {"known": True} for k in kinds})


def test_currency_and_industrial_demand_join_only_through_evidenced_exposure():
    kinds = XM.econ_kinds(XM.build([GLOBAL, PROCURE], business_model_class="SUBSCRIPTION_SOFTWARE"))
    assert "fx_dxy" in kinds and "industrial_production" in kinds
    block = FE.block(_economy("fx_dxy", "industrial_production"), kinds)
    assert "US:CURRENCY" in block["ids"] and "US:INDUSTRIAL_DEMAND" in block["ids"]


def test_today_without_those_series_they_stay_unmeasured():
    kinds = XM.econ_kinds(XM.build([GLOBAL, PROCURE], business_model_class="SUBSCRIPTION_SOFTWARE"))
    block = FE.block(_economy("treasury_10y", "wages"), kinds)
    assert "US:CURRENCY" not in block["ids"] and "US:INDUSTRIAL_DEMAND" not in block["ids"]


def test_a_company_without_the_exposure_never_receives_the_channel():
    block = FE.block(_economy("fx_dxy", "industrial_production"), ())
    assert block["ids"] == []
