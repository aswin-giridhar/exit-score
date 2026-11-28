"""Probe definitions: what each computer-use agent is asked to find, and the shape it must answer in.

Each probe is one H Agents API session on a cloud browser. The agent reports *facts*
(route, clicks, obstacles, a verbatim quote); scoring.py turns facts into numbers.
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


def _none_to_list(v):
    """Agents sometimes send null for an empty list; that is 'nothing found', not a malformed answer."""
    if v is None:
        return []
    if isinstance(v, str):
        return [v] if v.strip() else []
    return v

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
    route: Route = Field(
        description=(
            "The EASIEST route that fully completes the task for a customer. Only choose online_self_serve or "
            "online_form if the task can actually be completed online; if it needs a call, chat or letter, pick "
            "that. Must agree with your summary."
        )
    )
    clicks_from_homepage: int = Field(description="Clicks/pages from the homepage to the page that explains or starts it.")
    requires_login: bool = Field(description="True if the customer must be logged in to do it.")
    obstacles: List[str] = Field(default_factory=list, description="Friction or dark patterns seen: hidden links, retention offers, phone-only, fees, notice periods, forced chatbot, etc.")
    steps: List[str] = Field(default_factory=list, description="The path you took, one short line per step.")
    evidence_url: str = Field(default="", description="URL of the page that states the answer.")
    key_quote: str = Field(default="", description="Verbatim sentence from that page stating the policy or route.")
    summary: str = Field(description="One-sentence plain-English verdict for a customer.")

    _lists = field_validator("obstacles", "steps", mode="before")(_none_to_list)

    @field_validator("evidence_url", "key_quote", mode="before")
    @classmethod
    def _none_to_str(cls, v):
        return "" if v is None else v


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

    @field_validator("review_url", mode="before")
    @classmethod
    def _none_to_str(cls, v):
        return "" if v is None else v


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
            "Go to https://uk.trustpilot.com/review/{domain} (if that page does not exist, search Trustpilot "
            "for {name}). Read the most recent 20 reviews (sort by most recent if possible). Count how many "
            "complain about cancelling, about returns/refunds, and about reaching support, and copy up to 3 "
            "short verbatim quotes about those topics."
        ),
    },
}


def build_task(probe_key: str, url: str, name: str, domain: str) -> str:
    p = PROBES[probe_key]
    return p["task"].format(url=url, name=name, domain=domain) + "\n\n" + GUARDRAILS
