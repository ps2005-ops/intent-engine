"""Company economic exposure map: how a measured condition reaches THIS company.

WHY THIS EXISTS
---------------
MEASURED 2026-11-28 (prospect-98, 70 development companies): the economic
layer attached ONE sentence per business-model class -- every software
company read "rates set the discount rate on customers' own investment cases"
-- and 37 of 70 companies' own records cleared no decision archetype at all.
The economy was real; its connection to the company was a class default.

This map connects an economic VARIABLE the engine measures to a relationship
the company's OWN record states, with the sentence quoted. Each exposure is:

    external development -> economic variable -> company relationship
    -> transmission -> business consequence -> assumption it tests

WHAT IT MAY NOT DO
------------------
* An exposure exists only when the company's own material carries at least
  TWO distinct phrases of the relationship (one phrase is a coincidence -- the
  same gate the decision evidence uses). The matched sentence is returned so a
  reader can check it.
* "Observed" means the relationship is in the company's record; it never
  means the size of the effect is known. No coefficient, revenue share or
  probability is produced: there is no internal data to estimate one from.
* A variable the engine does not measure (enterprise cloud spending, security
  budgets) is labelled UNMEASURED, never silently treated as measured.
* A company's product DOMAIN is not its own exposure. A procurement-software
  vendor's pages say "supplier" because that is what its CUSTOMERS manage;
  that is mapped as customer-budget demand, never as the vendor facing a
  supply-chain decision (the false positive the decision lexicon makes).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, List, Sequence, Tuple

CONTRACT = "exposure_map.v1"

#: The founder-side join's own kind->channel table (one definition).
try:
    from intent_engine.external_intel.founder_economy import (
        KIND_CHANNEL as _KIND_CHANNEL)
except Exception:                                           # noqa: BLE001
    _KIND_CHANNEL = {}

OBSERVED = "OBSERVED_IN_COMPANY_RECORD"
#: The engine measures the channel this exposure transmits through.
MEASURED = "MEASURED"
UNMEASURED = "UNMEASURED_BY_THIS_ENGINE"
MIN_PHRASES = 2


@dataclass(frozen=True)
class ExposureSpec:
    key: str
    variable: str                 # the economic quantity
    channel: str                  # engine channel id, or "" when unmeasured
    relationship: str             # how this company stands to the variable
    phrases: Tuple[str, ...]      # first-party wording that evidences it
    transmission: str
    consequence: str
    assumption: str               # the management assumption it tests
    direction: str
    horizon: str
    conditions: str
    falsifier: str
    missing: str
    models: Tuple[str, ...] = ()  # business-model classes it applies to; () = any
    #: Distinct phrases required. CUSTOMER-DOMAIN exposures need more: a vendor
    #: whose customers ARE that function uses the vocabulary pervasively, while
    #: one use-case blog post (FalkorDB's "supply chain database guide",
    #: Writer's finance article) carries two or three phrases and is not one.
    min_phrases: int = 2
    #: The economic-state KIND this exposure joins in `founder_economy`
    #: (KIND_CHANNEL). "" where the engine publishes no such series -- that
    #: exposure is then UNMEASURED and says so, never silently measured.
    econ_kind: str = ""


_SOFTWARE = ("SUBSCRIPTION_SOFTWARE",)
_SERVICES = ("PEOPLE_OR_ROUTE_BASED_SERVICES",)

SPECS: Tuple[ExposureSpec, ...] = (
    ExposureSpec(
        "usage_priced_compute", "enterprise cloud and compute consumption", "",
        "revenue is priced on customer usage, so it moves with how much customers run",
        ("usage-based", "usage based", "consumption-based", "consumption based",
         "pay-as-you-go", "pay as you go", "per query", "metered", "usage pricing"),
        "a customer that cuts cloud spend reduces workloads, and usage-priced revenue falls with it inside the contract term",
        "net revenue retention and expansion move before bookings do",
        "that existing customers will keep growing the workloads they run",
        "revenue follows customer workload volume", "weeks to one quarter",
        "requires customers to be cost-cutting at the workload level, not only freezing new projects",
        "usage per customer holding or rising while customers report cloud cost optimisation",
        "usage per customer and expansion rate (internal data)", _SOFTWARE),
    ExposureSpec(
        "hyperscaler_channel", "hyperscaler marketplace and partner channel", "",
        "a material part of distribution runs through cloud marketplaces or hyperscaler partners",
        ("aws marketplace", "azure marketplace", "google cloud marketplace",
         "aws partner", "microsoft partner", "google cloud partner", "co-sell"),
        "marketplace terms and committed-spend drawdowns decide how customers buy, so platform policy reaches revenue directly",
        "deal timing and take-rate follow the platform's incentives",
        "that the platforms will keep promoting rather than competing with the product",
        "channel-dependent", "one to four quarters",
        "requires a meaningful share of deals to transact through the marketplace",
        "marketplace share of new bookings falling without a revenue effect",
        "share of bookings through each marketplace (internal data)", _SOFTWARE),
    ExposureSpec(
        "startup_customer_financing", "venture and growth financing conditions", "MARKET_RATE",
        "a material part of the customer base is early-stage or small companies",
        ("for startups", "startups and", "small businesses", "small and medium",
         "smb", "smbs", "growing companies", "early-stage companies"),
        "tighter funding conditions cut the budgets of venture-funded customers first and lift their failure rate",
        "logo churn and down-sell concentrate in the smallest customers",
        "that small-customer cohorts retain like enterprise ones",
        "financing tightens -> small-customer churn rises", "one to three quarters",
        "requires the rate move to reach venture funding volumes",
        "small-customer churn flat through a funding contraction",
        "churn and contraction by customer size (internal data)", econ_kind="financial_conditions"),
    ExposureSpec(
        "international_revenue", "exchange rates", "CURRENCY",
        "the company sells and operates across currencies",
        ("emea", "apac", "latin america", "latam", "international customers",
         "global customers", "customers worldwide", "customers in over", "local currency",
         "countries"),
        "a stronger home currency lowers translated non-home revenue and makes local-currency prices dearer for overseas buyers",
        "reported growth diverges from constant-currency growth",
        "that overseas pricing can hold in local currency",
        "home currency up -> translated revenue down", "immediate for translation; quarters for pricing",
        "requires revenue billed in other currencies (a single-currency biller is not exposed this way)",
        "reported and constant-currency growth staying equal through a currency move",
        "revenue by billing currency (internal data)", econ_kind="fx_dxy"),
    ExposureSpec(
        "delivery_labour", "wages and the market for skilled delivery staff", "LABOR",
        "revenue is delivered by people, so their cost and availability set margin and capacity",
        ("consultants", "consulting", "engineers", "nearshore", "offshore", "delivery centers",
         "delivery centres", "talent", "billable", "managed services", "practitioners"),
        "wage growth above price growth compresses margin; a tight labour market caps how much work can be taken on",
        "utilisation and margin per engagement move before revenue does",
        "that rate cards can rise at least as fast as delivery wages",
        "wages up faster than rates -> margin down", "two to four quarters",
        "requires a large share of cost to be delivery headcount",
        "margin held through a period of wage growth above bill-rate growth",
        "utilisation, bill rates and delivery wage cost (internal data)", _SERVICES, econ_kind="wages"),
    ExposureSpec(
        "customer_procurement_budgets", "corporate procurement and supply-chain activity", "INDUSTRIAL_DEMAND",
        "the product serves customers' procurement or supply-chain functions (the customers' domain, not the vendor's own supply chain)",
        ("procurement", "sourcing", "supplier", "suppliers", "spend management", "purchase order",
         "supply chain", "inventory", "demand planning", "tariff"),
        "when trade costs or supply disruption rise, customers' need to control spend rises while their budgets tighten: demand for the product can strengthen even as purchasing slows",
        "pipeline mix shifts toward cost-control use cases",
        "that cost pressure on customers raises rather than delays demand",
        "ambiguous: need up, budgets down", "one to three quarters",
        "requires customers' cost pressure to be large enough to justify new software",
        "deal cycles lengthening while cost-control demand is reported rising",
        "win rate and cycle length by use case (internal data)", _SOFTWARE, min_phrases=4, econ_kind="industrial_production"),
    ExposureSpec(
        "customer_finance_budgets", "corporate planning cycles and financing costs", "MARKET_RATE",
        "the product serves the finance function (planning, close, billing or cash)",
        ("fp&a", "cfo", "budgeting", "forecasting", "financial planning", "close process",
         "cash flow", "accounts receivable", "revenue recognition", "financial close"),
        "higher financing costs make cash and forecast accuracy a board priority, which raises the value of finance software while discretionary IT is cut",
        "finance-led purchases hold up better than other software in a downturn",
        "that the finance function keeps budget when other software is cut",
        "rates up -> finance-software priority up", "one to two quarters",
        "requires buyers to be finance leaders with their own budget",
        "finance-software deal volume falling as fast as other software in a rate rise",
        "pipeline by buyer function (internal data)", _SOFTWARE, min_phrases=4, econ_kind="policy_rate"),
    ExposureSpec(
        "public_sector_demand", "public-sector budgets and appropriations", "",
        "a material part of demand comes from government buyers",
        ("public sector", "government", "federal", "state and local", "fedramp", "defense",
         "department of"),
        "appropriations timing and fiscal tightening move deal timing, not only deal count",
        "quarterly bookings become lumpy around budget cycles",
        "that public-sector demand is as steady as commercial demand",
        "fiscal tightening -> delayed awards", "two to six quarters",
        "requires government buyers to be a material share of revenue",
        "public-sector bookings steady through a budget impasse",
        "public-sector share of bookings (internal data)", min_phrases=3),
    ExposureSpec(
        "compliance_driven_demand", "regulatory requirements on customers", "",
        "purchases are driven by customers' compliance obligations",
        ("compliance requirements", "regulatory requirements", "regulators", "nis2", "dora",
         "sec rule", "sec cybersecurity", "cmmc", "fedramp", "ai act", "audit readiness",
         "regulatory change"),
        "a new obligation pulls demand forward to its deadline; a relaxed one removes the forcing date",
        "bookings cluster around regulatory deadlines",
        "that compliance deadlines will keep forcing purchases on schedule",
        "new obligation -> demand pulled forward", "to the deadline",
        "requires the obligation to name controls the product supplies",
        "no bookings clustering around a major deadline",
        "bookings tagged by regulatory driver (internal data)", _SOFTWARE, min_phrases=3),
)


# --- PHYSICAL ECONOMY (commercial-51, 2026-12-04) ---------------------------
# MEASURED on the 2026-12-04 baseline: the nine specs above are software or
# services relationships, so a manufacturer, distributor, carrier or food
# producer could only ever read "international revenue" or nothing. Each spec
# below joins ONE measured physical series (one econ kind, one channel label)
# and fires only on the company's own wording. The direction text is the
# company-level reading; the class-level sign in `company_profile` still
# decides whether a move may change a recommendation.
_MAKERS = ("DESIGN_AND_MANUFACTURE", "MANUFACTURE_AND_AFTERMARKET", "COMMODITY_PRODUCER")
_PHYSICAL = _MAKERS + ("BRANDED_CONSUMER", "SCALE_RETAIL",
                       "PEOPLE_OR_ROUTE_BASED_SERVICES", "CONTRACTED_OR_RATE_BASE_ASSETS")

SPECS = SPECS + (
    ExposureSpec(
        "residential_construction_demand", "US housing starts", "",
        "a material part of demand comes from new homes and residential repair and remodel",
        ("residential construction", "new home construction", "housing starts", "homebuilders",
         "home builders", "single-family", "single family", "repair and remodel",
         "repair and remodeling", "r&r", "residential new construction", "housing market"),
        "starts set new-construction volume a few months ahead of product shipment; remodel demand follows existing-home turnover and household finances instead",
        "unit volume into new construction moves with starts; remodel volume moves with turnover",
        "that residential volume will recover on the schedule management has guided",
        "starts down -> new-construction volume down", "one to three quarters",
        "requires new construction (not repair and remodel) to be a material share of sales",
        "shipments into residential holding up through a fall in starts",
        "sales split new construction vs repair and remodel, by channel (internal data)",
        _MAKERS, econ_kind="housing"),
    ExposureSpec(
        "nonresidential_construction_demand", "US nonresidential construction spending", "",
        "a material part of demand comes from commercial, institutional or infrastructure construction",
        ("nonresidential", "non-residential", "commercial construction", "infrastructure",
         "highway", "bridges", "road construction", "public works", "data center", "data centers",
         "warehouses", "institutional construction", "concrete construction"),
        "construction put in place pulls product through contractors and distributors; projects are let months ahead, so spending leads shipments",
        "order rate and backlog in project-driven lines",
        "that project demand stays strong enough to carry pricing and capacity",
        "construction spending down -> project orders down", "two to four quarters",
        "requires project-driven sales to be a material share (not maintenance replacement)",
        "orders and backlog rising while nonresidential spending falls",
        "orders and backlog by end market (internal data)", _MAKERS, econ_kind="construction"),
    ExposureSpec(
        "industrial_capex_orders", "US core capital-goods orders", "",
        "the company sells capital equipment, or components for it, whose purchase customers can defer",
        ("capital equipment", "machine tools", "capital spending", "capital expenditures by our customers",
         "order intake", "book-to-bill", "book to bill", "orders", "backlog",
         "original equipment manufacturers", "oem customers", "equipment demand"),
        "customers defer equipment purchases first when demand or credit tightens, so orders fall before revenue and backlog cushions the first quarters",
        "orders and book-to-bill turn before revenue does",
        "that order intake will recover before backlog runs down",
        "core capex orders down -> order intake down", "one to three quarters",
        "requires a material share of revenue to be new equipment rather than parts and service",
        "order intake rising while core capital-goods orders fall",
        "orders, backlog and the parts/service share of revenue (internal data)",
        _MAKERS, min_phrases=3, econ_kind="business_investment"),
    ExposureSpec(
        "factory_activity_mro", "US capacity utilisation", "",
        "demand follows customers' plant activity: maintenance, repair and operating supplies, calibration or service",
        ("maintenance, repair", "mro", "plant maintenance", "industrial customers",
         "calibration", "repair services", "pumps", "bearings", "rotating equipment",
         "manufacturing facilities", "process industries", "industrial production"),
        "running plants consume parts and service in proportion to hours run; idle capacity defers maintenance and replacement",
        "same-site sales move with customers' operating rates",
        "that recurring maintenance demand is insulated from the industrial cycle",
        "utilisation down -> MRO and service volume down", "zero to two quarters",
        "requires the recurring, usage-driven share of sales to be material",
        "same-site MRO sales growing while utilisation falls",
        "sales by customer industry and recurring vs project share (internal data)",
        _PHYSICAL, econ_kind="capacity_utilisation"),
    ExposureSpec(
        "steel_input_cost", "US steel mill product prices", "",
        "steel is a material purchased input",
        ("steel prices", "steel costs", "price of steel", "cost of steel", "wire rod",
         "hot-rolled", "hot rolled", "steel coil", "steel scrap", "carbon steel",
         "steel tariffs", "section 232", "raw material costs", "steel"),
        "a steel price move reaches cost of goods after the inventory on hand is used; price increases or surcharges recover it with a lag, or not at all under fixed-price contracts",
        "gross margin compresses in the lag between input cost and selling price",
        "that price increases will keep pace with steel costs",
        "steel up -> margin squeezed until pricing catches up", "one to three quarters",
        "requires steel to be a material share of cost and pricing to lag",
        "gross margin holding through a steel price rise without announced price increases",
        "steel content per unit, inventory days and contract pricing terms (internal data)",
        _MAKERS + ("SCALE_RETAIL",), min_phrases=3, econ_kind="commodity_steel"),
    ExposureSpec(
        "aluminium_input_cost", "US aluminium mill shape prices", "",
        "aluminium is a material purchased input",
        ("aluminum prices", "aluminum costs", "cost of aluminum", "aluminum extrusion",
         "aluminum extrusions", "aluminum ingot", "midwest premium", "aluminum tariffs", "aluminum"),
        "aluminium cost passes into cost of goods after inventory turns; contracts with metal pass-through recover it, others do not",
        "gross margin in aluminium-intensive lines",
        "that metal costs are passed through to customers",
        "aluminium up -> margin squeezed where not passed through", "one to three quarters",
        "requires aluminium to be a material share of cost",
        "margin holding through an aluminium price rise without pass-through clauses",
        "aluminium content and pass-through share of contracts (internal data)",
        _MAKERS, min_phrases=3, econ_kind="commodity_aluminium"),
    ExposureSpec(
        "resin_input_cost", "US plastics material and resin prices", "",
        "plastic resin is a material purchased input",
        ("resin prices", "resin costs", "cost of resin", "resins", "polyethylene",
         "polypropylene", "hdpe", "thermoplastic", "thermoset", "plastic resin", "raw material costs"),
        "resin follows petrochemical feedstock prices into cost of goods; index-based customer pricing recovers it with a lag",
        "gross margin in molded and fabricated product lines",
        "that resin costs are recovered through pricing or index clauses",
        "resin up -> margin squeezed until repriced", "one to two quarters",
        "requires resin to be a material share of cost",
        "margin unchanged through a resin price rise with no index pricing",
        "resin cost per unit and index-pricing coverage (internal data)",
        _MAKERS, min_phrases=3, econ_kind="commodity_resin"),
    ExposureSpec(
        "chemical_input_price", "US industrial chemical prices", "",
        "the company buys, formulates or distributes industrial chemicals",
        ("caustic soda", "sulfuric acid", "bulk chemicals", "commodity chemicals", "chlorine",
         "chemical prices", "chemical distribution", "water treatment chemicals", "industrial chemicals"),
        "a distributor's revenue rises with chemical prices while its margin per unit depends on how fast it reprices inventory; a formulator's cost rises with them",
        "revenue and gross margin per unit move in opposite directions in the lag",
        "that pricing tracks the chemical cost cycle in both directions",
        "ambiguous: revenue up, unit margin squeezed in the lag", "one to two quarters",
        "requires commodity chemicals to be a material share of sales or cost",
        "revenue and margin both unaffected by a large chemical price move",
        "volume vs price contribution and inventory days (internal data)",
        _PHYSICAL, min_phrases=2, econ_kind="commodity_chemicals"),
    ExposureSpec(
        "diesel_fuel_cost", "US diesel price", "",
        "diesel fuel is a material operating cost, partly recovered through fuel surcharges",
        ("fuel surcharge", "fuel surcharges", "diesel", "fuel costs", "fuel prices",
         "cost of fuel", "fuel expense", "price of fuel"),
        "a diesel move reaches operating cost at once and surcharge revenue a week or more later; the unrecovered part (empty miles, idle time) hits margin",
        "operating ratio moves with the unrecovered share of fuel",
        "that fuel surcharges recover the cost of fuel",
        "ambiguous: cost up, surcharge revenue up with a lag", "weeks",
        "requires fuel to be a material operating cost",
        "operating ratio unchanged through a large diesel move",
        "fuel cost net of surcharge revenue and empty-mile share (internal data)",
        _PHYSICAL, econ_kind="diesel"),
    ExposureSpec(
        "truckload_rates_carrier", "US long-distance truckload rates", "",
        "the company sells truckload capacity, so the market rate per mile is its price",
        ("truckload", "spot market", "contract rates", "rate per mile", "revenue per tractor",
         "dry van", "freight rates", "loaded mile", "freight market", "rates per total mile",
         "temperature-controlled", "refrigerated"),
        "spot rates reprice at once; contract rates follow at renewal, so a rate move reaches revenue per tractor over two to four quarters",
        "revenue per tractor and operating ratio",
        "that contract rates will rise in the next bid cycle",
        "truckload rates down -> revenue per tractor down", "zero to four quarters",
        "requires asset-based truckload to be a material share of revenue",
        "revenue per tractor rising while market truckload rates fall",
        "rate per loaded mile by contract vs spot and renewal calendar (internal data)",
        ("PEOPLE_OR_ROUTE_BASED_SERVICES",), min_phrases=3, econ_kind="freight_rates"),
    ExposureSpec(
        "freight_volume_carrier", "US freight shipment volumes", "",
        "the company's revenue depends on how many loads shippers tender",
        ("freight volumes", "freight volume", "tonnage", "loads", "shipments", "freight demand",
         "freight recession", "tendered", "load volumes", "utilization of our tractors"),
        "fewer tendered loads mean more empty miles and idle tractors, which raise cost per mile before revenue falls",
        "loaded miles per tractor and utilisation",
        "that volume will return before the fleet must be resized",
        "shipments down -> utilisation down", "zero to two quarters",
        "requires the company to carry freight itself (asset-based)",
        "utilisation rising while freight shipments fall",
        "loaded miles per tractor and tender acceptance (internal data)",
        ("PEOPLE_OR_ROUTE_BASED_SERVICES",), min_phrases=3, econ_kind="freight_volume"),
    ExposureSpec(
        "farm_economy_customers", "US farm product prices", "",
        "a material part of customers are farmers or growers whose income follows crop and livestock prices",
        ("farmers", "growers", "farm income", "crop prices", "commodity prices", "agricultural",
         "agriculture", "irrigation", "row crop", "row crops", "planting", "grain"),
        "farm income follows crop prices, and farmers defer equipment and input purchases when income falls",
        "equipment orders and input volumes move with farm income, with a season's lag",
        "that grower demand will recover with crop prices",
        "farm prices down -> grower spending down", "one to three seasons",
        "requires agricultural customers to be a material share of sales",
        "agricultural sales rising while farm prices and incomes fall",
        "sales by end market and region, dealer inventory (internal data)",
        _PHYSICAL, min_phrases=3, econ_kind="commodity_ags"),
    ExposureSpec(
        "heavy_truck_cycle", "US heavy truck sales", "",
        "demand is tied to the commercial vehicle cycle (new trucks, parts and service)",
        ("class 8", "heavy-duty trucks", "heavy duty trucks", "commercial vehicle", "commercial vehicles",
         "heavy truck", "medium-duty", "medium duty", "truck orders", "commercial truck"),
        "fleet replacement follows freight earnings and financing cost; new-truck sales swing harder than parts and service, which follow the miles the installed fleet runs",
        "new-unit sales and OEM build rates swing; aftermarket follows the installed base",
        "that the replacement cycle and aftermarket will carry the business through the downturn",
        "heavy truck sales down -> new-unit revenue down", "one to three quarters",
        "requires commercial vehicles to be a material end market",
        "new-unit revenue rising while heavy truck sales fall",
        "new vs aftermarket revenue and OEM build schedules (internal data)",
        _PHYSICAL, min_phrases=2, econ_kind="heavy_truck_demand"),
    ExposureSpec(
        "food_price_pass_through", "US food-at-home prices", "",
        "the company sells packaged food or beverages through grocery and mass retailers",
        ("grocery", "retailers", "club stores", "mass merchandisers", "convenience stores",
         "price increases", "pricing actions", "promotional", "private label", "consumers",
         "supermarkets", "volume"),
        "food-at-home inflation shows how much shelf pricing retailers and shoppers are absorbing; when it cools, further price increases meet volume loss and private-label substitution",
        "price/mix versus volume contribution to sales",
        "that price increases will hold without losing volume",
        "ambiguous: higher shelf prices lift sales value and pressure volume", "two to four quarters",
        "requires the products to be sold through retail at shelf prices",
        "volume holding while pricing is taken above food-at-home inflation",
        "price/mix vs volume by retailer and channel, promotional elasticity (internal data)",
        ("BRANDED_CONSUMER", "SCALE_RETAIL", "COMMODITY_PRODUCER"), min_phrases=3, econ_kind="food_prices"),
    ExposureSpec(
        "mortgage_rate_housing", "US 30-year mortgage rate", "",
        "demand depends on home purchases or homeowners' willingness to finance improvements",
        ("mortgage rates", "interest rates", "housing affordability", "existing home sales",
         "home sales", "homeowners", "home improvement", "remodeling activity"),
        "mortgage rates set affordability and existing-home turnover, which drives repair and remodel spending on doors, windows and fixtures",
        "repair and remodel volume follows turnover with a lag",
        "that lower rates will unlock housing turnover",
        "mortgage rates up -> turnover and remodel volume down", "two to four quarters",
        "requires residential demand to be a material share of sales",
        "remodel volume rising while mortgage rates rise and turnover falls",
        "sales into repair and remodel vs new construction (internal data)",
        _MAKERS, min_phrases=3, econ_kind="mortgage_rate"),
)

@dataclass(frozen=True)
class Exposure:
    key: str
    variable: str
    channel: str
    measurement: str
    relationship: str
    phrases: Tuple[str, ...]
    evidence: Tuple[str, ...]
    transmission: str
    consequence: str
    assumption: str
    direction: str
    horizon: str
    conditions: str
    falsifier: str
    missing: str
    status: str = OBSERVED

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _says(text: str, phrase: str) -> bool:
    if phrase not in text:
        return False
    return bool(re.search(r"(?<![0-9a-z])" + re.escape(phrase) + r"(?![0-9a-z])", text))


#: A sentence boundary needs the next word to START a sentence, and the full
#: stop not to close an abbreviation. MEASURED 2026-12-04 (commercial-51 c1):
#: "the U.S. and Canada including home improvement retailers" was split after
#: "U.S." and quoted to the reader as "and Canada including ...", a broken span
#: on three companies' Full Analysis.
_ABBREVIATION = re.compile(
    r"(?:\b[A-Z]|\b(?:Inc|Co|Corp|Ltd|No|Nos|vs|etc|Mr|Ms|Dr|St|Jr|Sr|e\.g|i\.e))\.$")


def _sentences(text: str) -> list:
    """Split at full stops that end a sentence, not an abbreviation."""
    pieces = re.split(r"(?<=[.!?])\s+", text)
    out = []
    for piece in pieces:
        if out and (_ABBREVIATION.search(out[-1]) or piece[:1].islower()):
            out[-1] = out[-1] + " " + piece
        else:
            out.append(piece)
    return out


def _sentences_with(raw: str, phrases: Sequence[str], limit: int = 2) -> Tuple[str, ...]:
    out = []
    for s in _sentences(" ".join(raw.split())):
        low = s.lower()
        if s[:1].islower():
            continue                      # a fragment is never quoted as a sentence
        if 40 <= len(s) <= 400 and any(_says(low, p) for p in phrases):
            out.append(s)
            if len(out) >= limit:
                break
    return tuple(out)


def econ_kinds(emap: dict) -> tuple:
    """The economic-state kinds this company's evidenced exposures join."""
    by_key = {spec.key: spec.econ_kind for spec in SPECS}
    return tuple(dict.fromkeys(by_key.get(e["key"], "") for e in
                               (emap or {}).get("exposures", ()) if by_key.get(e["key"])))


