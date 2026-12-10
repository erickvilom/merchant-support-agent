"""The specialist agents. Each one has its own focus, its own documents and its own tools.

A specialist is not a different program: it is the same agent loop (src/agent.py)
run with a narrower system prompt, a smaller set of documents and only the tools it needs.
Narrow agents make fewer mistakes and are easier to test one by one.
"""

SPECIALISTS = {
    "disputes": {
        "description": "Chargebacks, disputes, refunds, voids, suspected fraud.",
        "focus": "You are the disputes specialist: chargebacks, refunds and voids.",
        "docs": ["chargebacks", "refunds", "seguridad-datos", "fees", "soporte-y-escalamiento"],
        "tools": ["search_docs", "create_support_ticket"],
    },
    "settlements": {
        "description": "Settlements (deposits), settlement status by ID, batch close, fees and rates.",
        "focus": "You are the settlements specialist: deposits, settlement status, batch close and fees.",
        "docs": ["settlements", "cierre-de-lote", "fees", "refunds"],
        "tools": ["search_docs", "get_settlement_status", "create_support_ticket"],
    },
    "terminals": {
        "description": "POS terminal setup, error codes, replacements, support hours and ticket priorities.",
        "focus": "You are the terminals specialist: setup, error codes, replacements and support.",
        "docs": ["terminal-setup", "cierre-de-lote", "soporte-y-escalamiento", "seguridad-datos"],
        "tools": ["search_docs", "create_support_ticket"],
    },
    "onboarding_online": {
        "description": "Merchant onboarding requirements, online payments, payment links, 3-D Secure, data security.",
        "focus": "You are the onboarding and online payments specialist.",
        "docs": ["alta-de-comercio", "pagos-en-linea", "seguridad-datos", "fees", "soporte-y-escalamiento"],
        "tools": ["search_docs", "create_support_ticket"],
    },
}

OUT_OF_SCOPE = "out_of_scope"
ROUTES = list(SPECIALISTS) + [OUT_OF_SCOPE]
