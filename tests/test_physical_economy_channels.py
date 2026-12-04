"""Physical-economy channels (commercial-51): measured series reach the shared
state under their own kinds, and reach a company only through its own words.

The properties pinned here are the ones a wrong implementation would violate
silently: a figure dated earlier than it could be known; a steel price
published under copper; a resin exposure reading MEASURED because steel is; a
software company acquiring a trucking exposure; a consultancy acquiring a
freight mechanism through its business-model class.
"""
from intent_engine.executive import company_profile as CPF
from intent_engine.executive import exposure_map as XM
from intent_engine.external_intel import econ_decision as ED
from intent_engine.external_intel import founder_economy as FE
from intent_engine.market import econ_bridge as EB
from intent_engine.market import macro_ingest as MI
from intent_engine.market import macro_state as MS


def _csv(sid):
    if sid in ("GASDESW", "MORTGAGE30US"):
        return (f"observation_date,{sid}\n2026-10-27,6.30\n2026-11-03,6.10\n"
                "2026-11-24,5.50\n2026-11-30,5.47\n2026-12-01,5.40\n")
    return (f"observation_date,{sid}\n2026-08-01,100.0\n2026-09-01,101.0\n"
            "2026-10-01,103.0\n")


def _fetch(url):
    return _csv(url.split("id=")[1].split("&")[0])


def _obs(today="2026-12-04"):
    return MI.federal_reserve_physical(retrieved_at=today, fetcher=_fetch)


def test_every_physical_series_has_its_own_kind_and_vocabulary_kind():
    kinds = [k for k, *_ in MI.PHYSICAL_SERIES.values()]
    vocab = [EB.KIND_MAP[k] for k in kinds]
    # one series per kind: a second series would silently change the condition's identity
    assert len(set(kinds)) == len(kinds) and len(set(vocab)) == len(vocab)
    assert all(k in MS.STATE_KINDS for k in kinds)


def test_rejected_ids_are_not_used_under_a_wrong_label():
    # WPU102502 is copper/brass and WPU0721 plastic construction products
    # (read from their FRED pages); neither may stand for aluminium or resin.
    assert "WPU102502" not in MI.PHYSICAL_SERIES and "WPU0721" not in MI.PHYSICAL_SERIES
    assert MI.PHYSICAL_SERIES["WPU102501"][0] == MS.ALUMINUM_PRICE
    assert "Plastics Material and Resin" in MI.PHYSICAL_SERIES["PCU325211325211"][1]


def test_no_figure_is_dated_before_it_could_be_known():
    for o in _obs():
        assert o.published_at <= "2026-12-04"
        assert o.published_at >= o.reference_period
    # a monthly figure with a lag that ends after today is stamped with today, not dropped
    neworder = [o for o in _obs() if o.series_id == "FRED_NEWORDER"]
    assert neworder[-1].reference_period == "2026-10-01" and neworder[-1].published_at == "2026-12-04"
    # and on an earlier retrieval the October figure is not yet in the retrieval at all
    assert all(o.published_at <= "2026-11-10" for o in _obs("2026-11-10"))


def test_weekly_series_become_one_knowable_month_end_reading():
    on_dec3 = [o for o in _obs("2026-12-03") if o.series_id == "FRED_GASDESW"]
    # under a 3-day lag Dec 1 is knowable Dec 4, so on Dec 3 November's last is Nov 30
    assert [o.reference_period for o in on_dec3] == ["2026-10-27", "2026-11-30"]
    on_dec4 = [o for o in _obs("2026-12-04") if o.series_id == "FRED_GASDESW"]
    assert [o.reference_period for o in on_dec4] == ["2026-10-27", "2026-11-30", "2026-12-01"]


def test_bridge_publishes_each_under_its_own_vocabulary_kind():
    nodes = [EB.node_from_observation(o) for o in _obs()]
    assert all(n is not None for n in nodes)
    assert {"commodity_steel", "commodity_aluminium", "commodity_resin", "diesel",
            "freight_rates", "food_prices", "housing"} <= {n.kind for n in nodes}
    assert "commodity_copper" not in {n.kind for n in nodes}


def test_canada_is_not_tracked_for_us_only_physical_kinds():
    tracked = set(MS.TRACKED_CONDITIONS)
    assert (MS.US, MS.STEEL_PRICE) in tracked
    assert (MS.CA, MS.STEEL_PRICE) not in tracked


TRUCKER = (
    "We are a truckload carrier. Our revenue per tractor depends on contract rates and the "
    "spot market, and we recover diesel through fuel surcharge programs. Freight volumes and "
    "load volumes softened; fuel costs rose. Our dry van and temperature-controlled fleet "
    "runs loaded mile after loaded mile. Shipments fell during the freight recession. ") * 3
