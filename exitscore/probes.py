"""Probe definitions: what each computer-use agent is asked to find, and the shape it must answer in.

Each probe is one H Agents API session on a cloud browser. The agent reports *facts*
(route, clicks, obstacles, a verbatim quote); scoring.py turns facts into numbers.
"""
from __future__ import annotations

import re
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


def _none_to_list(v):
    """Agents sometimes send null for an empty list; that is 'nothing found', not a malformed answer."""
    if v is None:
        return []
    if isinstance(v, str):
        return [v] if v.strip() else []
    return v


def _safe_url(v):
    """Agents read untrusted pages: only keep plain http(s) links (no javascript:, data:, etc.)."""
    if not isinstance(v, str):
        return ""
    v = v.strip()
    return v if re.match(r"^https?://[^\s\"'<>]+$", v, re.I) else ""


Route = Literal[
    "online_self_serve",  # a button/flow the customer can complete themselves
    "online_form",        # a web form that a human processes
    "live_chat",          # live chat with a person on the company's own site
    "social_media",       # Facebook Messenger, X, Instagram DMs
    "email",
    "phone",
    "post",
    "in_person",
    "not_found",
]


class ExitFinding(BaseModel):
    """Answer schema for the cancel / returns / human probes."""

    found: bool = Field(description="True if you found how a customer does this.")
    online_possible: bool = Field(
        description=(
            "Yes/no: can a customer FULLY complete this on the website or app by themselves, without phoning, "
            "chatting with an agent, emailing or writing a letter? Answer false if any of those is required."
        )
    )
    channels: List[str] = Field(
        default_factory=list,
        description=(
            "Every channel the site offers for this. Use only: online_self_serve, online_form, live_chat, "
            "social_media, email, phone, post, in_person."
        ),
    )
    not_applicable: bool = Field(
        default=False,
        description="True only if this question does not apply to this company at all (e.g. returns for a pure streaming subscription with nothing to send back).",
    )
    refund_available: Optional[bool] = Field(
        default=None,
        description="Returns/refunds only: does the customer actually get money back in normal cases? false if the policy says payments are non-refundable. null if not relevant.",
    )
    clicks_from_homepage: int = Field(description="Fewest clicks/pages from the homepage to the page that explains or starts it (the shortest path, not your exploration).")
    requires_login: bool = Field(description="True if the customer must be logged in to do it.")
    obstacles: List[str] = Field(default_factory=list, description="Friction or dark patterns seen: hidden links, retention offers, phone-only, fees, notice periods, forced chatbot, etc.")
    steps: List[str] = Field(default_factory=list, description="The path you took, one short line per step.")
    evidence_url: str = Field(default="", description="URL of the page that states the answer.")
    key_quote: str = Field(default="", description="Verbatim sentence from that page stating the policy or route.")
    summary: str = Field(description="One-sentence plain-English verdict for a customer.")

    _lists = field_validator("obstacles", "steps", "channels", mode="before")(_none_to_list)

    @field_validator("key_quote", mode="before")
    @classmethod
    def _none_to_str(cls, v):
        return "" if v is None else v

    @field_validator("channels", mode="after")
    @classmethod
    def _known_channels(cls, v):
        known = set(Route.__args__) - {"not_found"}
        return [c.strip().lower() for c in v if isinstance(c, str) and c.strip().lower() in known]

    _url = field_validator("evidence_url", mode="before")(lambda v: _safe_url(v))


class ReviewFinding(BaseModel):
    """Answer schema for the reviews probe."""

    source: str = Field(description="Review site used, e.g. Trustpilot.")
    rating: Optional[float] = Field(default=None, description="Overall star rating out of 5, if shown.")
    review_count: Optional[int] = Field(default=None, description="Total number of reviews, if shown.")
    sampled: int = Field(description="How many recent reviews you actually read.")
    complaints_cancel: int = Field(description="Of those sampled, how many complain about cancelling / getting out of a contract.")
    complaints_refund: int = Field(description="Of those sampled, how many complain about returns or refunds.")
    complaints_contact: int = Field(description="Of those sampled, how many complain about reaching a human / support.")
    quotes: List[str] = Field(default_factory=list, description="Up to 3 short verbatim quotes from reviews about exiting, refunds or support.")
    review_url: str = Field(default="")
    summary: str = Field(description="One-sentence summary of what customers actually experienced.")

    _lists = field_validator("quotes", mode="before")(_none_to_list)

    _url = field_validator("review_url", mode="before")(lambda v: _safe_url(v))


GUARDRAILS = (
    "Rules: Do NOT log in, create an account, enter personal data, start a purchase, "
    "submit any form, or start a live chat. Read-only research. Accept/close cookie banners. "
    "If the site blocks you, say so in obstacles and answer with what you could see. "
    "Count every click or page you needed from the homepage."
)

PROBES = {
    "cancel": {
        "title": "Can I leave?",
        "icon": "door",
        "schema": ExitFinding,
        "task": (
            "Starting from {url}, find out how a customer CANCELS a subscription, membership or contract "
            "with {name} (or closes their account if there is no subscription). Look in the footer, help centre, "
            "FAQ and account pages. Note whether it can be done online or needs phone/chat/post, any notice "
            "period or fee, and any retention tricks."
        ),
    },
    "returns": {
        "title": "Can I send it back?",
        "icon": "box",
        "schema": ExitFinding,
        "task": (
            "Starting from {url}, find {name}'s returns and refunds policy. How many days do customers have, "
            "who pays return postage, are there restocking fees or exclusions, and how is a return started "
            "(online portal, form, email, phone)?"
        ),
    },
    "human": {
        "title": "Can I reach a human?",
        "icon": "person",
        "schema": ExitFinding,
        "task": (
            "Starting from {url}, find the fastest way for a customer to reach a HUMAN at {name}: a phone "
            "number, live-chat with a person, or an email address. Note if the site hides contact details "
            "behind a chatbot, FAQ deflection, or a login."
        ),
    },
    "reviews": {
        "title": "What customers say",
        "icon": "star",
        "schema": ReviewFinding,
        "task": (
            "Search Trustpilot (https://uk.trustpilot.com/search?query={name}) for {name} and open the company "
            "profile with the MOST reviews; big brands often have several (e.g. a .co.uk and a .com page) and the "
            "busiest one is the real one. Report that page as review_url, with its star rating and review count. "
            "Read the most recent 20 reviews (sort by most recent if possible). Count how many "
            "complain about cancelling, about returns/refunds, and about reaching support, and copy up to 3 "
            "short verbatim quotes about those topics."
        ),
    },
}


def build_task(probe_key: str, url: str, name: str, domain: str) -> str:
    p = PROBES[probe_key]
    return p["task"].format(url=url, name=name, domain=domain) + "\n\n" + GUARDRAILS
