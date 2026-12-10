"""Unit tests that run without an API key:  python -m pytest -q"""
from src.guardrails import enforce_grounding, luhn_valid, redact_pii
from src.tools import create_support_ticket, get_settlement_status


def test_card_number_is_redacted():
    assert "[CARD REDACTED]" in redact_pii("card 4111 1111 1111 1111 please")


def test_random_long_number_is_not_redacted():
    # fails the Luhn check, so it is not a card number
    assert redact_pii("order 1234567890123") == "order 1234567890123"


def test_email_is_redacted():
    assert redact_pii("write to ana@example.com") == "write to [EMAIL REDACTED]"


def test_luhn():
    assert luhn_valid("4111111111111111")
    assert not luhn_valid("4111111111111112")


def test_ungrounded_answer_is_blocked():
    result = {"answered": True, "answer": "Loans are 5%.", "sources": ["loans"]}
    out = enforce_grounding(result, retrieved_doc_ids={"fees"}, used_tools={"search_docs"})
    assert out["answered"] is False and out["blocked_by_guardrail"]


def test_grounded_answer_passes():
    result = {"answered": True, "answer": "7 days.", "sources": ["chargebacks"]}
    assert enforce_grounding(result, {"chargebacks"}, {"search_docs"}) == result


def test_settlement_lookup():
    assert get_settlement_status("stl-1004")["status"] == "failed"
    assert "error" in get_settlement_status("STL-9999")


def test_ticket_redacts_card(tmp_path, monkeypatch):
    from src import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    t = create_support_ticket("M-1", "Customer card 4111111111111111 was charged twice", "urgent")
    assert "[CARD REDACTED]" in t["summary"] and t["priority"] == "medium"
