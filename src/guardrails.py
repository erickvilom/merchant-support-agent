"""Guardrails: rules enforced by code, not only by the prompt.

1. redact_pii: removes card numbers, emails and phone numbers before text is sent
   to the model, written to logs or stored in a ticket.
2. enforce_grounding: an answer may only cite documents that the search tool
   actually returned in this conversation. Otherwise it is replaced by a refusal.
"""
import re

REFUSAL_EN = "I don't have that information in the support documentation."
REFUSAL_ES = "No tengo esa información en la documentación de soporte."

_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE = re.compile(r"(?<![\w+])(?:\+?52[ -]?)?\(?\d{2,3}\)?[ -]?\d{3,4}[ -]?\d{4}(?!\d)")  # 10-digit MX style


def luhn_valid(number: str) -> bool:
    """Checksum used by payment cards. Avoids redacting random long numbers."""
    digits = [int(d) for d in number][::-1]
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def redact_pii(text: str) -> str:
    def _card(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group())
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            return "[CARD REDACTED]"
        return match.group()

    text = _CARD_CANDIDATE.sub(_card, text)
    text = _EMAIL.sub("[EMAIL REDACTED]", text)
    text = _PHONE.sub("[PHONE REDACTED]", text)
    return text


def enforce_grounding(result: dict, retrieved_doc_ids: set, used_tools: set, language: str = "en") -> dict:
    """Return the result unchanged if it is grounded, or a refusal if it is not."""
    if not result.get("answered"):
        return result
    sources = set(result.get("sources", []))
    used_data_tool = "get_settlement_status" in used_tools or "create_support_ticket" in used_tools
    grounded = (sources and sources <= retrieved_doc_ids) or (not sources and used_data_tool)
    if grounded:
        return result
    return {
        "answered": False,
        "answer": REFUSAL_ES if language == "es" else REFUSAL_EN,
        "sources": [],
        "blocked_by_guardrail": True,
    }
