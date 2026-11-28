# Exit Score: check the exit before you buy

Customer-service pain is predictable at the moment of purchase. Exit Score sends four
H computer-use agents (H Agents API) to a company's **real website** before you sign up:

| Agent | Question |
|---|---|
| Can I leave? | How do I cancel, and what stands in the way? |
| Can I send it back? | What is the real returns/refund policy? |
| Can I reach a human? | What is the fastest route to a person? |
| What customers say | What do recent Trustpilot reviews say about exiting and support? |

Each agent answers in a typed schema (route, clicks, login, obstacles, a verbatim quote and the
evidence URL). **The grade is computed in code from those facts, never by the AI**, and every point
lost is shown with its reason. When the site makes something look easy but reviews say otherwise,
a **Claim vs reality** warning is raised. **Watch weekly** turns any audit into an H schedule that re-runs the whole agent team every Monday. You can watch every agent live, steer it with a message,
or stop it. ElevenLabs reads the verdict aloud.

Agents are read-only: no logins, no forms, no purchases.

## Run

```powershell
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
copy .env.example .env   # then add HAI_API_KEY and ELEVENLABS_API_KEY
.venv\Scripts\python -m uvicorn app:app --port 8000
```

Open http://127.0.0.1:8000 and enter a site such as `netflix.com`.
Recorded runs in `cache/` load instantly from the chips under the search box.

## Also on HoloVerse (H Showcase)

The same four-researcher audit is published as a portable H agent spec in
`holoverse/exit-score/agent.json`: an `exit-score` manager that delegates in parallel to
`exit-score-cancel`, `exit-score-returns`, `exit-score-human` and `exit-score-reviews`, each with a
typed `answer_format`. It is generated from `exitscore/probes.py`, so the app and the agent cannot
drift apart:

```powershell
.venv\Scripts\python holoverse\build_agent.py
```

## Layout

- `exitscore/probes.py`: agent tasks, guardrails and answer schemas
- `exitscore/scoring.py`: deterministic, explainable scoring
- `app.py`: FastAPI server: runs the agents in parallel, streams events (SSE), proxies screenshots, voice
- `static/index.html`: the UI
- `holoverse/`: H agent spec generator and the published spec
- `docs/PITCH.md`: pitch, demo script, Q&A, submission text
