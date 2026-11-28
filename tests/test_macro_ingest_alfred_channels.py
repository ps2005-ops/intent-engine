"""Industrial production and the broad dollar reach the shared economic state
through the keyless ALFRED adapter, with availability assumed late, never early."""
from intent_engine.market import econ_bridge as EB
from intent_engine.market import macro_ingest as MI
from intent_engine.market import macro_state as MS

INDPRO = "observation_date,INDPRO\n2026-08-01,102.06\n2026-09-01,102.68\n2026-10-01,102.24\n"
DXY = ("observation_date,DTWEXBGS\n2026-10-30,121.9\n2026-10-31,122.1\n2026-11-18,123.1\n"
       "2026-11-20,123.6\n2026-11-25,123.9\n")


def _fetch(url):
    return INDPRO if "INDPRO" in url else DXY


def test_both_series_become_observations_with_conservative_availability():
    obs = MI.federal_reserve_alfred(retrieved_at="2026-11-28", fetcher=_fetch)
    ip = {o.reference_period: o for o in obs if o.state_kind == MS.INDUSTRIAL_PRODUCTION}
    fx = [o for o in obs if o.state_kind == MS.CURRENCY]
    # October INDPRO (released ~Nov 17) is knowable Nov 21 by our rule, never earlier
    assert ip["2026-10-01"].published_at == "2026-11-21"
    assert all(o.publication_basis == MS.ASSUMED_LAG for o in obs)
    # the daily dollar is one month-end level per month; Nov 25 is not knowable on Nov 28
    assert [o.reference_period for o in fx] == ["2026-10-31", "2026-11-20"]
    assert all(o.published_at <= "2026-11-28" for o in obs)


def test_the_bridge_publishes_them_under_the_shared_kinds():
    obs = MI.federal_reserve_alfred(retrieved_at="2026-11-28", fetcher=_fetch)
    kinds = {EB.node_from_observation(o).kind for o in obs}
    assert kinds == {"industrial_production", "fx_dxy"}


def test_an_injected_json_fetcher_never_lets_alfred_reach_the_network():
    calls = []
    out = MI.collect(retrieved_at="2026-11-28", only=("federal_reserve_alfred",),
                     fetcher=lambda url: calls.append(url) or {})
    assert calls == [] and out["observations"] == []
    assert out["failures"]["federal_reserve_alfred"].startswith("not attempted")


def test_a_failing_alfred_feed_does_not_fail_the_cycle():
    def boom(url):
        raise OSError("timeout")
    out = MI.collect(retrieved_at="2026-11-28", only=("federal_reserve_alfred",), csv_fetcher=boom)
    assert out["series_failed"] == ["federal_reserve_alfred"] and out["observations"] == []
