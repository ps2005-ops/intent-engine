"""Waiting in the queue must not be paid for in evidence.

MEASURED 2026-11-28 (previous-company regression on c5): four journeys
against one server -- one analysis at a time -- turned companies whose
discovery finds 2-4 independent origins alone into DISCOVERY_NOT_RUN /
INTERACTIVE_BUDGET_SPENT, because the research budget started at acceptance
and was spent in the queue. 11 of 12 recovered run one at a time.
"""
import pytest

from intent_engine.webapp.app import WebApp
from intent_engine.webapp.config import AppConfig


class _HeldPool:
    """Accepts work and runs it only when told: a worker that is busy."""

    def __init__(self):
        self.jobs = []

    def submit(self, fn, *a):
        self.jobs.append((fn, a))


@pytest.fixture
def app(tmp_path):
    a = WebApp(AppConfig(env="test", secret="s" * 40, demo_mode=True,
                         web_store_path=tmp_path / "w.jsonl",
                         fi_store_path=tmp_path / "fi.jsonl",
                         ci_store_path=tmp_path / "ci.jsonl"),
               resolver=False)
    a._analysis_pool = _HeldPool()
    return a


def test_a_queued_run_has_no_research_budget_running(app, monkeypatch):
    assert app._schedule_analysis("u1", "run-a")
    assert app._schedule_analysis("u1", "run-b")
    # both accepted, neither started: no budget exists for either yet
    assert "run-a" not in app._analysis_deadlines
    assert "run-b" not in app._analysis_deadlines
    # and the customer is told it is waiting, with the honest count
    assert app.queue_ahead("run-a") == 0
    assert app.queue_ahead("run-b") == 1


def test_the_budget_starts_when_the_worker_starts(app, monkeypatch):
    import time as _t
    from intent_engine.company_ingestion import deadline as D
    made = []
    real = D.Deadline.for_tier
    monkeypatch.setattr(D.Deadline, "for_tier",
                        classmethod(lambda cls, tier: made.append(_t.monotonic())
                                    or real(tier)))
    assert app._schedule_analysis("u1", "run-a")
    accepted = _t.monotonic()
    _t.sleep(0.2)                                 # it waits its turn
    stop = RuntimeError("stop after the budget is created")

    def halt(*_a, **_k):
        raise stop
    monkeypatch.setattr(app.ci, "run_meta", halt)
    fn, args = app._analysis_pool.jobs[0]
    try:
        fn(*args)
    except RuntimeError:
        pass
    assert made and made[0] - accepted >= 0.2, "the budget began in the queue"
    assert app._analysis_queue_wait["run-a"] >= 0.2
    assert app.queue_ahead("run-a") is None       # no longer waiting


def test_the_customer_wait_still_counts_the_queue(app):
    """The waiting timer reads `accepted`, which is unchanged."""
    import inspect
    src = inspect.getsource(WebApp._schedule_analysis)
    assert 'mark_lifecycle(run_id, "accepted")' in src