def build(own_texts: Iterable[str], *, business_model_class: str = "",
          measured_channels: Iterable[str] = ()) -> dict:
    """The exposure map for one company. Never raises.

    `own_texts` are documents the company AUTHORED (its pages, its filings);
    third-party text is excluded on purpose -- an exposure is a fact about the
    company's own relationship to a variable.
    """
    raw = " ".join(t for t in own_texts if t)
    text = " ".join(raw.lower().split())
    channels = {str(c or "").split(":")[-1].upper() for c in measured_channels if c}
    out: List[Exposure] = []
    if len(text) >= 200:
        for spec in SPECS:
            if spec.models and business_model_class not in spec.models:
                continue
            hits = tuple(sorted({p for p in spec.phrases if _says(text, p)}))
            if len(hits) < max(MIN_PHRASES, spec.min_phrases):
                continue
            measurement = (MEASURED if spec.econ_kind and (
                               spec.channel in channels or
                               _KIND_CHANNEL.get(spec.econ_kind, "") in channels)
                           else UNMEASURED)
            out.append(Exposure(
                key=spec.key, variable=spec.variable, channel=spec.channel,
                measurement=measurement, relationship=spec.relationship,
                phrases=hits[:6], evidence=_sentences_with(raw, hits),
                transmission=spec.transmission, consequence=spec.consequence,
                assumption=spec.assumption, direction=spec.direction,
                horizon=spec.horizon, conditions=spec.conditions,
                falsifier=spec.falsifier, missing=spec.missing))
    out.sort(key=lambda e: (e.measurement != MEASURED, -len(e.phrases)))
    return {"contract": CONTRACT, "business_model_class": business_model_class,
            "measured_channels": sorted(channels),
            "exposures": [e.as_dict() for e in out],
            "state": "EXPOSURES_OBSERVED" if out else "NO_EXPOSURE_EVIDENCED",
            "limitation": ("Each exposure is a relationship stated in the company's own "
                           "material; its size is not known without internal data, and "
                           "none is estimated.")}
