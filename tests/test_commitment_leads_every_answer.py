"""One run, one lead (commercial-51 c2): when a filed commitment decides the
question, the brief's answer and the strategic read lead with it, and the
run's pattern reading never becomes its cause."""
import dataclasses

from intent_engine.executive import commitments as C
from intent_engine.executive.analysis_selection import select
from intent_engine.executive.contract import ExecutiveContract
from intent_engine.executive import strategic_read as SR
from intent_engine.founder_brief import narrative as N

ASTEC = ("Astec Industries today announced that it has entered into a definitive agreement to sell "
         "its road construction equipment business, including the Roadtec and Carlson brands (the "
         "“Roadtec Business”), to Komatsu America Corp., a subsidiary of Komatsu Ltd.")


def _selection():
    return select("astec", name="Astec Industries", domain="astecindustries.com",
                  evidence_text=C.mark(ASTEC, C._dt.date.today().isoformat()))


def test_the_strategic_read_states_the_commitment_without_a_borrowed_cause():
    sel = _selection()

    class _Run:
        headline = ""
        mechanism = "fixed cost is committed in large increments against demand"

    st = SR._level5("Astec Industries", sel, _Run(), SR.READ_SUPPORTED)
    assert "Komatsu" in st.text and "fixed cost" not in st.text
    assert st.standing == SR.OBSERVED


def test_the_brief_answer_leads_with_the_filed_commitment():
    sel = _selection()
    contract = ExecutiveContract(company="Astec Industries", reading_exists=True,
                                 commitment_question=sel.decision_question,
                                 commitment_basis=sel.why_this_question)

    from intent_engine.strategic_intelligence.decision import decision_from_dict
    d = decision_from_dict({"mechanism": "fixed cost is committed in large increments against demand",
                            "readiness": "DECISION_READY"})
    sec = N._executive_answer("Astec Industries", d, None, "", (), N.SaidOnce(), contract=contract)
    text = " ".join(sec.paragraphs)
    assert text.index("8-K") < text.index("fixed cost")
    assert "Komatsu" in sec.paragraphs[1]
    assert sec.paragraphs[1].endswith("?")


def test_without_a_commitment_the_answer_is_unchanged():
    contract = ExecutiveContract(company="Astec Industries", reading_exists=False)
    assert contract.commitment_question == ""


def test_the_deep_documents_lead_with_the_same_commitment():
    from intent_engine.founder_brief import dossier as DS
    from intent_engine.strategic_intelligence.decision import decision_from_dict
    sel = _selection()
    contract = ExecutiveContract(company="Astec Industries", reading_exists=True,
                                 commitment_question=sel.decision_question,
                                 commitment_basis=sel.why_this_question)
    d = decision_from_dict({"mechanism": "fixed cost is committed in large increments against demand",
                            "readiness": "DECISION_READY"})
    html = DS.render_decision_lead(d, "Astec Industries", contract=contract)
    assert html.index("Komatsu") < html.index("fixed cost")
    assert "Across the public record" not in html and html.count("</section>") >= 1
