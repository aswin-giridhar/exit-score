# Exit Score: pitch kit

Repo: https://github.com/aswin-giridhar/exit-score

All numbers below come from real runs on 28 Nov 2026 (`cache/*.json`).

---

## 1. One-liner

**Exit Score checks the exit before you buy.** Four computer-use agents walk a company's real website,
the way you would, to find out how hard it is to cancel, return something, or reach a human, then
check that against what customers actually say.

## 2. The 2-minute pitch (about 290 words, roughly 2:00 spoken)

> Every bad customer-service story starts the same way: you signed up without knowing how to get out.
> Reviews tell you how a company behaved *afterwards*. Nothing tells you *before* you commit.
>
> Exit Score does. Type in a company, and four H computer-use agents open the real website in
> parallel. One finds how to cancel. One finds the real returns policy. One finds a route to a human.
> The fourth reads recent Trustpilot reviews.
>
> There's no API for "how hard is it to cancel here". The only way to know is to click through the site
> like a customer, so that's what the agents do. You can watch every one live, steer it with a message,
> or stop it.
>
> *(demo)*
>
> We don't let the AI grade anyone. Each agent answers in a strict format: can this be done online, yes
> or no; which channels exist; how many clicks; is a login needed; what got in the way; and a verbatim
> quote with the page it came from. The grade is then computed in plain code, and every lost point
> shows its reason.
>
> Here's what we found today. Netflix: cancel online in a couple of clicks, no fee, grade **B**.
> PureGym: cancel online, but fixed-term plans can't be, and there's **no phone number on the site**,
> only Facebook Messenger or email, grade **C**. Virgin Media: **you cannot cancel online**. It's phone
> 150, post or chat, with 30 days' notice, and a fifth of recent reviews complain about cancelling, grade
> **D**.
>
> When a site makes leaving look easy but reviews say otherwise, Exit Score flags it as **claim versus
> reality**.
>
> Reliability: early on, an agent contradicted itself, calling a phone-only cancellation "online". So we
> stopped trusting its labels and now derive them in code from a yes/no answer. Since then, repeat runs
> give the same grades: B, C, D.
>
> Exit Score: check the exit before you buy.

## 3. Live demo script (about 90 seconds)

**Before going on stage**
- Server running: from `E:\Hackathon\computer_use_hackathon\exit-score` run `..\.venv\Scripts\python -m uvicorn app:app --port 8000`, then open http://127.0.0.1:8000.
- Logged in to platform.hcompany.ai in another tab (the "watch live" links open there).
- Volume up for "Hear the verdict".

**On stage**
1. Type `puregym.com` and press **Run audit**. (PureGym is the live pick: it scored 66 and 64, mid-band in C, so its grade is the most stable. Netflix has drifted 81 → 76 → 70, right on the B/C line.)
   Four cards appear, each showing "starting a cloud browser… Ns".
2. While they boot (about 60s), talk through the pitch section "There's no API for…".
3. When screenshots appear, point at one card: "this agent is on PureGym's help centre right now."
   **Steer it** to show user control: type in the cancel card, e.g. *"Also check if there is a cancellation fee"*.
4. If the live run is still going at the 60s mark, don't wait: click the **Netflix · B** chip
   (recorded run) and walk through the label: route, clicks, obstacles, quote, evidence link.
5. Click **Virgin Media · D**: "you cannot cancel online", plus the reviews row.
6. Click **▶ Hear the verdict** (ElevenLabs, about 20s).

**If anything fails live:** the recorded chips are real runs from today, labelled with their time. Say so.

## 4. Likely Q&A

- **"Isn't this just scraping?"** No. Cancel flows sit behind menus, help centres, chatbots and cookie walls. The agent
  navigates them visually, as a customer does. On PureGym, the help centre is a chatbot-style FAQ with no contact
  details; the agent worked through the menus, then the sitemap, and found the `/contact/` page.
- **"How reliable is it?"** Each company was audited at least twice. Since the labelling fix, grade letters have held
  (scores moved by ≤5). Virgin Media's very first run scored F under the old labelling, which is what prompted the fix. Answers are
  schema-validated; an answer that doesn't match is shown as *unverified*, never scored as zero.
- **"Can the AI be gamed by a company's website?"** Agents are read-only (no logins, forms or purchases), only
  http(s) evidence links are rendered, and the grade comes from code, not from the model.
- **"Who pays?"** Consumers for free, as a browser extension at checkout. Comparison sites and consumer groups
  pay for the data. Companies pay to audit themselves before the UK's DMCC subscription rules take effect
  (expected Jan 2027, not yet confirmed).
- **"Why these weights?"** Cancel 35%, returns 25%, human 20%, reviews 20%. These are judgement calls, kept in one
  place (`exitscore/scoring.py`) and shown openly.

## 5. Submission text (showcase.hcompany.ai/submit)

**Name:** Exit Score

**Tagline:** Check the exit before you buy.

**Description:**
Exit Score sends four H computer-use agents to a company's real website before you sign up, to find out
how to cancel, how to return, and how to reach a human. A fourth agent reads recent Trustpilot reviews.
Each agent answers in a typed schema (online yes/no, channels, clicks, login, obstacles, a verbatim quote
and the evidence URL), and the grade is computed deterministically in code, with every point explained.
Contradictions between what the site claims and what reviews report are flagged as "claim vs reality".
You can watch each agent live, steer it, or stop it, and ElevenLabs reads out the verdict.
Real results from 28 Nov: Netflix B, PureGym C (no phone number on the site), Virgin Media D (no online
cancellation).

**How it uses the Agents API:** 4 parallel `h/web-surfer-flash` sessions with `answer_schema` (Pydantic),
live event streaming for screenshots and commentary, `agent_view_url` for live viewing, `send_message`
for mid-run steering, `cancel` for stopping, and `queue=True` to fit the parallel-session limit.

**Code:** https://github.com/aswin-giridhar/exit-score

## 6. X post (for the £250 best-post prize)

> Before you subscribe to anything, would you like to know how hard it is to leave?
>
> We built Exit Score at the H Company Computer Use Hackathon in London: 4 AI agents click through a
> company's real site to find how to cancel, return, and reach a human, then check it against reviews.
>
> Today: Netflix B. PureGym C. Virgin Media D.
>
> Check the exit before you buy. 🚪
> github.com/aswin-giridhar/exit-score

(Add H Company's X handle and a 20s screen recording of the four live cards. Posts with video do better.)
