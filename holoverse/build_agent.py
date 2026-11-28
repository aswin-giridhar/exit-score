"""Build the HoloVerse/H agent spec for Exit Score from the same probe definitions the web app uses.

    .venv/Scripts/python holoverse/build_agent.py   ->  holoverse/exit-score/agent.json

The spec is the body of POST /api/v2/agents: a manager (no environment of its own) that delegates to
four browser subagents in parallel and returns their typed evidence. Grading stays in code (the web
app's exitscore/scoring.py); the agent only gathers facts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from exitscore.probes import GUARDRAILS, PROBES, ExitFinding, ReviewFinding  # noqa: E402

WORKER_MODEL = "holo4-35b-a3b"   # same model as h/web-surfer-flash
MANAGER_MODEL = "holo4-27b"      # same model as h/deep-search-pro (an orchestrator)

SUB_NAMES = {
    "cancel": ("exit-score-cancel", "Finds how a customer cancels a subscription, membership or contract on a company's website."),
    "returns": ("exit-score-returns", "Finds a company's real returns and refunds policy and how a return is started."),
    "human": ("exit-score-human", "Finds the fastest way to reach a human at a company: phone, live chat or email."),
    "reviews": ("exit-score-reviews", "Reads recent Trustpilot reviews and counts complaints about cancelling, refunds and support."),
}


def worker(key: str) -> dict:
    name, desc = SUB_NAMES[key]
    task = PROBES[key]["task"].format(url="the company's website", name="the company", domain="<company domain>")
    schema = (ReviewFinding if key == "reviews" else ExitFinding).model_json_schema()
    return {
        "name": name,
        "description": desc,
        "model": WORKER_MODEL,
        "environments": ["h/browser"],
        "skills": ["h/answering", "h/planning"],
        "instructions": (
            "You are one of four Exit Score researchers. Your brief names a company and its website.\n\n"
            f"Your job: {task}\n\n{GUARDRAILS}\n\n"
            "Report facts only, exactly in the answer format. Quote the page verbatim in key_quote and give "
            "its URL. Do not grade the company."
        ),
        "answer_format": schema,
    }


def manager() -> dict:
    answer = {
        "type": "object",
        "properties": {
            "company": {"type": "string"},
            "website": {"type": "string"},
            "cancel": ExitFinding.model_json_schema(),
            "returns": ExitFinding.model_json_schema(),
            "human": ExitFinding.model_json_schema(),
            "reviews": ReviewFinding.model_json_schema(),
            "headline": {"type": "string", "description": "One sentence a customer should know before buying."},
        },
        "required": ["company", "website", "cancel", "returns", "human", "reviews", "headline"],
    }
    return {
        "name": "exit-score",
        "description": "Check the exit before you buy: how hard is it to cancel, return, and reach a human at a company, and what do reviews say?",
        "model": MANAGER_MODEL,
        "environments": [],
        "instructions": (
            "You run an Exit Score audit for the company the user names. Customers rarely check, before they buy, "
            "how hard it will be to leave. You find out, with evidence.\n\n"
            "Work out the company's official website (and its UK site if relevant). Then delegate, all four IN "
            "PARALLEL, one brief each, naming the company and the website URL:\n"
            "- exit-score-cancel: how to cancel\n"
            "- exit-score-returns: returns and refunds\n"
            "- exit-score-human: fastest route to a human\n"
            "- exit-score-reviews: recent Trustpilot reviews (give it the company's domain)\n\n"
            "Do not browse yourself. When all four return, copy each worker's findings into the answer format "
            "unchanged (do not reinterpret or soften them) and write a one-sentence headline. If a worker "
            "fails, say so in that section's summary; never invent a finding. Do not grade the company: grades "
            "are computed from these facts by the Exit Score app (https://github.com/aswin-giridhar/exit-score)."
        ),
        "subagents": [worker(k) for k in ("cancel", "returns", "human", "reviews")],
        "answer_format": answer,
    }


if __name__ == "__main__":
    out = ROOT / "holoverse" / "exit-score"
    out.mkdir(parents=True, exist_ok=True)
    (out / "agent.json").write_text(json.dumps(manager(), indent=2), encoding="utf-8")
    (out / "holoverse.json").write_text(
        json.dumps(
            {
                "slug": "exit-score",
                "title": "Exit Score",
                "tagline": "Check the exit before you buy: four agents find how hard it is to cancel, return and reach a human, then check reviews.",
                "try_task": "Run an Exit Score audit for PureGym (puregym.com).",
                "link": "https://github.com/aswin-giridhar/exit-score",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(out / "agent.json")
