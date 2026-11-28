"""Deterministic scoring: agent facts in, explainable numbers out.

The agent never scores itself. Every point gained or lost is recorded as a reason string so
the UI can show *why* a company got its grade.

NOTE: the weights below are judgement calls, not measured. They are grouped here so they
can be tuned in one place.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

ROUTE_BASE = {
    "online_self_serve": 100,
    "online_form": 80,
    "live_chat": 65,
    "social_media": 45,
    "email": 55,
    "phone": 35,
    "in_person": 20,
    "post": 15,
    "not_found": 0,
}
FREE_CLICKS = 3          # clicks a customer should reasonably need
CLICK_PENALTY = 5        # per click beyond FREE_CLICKS
CLICK_PENALTY_MAX = 25
OBSTACLE_PENALTY = 8
OBSTACLE_PENALTY_MAX = 32
LOGIN_PENALTY = {"cancel": 5, "returns": 5, "human": 15}

OVERALL_WEIGHTS = {"cancel": 0.35, "returns": 0.25, "human": 0.20, "reviews": 0.20}
GAP_COMPLAINT_RATE = 0.20  # >=20% of sampled reviews complaining about a topic
GAP_CLAIM_SCORE = 70       # ...while the site-side probe scored this well => contradiction


# Reaching a human is a different question: a phone line or live chat IS the good answer there.
ROUTE_BASE_HUMAN = {
    "live_chat": 95,
    "phone": 85,
    "online_form": 55,
    "email": 50,
    "social_media": 45,
    "online_self_serve": 40,  # e.g. only a bot/FAQ flow
    "in_person": 40,
    "post": 10,
    "not_found": 0,
}


ONLINE = {"online_self_serve", "online_form"}


def effective_route(probe: str, f: Dict[str, Any]) -> str:
    """Derive the route in code from the agent's yes/no answer + channel list.

    Asking the agent for one categorical label produced answers that contradicted its own summary
    (two runs in a row), so the label is no longer the agent's call.
    """
    if not f.get("found"):
        return "not_found"
    channels = [c for c in (f.get("channels") or []) if c in ROUTE_BASE]
    if "online_possible" not in f:  # recorded runs from before this schema
        return f.get("route") or "not_found"
    table = ROUTE_BASE_HUMAN if probe == "human" else ROUTE_BASE
    if probe != "human":
        if f.get("online_possible"):
            return "online_form" if channels == ["online_form"] else "online_self_serve"
        channels = [c for c in channels if c not in ONLINE]  # the agent said it can't be done online
    if not channels:
        return "not_found" if probe == "human" or not f.get("found") else "email"
    return max(channels, key=lambda c: table.get(c, 0))


def score_exit(probe: str, f: Dict[str, Any]) -> Tuple[int, List[str]]:
    """Score a cancel/returns/human finding 0-100, with reasons."""
    reasons: List[str] = []
    route = effective_route(probe, f)
    f["route"] = route  # shown in the UI; derived, not claimed
    if route == "not_found":
        return 0, ["Agent could not find any route"]
    table = ROUTE_BASE_HUMAN if probe == "human" else ROUTE_BASE
    score = table.get(route, 0)
    reasons.append(f"Route: {route.replace('_', ' ')} (base {score})")

    clicks = int(f.get("clicks_from_homepage") or 0)
    extra = max(0, clicks - FREE_CLICKS)
    if extra:
        pen = min(CLICK_PENALTY_MAX, extra * CLICK_PENALTY)
        score -= pen
        reasons.append(f"{clicks} clicks deep (-{pen})")

    if f.get("requires_login"):
        pen = LOGIN_PENALTY.get(probe, 5)
        score -= pen
        reasons.append(f"Needs login (-{pen})")

    obstacles = [o for o in (f.get("obstacles") or []) if o and o.strip()]
    if obstacles:
        pen = min(OBSTACLE_PENALTY_MAX, len(obstacles) * OBSTACLE_PENALTY)
        score -= pen
        reasons.append(f"{len(obstacles)} obstacle(s) (-{pen})")

    return max(0, min(100, score)), reasons


def score_reviews(f: Dict[str, Any]) -> Tuple[Optional[int], List[str]]:
    sampled = int(f.get("sampled") or 0)
    if sampled <= 0:
        return None, ["No reviews could be read"]
    c, r, h = (int(f.get(k) or 0) for k in ("complaints_cancel", "complaints_refund", "complaints_contact"))
    # One review can complain about several things, so the sum can exceed `sampled`; cap the rate.
    rate = min(1.0, (c + r + h) / sampled)
    exit_part = 100 * (1 - min(1.0, rate * 2))  # 50%+ exit-related complaints => 0
    breakdown = f"Of {sampled} recent reviews: {c} cancelling, {r} refunds, {h} support complaints"
    rating = f.get("rating")
    if rating is None:
        score = exit_part
        reasons = [breakdown]
    else:
        score = 0.5 * exit_part + 0.5 * (float(rating) / 5 * 100)
        reasons = [f"Rated {rating}/5", breakdown]
    return int(round(score)), reasons


def find_gaps(results: Dict[str, Dict[str, Any]]) -> List[str]:
    """Claim-vs-reality contradictions between the site probes and the reviews."""
    rev = results.get("reviews", {})
    rf = rev.get("finding") or {}
    sampled = int(rf.get("sampled") or 0)
    if not sampled:
        return []
    pairs = [
        ("cancel", "complaints_cancel", "cancelling"),
        ("returns", "complaints_refund", "refunds"),
        ("human", "complaints_contact", "reaching support"),
    ]
    gaps = []
    for probe, key, label in pairs:
        site_score = results.get(probe, {}).get("score")
        n = int(rf.get(key) or 0)
        if site_score is not None and site_score >= GAP_CLAIM_SCORE and n / sampled >= GAP_COMPLAINT_RATE:
            gaps.append(
                f"The site makes {label} look easy (scored {site_score}), but {n} of {sampled} recent reviews say otherwise."
            )
    return gaps


def grade(score: Optional[int]) -> str:
    if score is None:
        return "?"
    for cutoff, g in ((85, "A"), (70, "B"), (55, "C"), (40, "D")):
        if score >= cutoff:
            return g
    return "F"


def overall(results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Weighted mean over probes that produced a verified score; unverified probes are excluded, not zeroed."""
    total, wsum, missing = 0.0, 0.0, []
    for probe, w in OVERALL_WEIGHTS.items():
        s = results.get(probe, {}).get("score")
        if s is None:
            missing.append(probe)
            continue
        total += s * w
        wsum += w
    score = int(round(total / wsum)) if wsum else None
    gaps = find_gaps(results)
    if score is not None and gaps:
        score = max(0, score - 10 * len(gaps))  # contradictions cost trust
    return {"score": score, "grade": grade(score), "unverified": missing, "gaps": gaps}
