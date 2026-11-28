# Exit Score: pitch kit

Repo: https://github.com/aswin-giridhar/exit-score

Every finding quoted here comes from real agent runs on 28 Nov 2026 (`cache/*.json`). Grades are from
the final runs after the review fixes. Findings marked *(every run)* appeared in all runs of that company.

---

## 1. One-liner

**Exit Score checks the exit before you buy.** Four computer-use agents go through a company's real website
the way a customer would, find out how it lets you cancel, get a refund and reach a human, hand you the
route, and check it all against what customers say.

## 2. The 2-minute pitch (about 300 words)

> Every bad customer-service story starts the same way: you signed up without knowing how to get out.
> Reviews tell you how a company behaved *afterwards*. Nothing tells you *before* you commit.
>
> Exit Score does. Type in a company, and four H computer-use agents open its real website in parallel.
> One finds how to cancel. One finds the real refund policy. One finds a route to a human. The fourth
> reads recent Trustpilot reviews. You watch every agent live, and you can steer it or stop it.
>
> Why computer use? Because "how hard is it to leave?" isn't data anyone publishes. It's something you
> *discover* by clicking: which menu, which help page, whether the phone number exists at all.
>
> *(demo)*
>
> Here's what the agents found today. **Virgin Media**: you cannot cancel online. It's phone, post or chat,
> with 30 days' notice *(every run)*. **PureGym**: monthly plans cancel online, but there's no phone number
> anywhere on the site, only Facebook Messenger or email *(every run)*. **Netflix**: cancel online in a
> couple of clicks, no fee *(every run)*, but no phone number or email on the website either.
>
> And it doesn't just grade them. It hands you the way out: the exact page, the number, the policy
> sentence, quoted word for word.
>
> We don't let the AI grade anyone. Agents answer in a strict format: can this be done online, yes or no;
> which channels; how many clicks; login needed; what got in the way; and a verbatim quote with its source
> page. The grade is computed in code, and every lost point shows its reason. We had an independent
> review attack our scoring before we came up here, and fixed what it found.
>
> Exit Score has two customers. Shoppers use it to choose. Companies use it on themselves, to find the
> friction in their own exits before their customers, and from 2027 the UK's new subscription rules, do.
> One click on **Watch weekly** turns an audit into an H schedule that re-runs the whole agent team every
> Monday, so you see the moment an exit gets harder.
>
> Exit Score: check the exit before you buy.

**Say this, not more:** the agents never log in, so Exit Score measures *how a company presents its exit
before you buy*, which is exactly what a customer can see and what the coming rules regulate. It does
not see retention screens inside an account. If asked, say so plainly.

## 3. Live demo script (about 90 seconds)

**Before going on stage**
- From `E:\Hackathon\computer_use_hackathon\exit-score` run `..\.venv\Scripts\python -m uvicorn app:app --port 8000`
  and open http://127.0.0.1:8000.
- Don't run any other audits in the 5 minutes before you go on: the account has 3 parallel agent slots and
  the live audit needs them.
- Logged in to platform.hcompany.ai in another tab (the "watch live" links open there). Volume up.

**On stage**
1. Type `puregym.com` and press **Run audit**. Four cards appear: "starting a cloud browser… Ns" (about 60s).
2. While they boot, say the "Why computer use?" lines.
3. When screenshots appear: "this agent is on PureGym's help centre right now." **Steer** the cancel card:
   *"Also check whether fixed-term memberships can be cancelled online."*
4. Don't wait for it to finish (about 4 minutes). Click the **Virgin Media** chip (recorded run, labelled with
   its time) and walk through it: "cannot cancel online", the phone number it found, the review counts.
5. Click **▶ Hear the verdict** (ElevenLabs, about 20s).
5b. Click **⏰ Watch weekly**: "that's now an H schedule, every Monday." Then click **stop**, so it doesn't keep
   running on the account after the demo.
6. If the PureGym run has finished, scroll to its label. If not: "it's still working, and the agents take as
   long as a careful customer would."

**If anything fails live:** the chips are real runs from today. Say so.

## 4. Likely Q&A

- **"Does it see the real cancel flow?"** No, and we chose that: no logins, no forms, read-only. It measures what
  a company shows a customer *before* they buy, which is the decision point and what the DMCC subscription rules
  regulate (expected Jan 2027, not yet formally confirmed). The next step is a logged-in mode using H's desktop agent on
  the user's own machine, so it can walk the real cancel flow inside their account; we left it out today because it
  needs real credentials.
- **"Couldn't a search engine do this?"** It can find a policy page; it can't tell you that Virgin Media's phone
  number only appears deep in the help pages, or that PureGym's help centre has no contact details at all. That is
  discoverability, and you only get it by navigating.
- **"How reliable is it?"** Answers are schema-validated, and anything that doesn't validate shows as *unverified*,
  never as a zero. If the cancel check fails there is no letter grade at all, just a "?". An independent review
  found real scoring bugs (an empty Trustpilot page scored 100; a "no refunds" policy scored 92) and we fixed them
  today. Grades can still move between runs because live sites and agent paths vary; the findings above are the
  ones that repeated in every run.
- **"Can a website game it?"** Agents are read-only, only http(s) evidence links are shown, and the grade comes from
  code, not from the model.
- **"Who pays?"** Shoppers free, as a check at the moment of purchase. Companies pay to audit and fix their own
  exits. Comparison sites and consumer groups license the data.
- **"Why these weights?"** Cancel 35%, refunds 25%, human 20%, reviews 20%. These are judgement calls, in one place
  (`exitscore/scoring.py`), and shown openly.

## 5. Submission (HoloVerse via the holoverse skill)

- **Title:** Exit Score
- **Tagline:** Check the exit before you buy: four agents find how hard it is to cancel, return and reach a
  human, then check reviews.
- **Try task:** Run an Exit Score audit for PureGym (puregym.com).
- **Link:** https://github.com/aswin-giridhar/exit-score
- **Spec:** `holoverse/exit-score/agent.json`: an `exit-score` manager delegating in parallel to four browser
  subagents, each with a typed `answer_format`, generated from the same probe definitions as the web app.

## 6. X post (for the £250 best-post prize)

> Before you subscribe to anything, would you like to know how hard it is to leave?
>
> At the H Company Computer Use Hackathon in London we built Exit Score: 4 AI agents click through a
> company's real website to find how to cancel, get a refund and reach a human, then check it against reviews.
>
> Today they found one big UK broadband provider you can't cancel online, and a gym chain with no phone number
> anywhere on its site.
>
> Check the exit before you buy. 🚪
> github.com/aswin-giridhar/exit-score

(Add H Company's X handle and a 20s screen recording of the four live cards. Naming companies in a
public post is your call; the version above doesn't.)
