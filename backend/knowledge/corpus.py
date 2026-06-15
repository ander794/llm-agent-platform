"""Sample firm knowledge base.

Stands in for the documents a real platform would index from the firm's research
portal, policy wiki, product catalogue and compliance manuals. Each document is
split into paragraph-sized chunks by the store and made retrievable.

In production these would be ingested from the real systems (with permissions
carried through), not hard-coded.
"""
from __future__ import annotations

DOCUMENTS = [
    {
        "id": "house-view-2026q2",
        "title": "House View — Digital Assets (Q2 2026)",
        "category": "Research",
        "text": (
            "Our strategic stance on digital assets is constructive but selective. "
            "We favour large-cap Layer 1 assets with durable network demand and "
            "established liquidity over long-tail tokens.\n\n"
            "Bitcoin remains our core allocation and the benchmark for the asset class; "
            "we view it as a portfolio diversifier with high but improving volatility. "
            "Ethereum is our preferred smart-contract exposure on the back of staking yield "
            "and developer activity.\n\n"
            "We are cautious on meme assets and recommend capping aggregate meme exposure at "
            "5% of any digital-asset mandate. Concentration in a single token above 45% should "
            "be actively managed down."
        ),
    },
    {
        "id": "risk-policy-limits",
        "title": "Risk Policy — Position & Concentration Limits",
        "category": "Risk Policy",
        "text": (
            "Single-name concentration is capped at 25% of portfolio NAV for discretionary "
            "mandates. Positions approaching the limit must be flagged to the desk head.\n\n"
            "Aggregate exposure to any one sector or asset class is capped at 60% of NAV. "
            "Order size must not exceed 10% of the instrument's average daily volume (ADV) "
            "without prior approval.\n\n"
            "Portfolio one-day 95% Value-at-Risk should not exceed 5% of NAV for balanced "
            "mandates; breaches trigger a mandatory de-risking review within one business day."
        ),
    },
    {
        "id": "product-growth-mandate",
        "title": "Product — Discretionary Growth Mandate",
        "category": "Product",
        "text": (
            "The Growth mandate targets capital appreciation over a 5-year-plus horizon and "
            "accepts above-average volatility. It permits equities, digital assets and cash, "
            "with a strategic cash buffer of 5–15%.\n\n"
            "The mandate is suitable for clients with a high risk tolerance and no near-term "
            "liquidity needs. It is not suitable for capital-preservation objectives. "
            "Rebalancing is reviewed quarterly or on a material breach of allocation bands."
        ),
    },
    {
        "id": "compliance-restricted-mnpi",
        "title": "Compliance — Restricted List & MNPI Policy",
        "category": "Compliance",
        "text": (
            "The firm maintains a restricted list of instruments in which proprietary and "
            "discretionary trading is prohibited or limited. The list is reviewed weekly and "
            "may change without notice.\n\n"
            "Employees must never trade on the basis of material non-public information (MNPI). "
            "Any potential receipt of MNPI must be reported to Compliance immediately, and the "
            "relevant name added to the restricted list pending review.\n\n"
            "All client-facing communications must include the standard disclosure that the "
            "content is general information and not personalised investment advice."
        ),
    },
    {
        "id": "onboarding-suitability-kyc",
        "title": "Onboarding — Suitability & KYC",
        "category": "Onboarding",
        "text": (
            "Before any mandate is activated, the client must complete KYC verification and a "
            "suitability assessment capturing risk tolerance, investment objectives, time "
            "horizon and liquidity needs.\n\n"
            "A mandate may only be recommended where it is consistent with the documented "
            "suitability profile. Material changes in client circumstances require the "
            "suitability assessment to be refreshed."
        ),
    },
]