SAAS = (
    "Our platform helps dispatchers at trucking companies optimise loads and shipments, track "
    "fuel costs and diesel, and quote rate per mile on the spot market for truckload freight. ") * 3
STEEL_MAKER = (
    "We manufacture welded wire reinforcement from hot-rolled wire rod. Steel prices and the "
    "cost of steel are our largest raw material costs; section 232 steel tariffs affect wire rod. "
    "Demand comes from nonresidential construction, infrastructure, highway and bridges projects. ") * 3


def test_a_carrier_gets_freight_exposures_and_a_software_vendor_does_not():
    car = XM.build([TRUCKER], business_model_class="PEOPLE_OR_ROUTE_BASED_SERVICES")
    keys = {e["key"] for e in car["exposures"]}
    assert {"truckload_rates_carrier", "freight_volume_carrier", "diesel_fuel_cost"} <= keys
    soft = XM.build([SAAS], business_model_class="SUBSCRIPTION_SOFTWARE")
    assert not {e["key"] for e in soft["exposures"]} & {
        "truckload_rates_carrier", "freight_volume_carrier", "diesel_fuel_cost"}


def test_an_exposure_is_measured_only_when_its_own_quantity_is():
    only_steel = ["US:STEEL_PRICE"]
    emap = XM.build([STEEL_MAKER], business_model_class="DESIGN_AND_MANUFACTURE",
                    measured_channels=only_steel)
    by = {e["key"]: e["measurement"] for e in emap["exposures"]}
    assert by["steel_input_cost"] == XM.MEASURED
    assert by["nonresidential_construction_demand"] == XM.UNMEASURED
    labels = [v for k, v in FE.KIND_CHANNEL.items() if k in (
        "commodity_steel", "commodity_aluminium", "commodity_resin", "commodity_chemicals",
        "diesel", "freight_rates", "freight_volume", "food_prices", "housing", "construction")]
    assert len(set(labels)) == len(labels)


def test_one_phrase_is_a_coincidence_not_an_exposure():
    emap = XM.build(["We sell steel shelving to offices. " * 20],
                    business_model_class="DESIGN_AND_MANUFACTURE")
    assert "steel_input_cost" not in {e["key"] for e in emap["exposures"]}


def test_freight_has_a_mechanism_and_sign_only_for_carriers_class():
    assert ED.CHANNEL_OF["freight_rates"] == "FREIGHT"
    assert ("FREIGHT", "PEOPLE_OR_ROUTE_BASED_SERVICES") in CPF._TRANSMISSION
    assert CPF._ADVERSE_DIRECTION[("FREIGHT", "PEOPLE_OR_ROUTE_BASED_SERVICES")] == "DOWN"
    # the class also holds consultancies: no class-wide volume mechanism for it
    assert ("INDUSTRIAL_DEMAND", "PEOPLE_OR_ROUTE_BASED_SERVICES") not in CPF._TRANSMISSION
    assert ("INDUSTRIAL_DEMAND", "PEOPLE_OR_ROUTE_BASED_SERVICES") not in CPF._ADVERSE_DIRECTION


def test_diesel_for_a_carrier_is_read_but_never_decisive():
    # surcharges make the net sign two-sided: the pair must carry no sign
    assert ED.CHANNEL_OF["diesel"] == "COMMODITY"
    assert ("COMMODITY", "PEOPLE_OR_ROUTE_BASED_SERVICES") not in CPF._ADVERSE_DIRECTION


def test_every_physical_kind_has_a_channel_and_a_measured_label():
    for sid, (kind, *_r) in MI.PHYSICAL_SERIES.items():
        v = EB.KIND_MAP[kind]
        assert v in ED.CHANNEL_OF, v
        assert v in FE.KIND_CHANNEL, v


def test_an_abbreviation_does_not_end_the_quoted_sentence():
    # c1 2026-12-04: "the U.S. and Canada ..." was quoted as "and Canada ...",
    # a broken span on Gibraltar's, Quanex's and Twin Disc's Full Analysis.
    raw = ("We sell to customers in the U.S. and Canada including home improvement retailers, "
           "wholesalers and commercial growers of fruits and vegetables. Our farmers buy irrigation "
           "systems from dealers across the region.")
    quotes = XM._sentences_with(raw, ("growers", "farmers"))
    assert quotes[0].startswith("We sell to customers in the U.S. and Canada")
    assert not any(q[:1].islower() for q in quotes)
