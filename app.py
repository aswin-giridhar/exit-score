"""Exit Score: test the exit before you buy.

Four H computer-use agents run in parallel against a company's real website and its reviews:
  cancel  - how do I leave?
  returns - how do I send it back?
  human   - how do I reach a person?
  reviews - what do customers actually say?
Facts come back in a typed schema; scoring.py turns them into an explainable grade.

Run:  .venv/Scripts/python -m uvicorn app:app --port 8000
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel

from exitscore.probes import PROBES, build_task
from exitscore.scoring import overall, score_exit, score_reviews

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env", override=True)

CACHE = ROOT / "cache"
LOGS = ROOT / "logs"
CACHE.mkdir(exist_ok=True)
LOGS.mkdir(exist_ok=True)

AGENT = os.getenv("EXITSCORE_AGENT", "h/web-surfer-flash")
PROBE_MAX_TIME_S = float(os.getenv("EXITSCORE_MAX_TIME_S", "300"))
QUEUE_ALLOWANCE_S = float(os.getenv("EXITSCORE_QUEUE_ALLOWANCE_S", "1200"))
PROBE_MAX_STEPS = int(os.getenv("EXITSCORE_MAX_STEPS", "40"))
ELEVEN_VOICE = os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")

_client = None


def client():
    """Lazily build the H client so the app can start (and serve cached demos) without a key."""
    global _client
    if _client is None:
        key = os.getenv("HAI_API_KEY", "").strip()
        if not key:
            raise HTTPException(400, "HAI_API_KEY is empty: add it to .env and restart.")
        from hai_agents import Client

        kwargs: Dict[str, Any] = {"api_key": key}
        if os.getenv("HAI_REGION", "eu").lower() == "us":
            from hai_agents import HaiAgentsEnvironment

            kwargs["environment"] = HaiAgentsEnvironment.US
        _client = Client(**kwargs)
    return _client


# ----------------------------------------------------------------------------- audit state


class Audit:
    def __init__(self, url: str, name: str, domain: str):
        self.id = uuid.uuid4().hex[:10]
        self.url, self.name, self.domain = url, name, domain
        self.events: List[Dict[str, Any]] = []
        self.results: Dict[str, Dict[str, Any]] = {}
        self.handles: Dict[str, Any] = {}
        self.lock = threading.Lock()
        self.started = time.time()
        self.done = False
        self.log = inside(LOGS, f"{self.domain}-{self.id}.jsonl").open("a", encoding="utf-8")

    def emit(self, ev: Dict[str, Any]) -> None:
        ev = {"t": round(time.time() - self.started, 1), **ev}
        with self.lock:
            self.events.append(ev)

    def raw(self, probe: str, data: Any) -> None:
        """Keep every raw agent event on disk so we can debug what the agent really did."""
        try:
            self.log.write(json.dumps({"probe": probe, "event": data}, default=str)[:20000] + "\n")
            self.log.flush()
        except Exception:
            pass


AUDITS: Dict[str, Audit] = {}


HOST_RE = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")
# Company names reach agent prompts (and persistent schedules): plain names only.
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .&'-]{0,39}")


def safe_name(given: Optional[str], derived: str) -> str:
    given = (given or "").strip()
    return given if NAME_RE.fullmatch(given) else derived


def inside(base: Path, name: str) -> Path:
    """Resolve base/name and refuse anything that escapes base."""
    p = (base / name).resolve()
    if p.parent != base.resolve():
        raise HTTPException(400, "Bad name")
    return p


def normalise(target: str) -> tuple[str, str, str]:
    target = target.strip()
    if not re.match(r"^https?://", target):
        target = "https://" + target
    host = (urlparse(target).hostname or "").rstrip(".").lower()
    domain = host[4:] if host.startswith("www.") else host
    # The domain becomes a filename (cache/, logs/): allow strict hostnames only.
    if not HOST_RE.match(domain):
        raise HTTPException(400, "Enter a website, e.g. netflix.com")
    name = domain.split(".")[0].replace("-", " ").title()
    return target, name, domain


# ----------------------------------------------------------------------------- event parsing


def _walk(obj: Any):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, v
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


TEXT_KEYS = {"text", "message", "content", "thought", "reasoning", "description", "summary", "note", "action"}


def parse_event(d: Dict[str, Any]) -> Dict[str, Any]:
    """Pull live-view URL, screenshot and a short human-readable line out of an arbitrary event."""
    out: Dict[str, Any] = {}
    for k, v in _walk(d):
        if k == "live_view_url" and isinstance(v, str):
            out["live"] = v
        elif k == "image" and isinstance(v, dict) and isinstance(v.get("source"), str):
            src, typ = v["source"], str(v.get("type", ""))
            if "url" in typ or src.startswith("http"):
                out["shot"] = src
            elif src:
                out["shot"] = f"data:{v.get('media_type') or 'image/png'};base64,{src}"
        elif k in TEXT_KEYS and isinstance(v, str) and "line" not in out:
            s = v.strip()
            if 3 < len(s) < 2000 and not s.startswith(("data:", "http")) and "base64" not in s[:40]:
                out["line"] = s[:220]
    return out


# ----------------------------------------------------------------------------- probe runner


def run_probe(audit: Audit, key: str) -> None:
    spec = PROBES[key]
    schema = spec["schema"]
    audit.emit({"type": "status", "probe": key, "status": "starting"})
    result: Dict[str, Any] = {"status": "running"}
    audit.results[key] = result
    handle = None
    try:
        from hai_agents.polling import AnswerValidationError

        handle = client().start_session(
            agent=AGENT,
            messages=build_task(key, audit.url, audit.name, audit.domain),
            answer_schema=schema,
            max_time_s=PROBE_MAX_TIME_S,
            max_steps=PROBE_MAX_STEPS,
            queue=True,
        )
        audit.handles[key] = handle
        result["session_id"] = handle.id
        audit.emit({"type": "status", "probe": key, "status": "running", "session_id": handle.id})
        try:
            s = handle.get()
            if getattr(s, "agent_view_url", None):
                result["agent_view_url"] = s.agent_view_url
                audit.emit({"type": "agent_view", "probe": key, "url": s.agent_view_url})
        except Exception as exc:  # cosmetic only
            audit.raw(key, {"agent_view_error": str(exc)})

        steps = 0
        # H enforces max_time_s on the run itself; this client-side wait must also cover time spent
        # queued for a parallel slot, which a busy account can make several minutes.
        for ev in handle.stream(timeout_seconds=PROBE_MAX_TIME_S + QUEUE_ALLOWANCE_S):
            d = ev.model_dump(mode="json") if hasattr(ev, "model_dump") else ev
            audit.raw(key, d)
            info = parse_event(d if isinstance(d, dict) else {"v": d})
            if "live" in info:
                result["live_view_url"] = info["live"]
                audit.emit({"type": "live", "probe": key, "url": info["live"]})
            if "shot" in info:
                steps += 1
                audit.emit({"type": "shot", "probe": key, "src": info["shot"], "step": steps})
            if "line" in info:
                audit.emit({"type": "log", "probe": key, "line": info["line"]})

        try:
            res = handle.wait_for_completion(timeout_seconds=60)
        except AnswerValidationError as exc:
            result.update(status="unverified", raw=str(exc.raw)[:2000], error="Agent answer did not match the schema")
            return

        result["agent_status"] = str(res.status)
        result["outcome"] = res.outcome
        ans = res.answer
        if isinstance(ans, schema):
            finding = ans.model_dump()
            result["finding"] = finding
            if key == "reviews":
                result["score"], result["reasons"] = score_reviews(finding)
            else:
                result["score"], result["reasons"] = score_exit(key, finding)
            not_applicable = bool(finding.get("not_applicable"))
            result["status"] = "done" if (result["score"] is not None or not_applicable) else "unverified"
        else:
            # Not a validated answer: show what we got, never pretend it is a zero.
            result.update(status="unverified", raw=str(ans)[:2000], error=res.error or "No structured answer")
    except HTTPException as exc:
        result.update(status="error", error=exc.detail)
    except Exception as exc:
        result.update(status="error", error=f"{type(exc).__name__}: {exc}"[:500])
    finally:
        # Sessions settle as "idle" and keep holding one of our few parallel slots: always release,
        # whatever path we left by (success, schema mismatch, stream error).
        if handle is not None:
            try:
                handle.cancel()
            except Exception:
                pass
        audit.emit({"type": "result", "probe": key, "result": result})


def run_audit(audit: Audit) -> None:
    threads = [threading.Thread(target=run_probe, args=(audit, k), daemon=True) for k in PROBES]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    summary = overall(audit.results)
    # Compare with the last recorded audit of this site (read before we overwrite it).
    prev_path = inside(CACHE, f"{audit.domain}.json")
    if prev_path.exists():
        try:
            prev = json.loads(prev_path.read_text(encoding="utf-8"))
            po = prev.get("overall") or {}
            summary["previous"] = {"grade": po.get("grade"), "score": po.get("score"), "recorded_at": prev.get("recorded_at")}
        except Exception:
            pass
    audit.emit({"type": "overall", "overall": summary})
    audit.done = True
    record = {
        "domain": audit.domain,
        "name": audit.name,
        "url": audit.url,
        "recorded_at": time.strftime("%Y-%m-%d %H:%M"),
        "agent": AGENT,
        "results": audit.results,
        "overall": summary,
    }
    # Only a complete run may replace a recorded one: a flaky live run must not overwrite a good demo.
    done = [r.get("status") == "done" for r in audit.results.values()]
    if all(done) or (any(done) and not prev_path.exists()):
        inside(CACHE, f"{audit.domain}.json").write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
    audit.log.close()


# ----------------------------------------------------------------------------- HTTP API

app = FastAPI(title="Exit Score")


class AuditIn(BaseModel):
    target: str
    name: Optional[str] = None


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/api/audit")
def start_audit(body: AuditIn):
    url, name, domain = normalise(body.target)
    client()  # fail fast if no key
    audit = Audit(url, safe_name(body.name, name), domain)
    AUDITS[audit.id] = audit
    threading.Thread(target=run_audit, args=(audit,), daemon=True).start()
    return {"id": audit.id, "name": audit.name, "domain": domain, "probes": {k: v["title"] for k, v in PROBES.items()}}


# ----------------------------------------------------------------------------- Watch (H Schedules)
# A weekly H schedule re-runs the Exit Score agent (the same inline spec we publish on HoloVerse:
# manager + 4 browser subagents) so a company, or a customer before renewal, sees exits change.

WATCH_PREFIX = "exit-score-watch-"
WATCH_CRON = os.getenv("EXITSCORE_WATCH_CRON", "0 9 * * 1")  # Mondays 09:00
WATCH_TZ = "Europe/London"


class WatchIn(BaseModel):
    target: str
    name: Optional[str] = None


def _schedule_dict(s: Any) -> Dict[str, Any]:
    d = s.model_dump(mode="json") if hasattr(s, "model_dump") else dict(s)
    return {k: d.get(k) for k in ("id", "name", "description", "status", "next_run_at", "timing") if k in d}


@app.post("/api/watch")
def watch(body: WatchIn):
    url, name, domain = normalise(body.target)
    name = safe_name(body.name, name)
    from hai_agents.types.cron_timing import CronTiming
    from hai_agents.types.session_request import SessionRequest

    from holoverse.build_agent import manager

    s = client().schedules.create_schedule(
        name=f"{WATCH_PREFIX}{domain.replace('.', '-')}"[:60],
        description=f"Weekly Exit Score audit of {name} ({domain})",
        timing=CronTiming(expression=WATCH_CRON, timezone=WATCH_TZ),
        session_request=SessionRequest(
            agent=manager(),
            messages=f"Run an Exit Score audit for {name} ({url}).",
            max_steps=60,
            max_time_s=900,
        ),
    )
    return _schedule_dict(s)


@app.get("/api/watches")
def watches():
    page = client().schedules.list_schedules()
    items = getattr(page, "items", None) or getattr(page, "data", None) or []
    return [_schedule_dict(s) for s in items if str(getattr(s, "name", "")).startswith(WATCH_PREFIX)]


@app.delete("/api/watch/{sid}")
def unwatch(sid: str):
    s = client().schedules.get_schedule(sid)
    if not str(getattr(s, "name", "")).startswith(WATCH_PREFIX):
        raise HTTPException(400, "Not an Exit Score watch")
    client().schedules.delete_schedule(sid)
    return {"ok": True}


@app.get("/api/audit/{aid}/events")
def events(aid: str):
    audit = AUDITS.get(aid)
    if not audit:
        raise HTTPException(404, "Unknown audit")

    def gen():
        i = 0
        while True:
            with audit.lock:
                new = audit.events[i:]
                i += len(new)
            for ev in new:
                yield f"data: {json.dumps(ev, default=str)}\n\n"
            if audit.done and i >= len(audit.events):
                yield "event: end\ndata: {}\n\n"
                return
            time.sleep(0.4)

    return StreamingResponse(gen(), media_type="text/event-stream")


class SteerIn(BaseModel):
    text: str


@app.post("/api/audit/{aid}/probe/{key}/message")
def steer(aid: str, key: str, body: SteerIn):
    handle = AUDITS.get(aid, None) and AUDITS[aid].handles.get(key)
    if not handle:
        raise HTTPException(404, "That agent is not running")
    handle.send_message(body.text)
    AUDITS[aid].emit({"type": "log", "probe": key, "line": f"You: {body.text}", "user": True})
    return {"ok": True}


@app.post("/api/audit/{aid}/probe/{key}/stop")
def stop(aid: str, key: str):
    handle = AUDITS.get(aid, None) and AUDITS[aid].handles.get(key)
    if not handle:
        raise HTTPException(404, "That agent is not running")
    handle.cancel()
    return {"ok": True}


SHOT_HOSTS = ("https://agp.eu.hcompany.ai/", "https://agp.hcompany.ai/")
_shot_cache: Dict[str, bytes] = {}


@app.get("/api/shot")
def shot(u: str):
    """Screenshots live behind H auth (then a presigned S3 redirect); proxy them for <img> tags."""
    if not u.startswith(SHOT_HOSTS):
        raise HTTPException(400, "Not an H screenshot URL")
    if u not in _shot_cache:
        key = os.getenv("HAI_API_KEY", "").strip()
        r = httpx.get(u, headers={"Authorization": f"Bearer {key}"}, follow_redirects=True, timeout=30)
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
            raise HTTPException(502, f"Screenshot fetch failed: {r.status_code}")
        if len(_shot_cache) > 400:
            _shot_cache.clear()
        _shot_cache[u] = r.content
    return Response(_shot_cache[u], media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.get("/api/cached")
def cached():
    out = []
    for p in sorted(CACHE.glob("*.json")):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
            out.append({"domain": r["domain"], "name": r["name"], "recorded_at": r.get("recorded_at"), "grade": r["overall"].get("grade")})
        except Exception:
            continue
    return out


@app.get("/api/cached/{domain}")
def cached_one(domain: str):
    domain = domain.lower()
    if not HOST_RE.match(domain):
        raise HTTPException(400, "Bad domain")
    p = inside(CACHE, f"{domain}.json")
    if not p.exists():
        raise HTTPException(404, "No recorded run for that site")
    return json.loads(p.read_text(encoding="utf-8"))


def verdict_text(name: str, results: Dict[str, Any], summary: Dict[str, Any]) -> str:
    # Keep it ~20s spoken: grade, contradictions first, then the first sentence of each finding.
    parts = [f"{name} gets an Exit Score of {summary.get('grade', 'unknown')}."]
    for g in summary.get("gaps", []):
        parts.append("Warning: " + g)
    for key in ("cancel", "human", "returns", "reviews"):
        f = (results.get(key) or {}).get("finding") or {}
        s = (f.get("summary") or "").strip()
        if s:
            first = re.split(r"(?<=[.!?])\s", s, maxsplit=1)[0]
            parts.append(first[:180])
    text = " ".join(parts)
    return text[:520]


class SpeakIn(BaseModel):
    name: str
    results: Dict[str, Any]
    overall: Dict[str, Any]


@app.post("/api/speak")
def speak(body: SpeakIn):
    key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise HTTPException(400, "ELEVENLABS_API_KEY is empty in .env")
    text = verdict_text(body.name, body.results, body.overall)
    r = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE}",
        headers={"xi-api-key": key, "accept": "audio/mpeg"},
        json={"text": text, "model_id": "eleven_multilingual_v2"},
        timeout=60,
    )
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("audio"):
        raise HTTPException(502, f"ElevenLabs error {r.status_code}: {r.text[:200]}")
    return Response(r.content, media_type="audio/mpeg")
