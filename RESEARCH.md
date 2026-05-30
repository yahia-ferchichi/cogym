# CoGym — Retention & Engagement Research

_Deep research into the psychology, sports science, and product mechanics that keep fitness users
coming back — and exactly how each finding is applied in CoGym. Sources listed at the end._

The guiding rule throughout: **build honest habit loops that drive real user success.** Loss-aversion
and streaks are powerful, but guilt-based retention backfires; durable retention comes from genuine
value + intrinsic motivation. Every mechanic below is chosen to make the user actually fitter and
more consistent, not to trap them.

---

## 1. The churn reality (why this matters)

- **~80% of fitness-app users quit within 30 days.** ~71% are gone by month 3.
- **The first two weeks decide everything:** users who log **fewer than 3 workouts in their first 14
  days churn at 3–4× the rate** of those who form a weekly habit.
- Motivation follows a curve: high in week 1, **dips around week 3**, hits a **guilt/quit crisis near
  week 6.**
- Top churn drivers: **onboarding friction**, **no early win**, no personalization/progress, cost.

**→ Applied in CoGym:**
- Onboarding is one screen with smart defaults (~30s) — minimal friction. We do **not** add identity
  quizzes or body-stat gates that research shows shed users.
- The TODAY home delivers an **instant first win**: a ready-to-do plan + one-tap "Start workout."
- **Activation focus:** the product nudges toward "3 sessions in your first 2 weeks" as the make-or-
  break habit threshold.

## 2. Self-Determination Theory — the backbone of adherence

Sustained, intrinsic motivation requires three needs (autonomously-motivated exercisers adhere far
longer and reach flow):

- **Autonomy** — choices made for personal reasons, low pressure.
- **Competence** — structure, positive feedback, realistic goals, visible improvement.
- **Relatedness** — connection with others.

**→ Applied in CoGym:**
- **Autonomy:** the coach proposes, never dictates — you can edit the plan, swap, or ask the AI to
  adjust it; you chose your goal/split.
- **Competence:** deterministic, trustworthy metrics; **progressive overload with reasons**
  ("last set felt easy — add 2.5kg"); **weekly volume-per-muscle vs science-based landmarks**;
  visible PR/e1RM progression; achievements as proof of capability.
- **Relatedness (single-user today):** **shareable progress cards** provide social proof and a
  growth loop now; a friends/clubs layer is roadmapped (see §6).

## 3. Identity-based habits (Atomic Habits, James Clear)

> "Every action you take is a vote for the type of person you wish to become."

Lasting change is **identity change**, not outcome-chasing. "I am a runner" beats "I'm trying to
run more." The mechanism: cast small votes → accumulate evidence → belief shifts.

**→ Applied in CoGym (zero added friction):**
- Every logged session is framed as a **"vote"**: *"That's vote #12 toward becoming someone who
  trains."* Total sessions = visible evidence of the new identity.
- Coach copy speaks to identity, not just numbers ("you're becoming the kind of person who shows up").

## 4. Streaks & loss aversion — done the *honest* way

- Streaks are the single most powerful retention mechanic (loss aversion: losing hurts ~2× as much
  as gaining feels good). Duolingo's flame is the canonical example.
- **But:** punishing missed days breeds guilt → abandonment. The fixes the best apps use:
  1. **Forgiveness / streak freeze** (1–2, ideally *earned*) so one slip doesn't nuke progress —
     turning loss aversion *for* the user (you protect what you invested).
  2. **Graceful failure:** no sad mascot — show *"Best: 23 days. Start a fresh run."*
  3. **At-risk nudge** before the streak breaks.

**→ Applied in CoGym — and adapted for lifting specifically:**
- A naïve daily streak is *wrong* for strength training (rest days are mandatory). CoGym leads with a
  **Week Streak = consecutive weeks you hit your training goal**, which rewards real consistency and
  never punishes recovery.
- **Built-in forgiveness:** the week streak tolerates **one missed week** (a "rest week") before it
  breaks — the freeze mechanic, made automatic and guilt-free. We surface "🛡️ rest week protected."
- **At-risk nudge:** "Train once more this week to keep your N-week streak."
- **Graceful reset:** when it lapses we show your best run and invite a clean restart — no guilt.
- A fun **day streak** is kept as a secondary metric/achievement, never the primary pressure.

## 5. Sports science — credibility = competence

Coaching that's *correct* builds trust (a competence need). Evidence base used by the coach engine:

- **Progressive overload:** load progression and rep progression produce ~equal hypertrophy/strength
  gains over 8–10 weeks → CoGym progresses load *and* respects rep targets, autoregulated by RPE.
- **Rep ranges:** strength = low reps/high intensity (≈3–6×low), hypertrophy = the classic **6–12**,
  fat-loss/endurance = higher reps. CoGym's schemes match.
- **Volume landmarks:** hypertrophy sweet spot **~10–20 sets per muscle per week** (min ~4; gains
  plateau and recovery suffers beyond ~20). → CoGym shows **weekly sets per muscle vs this landmark**
  (under-target / optimal / high) — real programming insight most "logger" apps lack.
- **RPE & deloads:** productive work at **RPE 7–9**; deload (**RPE 5–6**) every **3–8 weeks**.
  → readiness logic backs off on accumulated fatigue; deload guidance is roadmapped.

## 6. Growth & social proof (turning users into a loop)

- People trust peer recommendations; **social/streak apps see ~5× the retention** of solo models.
  Strava's entire moat is social (Kudos, segments, clubs).
- **Shareable artifacts** (progress cards, recaps) are low-cost viral loops; referral programs with
  **tiered rewards** reward both casual and power referrers.

**→ Applied / roadmapped in CoGym:**
- **Now:** one-tap **shareable progress card** (PR / streak / weekly recap) as a PNG — social proof +
  organic growth, and a competence reward.
- **Roadmapped:** friends + kudos, weekly challenges, and a tiered referral program (needs accounts —
  ROADMAP P0). Push/email re-engagement timed to the week-3 dip and week-6 crisis.

---

## Feature scorecard (research → build)

| Research finding | CoGym feature | Status |
|---|---|---|
| First-2-weeks activation decides churn | One-tap plan + first-win flow; 3-session activation framing | ✅ + ongoing |
| SDT competence | Volume-per-muscle vs landmarks, PR tracking, reasoned overload | ✅ |
| SDT autonomy | Editable/AI-adjustable plans, chosen goals | ✅ |
| Identity habits | "Vote #N" reinforcement + identity copy | ✅ |
| Honest streaks + forgiveness | Week streak w/ 1-week grace, at-risk nudge, graceful reset | ✅ |
| Loss aversion, no guilt | Best-run-on-reset, protected rest week | ✅ |
| Social proof / viral loop | Shareable progress card (PNG) | ✅ |
| Relatedness (full) | Friends, kudos, challenges, referrals | 🔜 Roadmap (needs accounts) |
| Re-engagement at week 3 / 6 | Push/email lifecycle | 🔜 Roadmap (needs hosting+accounts) |
| Deload periodization | Auto deload recommendations | 🔜 Roadmap (Pro) |

---

## Sources

Retention & churn psychology:
- [Fitness App Retention: What the Top Apps Do Differently — productgrowth.in](https://productgrowth.in/insights/healthtech/fitness-app-retention/)
- [Why Most Fitness Apps Lose 80% of Users in 30 Days — vocal.media](https://vocal.media/01/why-most-fitness-apps-lose-80-of-users-in-30-days)
- [Why do users abandon fitness apps? — Autentika](https://autentika.com/blog/why-do-users-abandon-fitness-apps)
- [Fitness App Retention & Churn Benchmarks 2026 — retentioncheck.com](https://retentioncheck.com/churn-benchmarks/fitness-apps)
- [13 Strategies to Increase Fitness App Engagement — Orangesoft](https://orangesoft.co/blog/strategies-to-increase-fitness-app-engagement-and-retention)
- [Continued usage of mobile fitness applications: a systematic review — Springer](https://link.springer.com/article/10.1007/s11301-025-00537-1)

Gamification & streaks:
- [How Gamification Catapulted Duolingo, Strava, Forest — CitrusBits](https://citrusbits.com/how-gamification-has-catapulted-duolingo-strava-and-forest-to-the-top-of-their-respective-app-categories/)
- [How Strava Uses Gamification — Trophy](https://trophy.so/blog/strava-gamification-case-study)
- [Duolingo Gamification Case Study — Trophy](https://trophy.so/blog/duolingo-gamification-case-study)
- [What Happens When Users Lose Their Streaks — Trophy](https://trophy.so/blog/what-happens-when-users-lose-streaks)
- [The Psychology Behind Duolingo's Streak Feature — JustAnotherPM](https://www.justanotherpm.com/blog/the-psychology-behind-duolingos-streak-feature)
- [How Loss Aversion Psychology Transforms App Retention — Glance](https://thisisglance.com/learning-centre/how-can-loss-aversion-psychology-transform-app-retention)

Behavioral science & identity:
- [Self-Determination Theory — PositivePsychology.com](https://positivepsychology.com/self-determination-theory/)
- [Exercise, physical activity, and self-determination theory: a systematic review — Springer/IJBNPA](https://link.springer.com/article/10.1186/1479-5868-9-78)
- [Self-Determination & Exercise Adherence — PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC4519215/)
- [Identity-Based Habits — James Clear](https://jamesclear.com/identity-based-habits)
- [Atomic Habits Summary — James Clear](https://jamesclear.com/atomic-habits-summary)

Sports science:
- [Understanding Progressive Overload — rpe.training](https://rpe.training/guides/understanding-progressive-overload/)
- [Progressive Overload (science-backed) — Jefit](https://www.jefit.com/wp/guide/progressive-overload-in-2026-the-science-backed-guide-to-continuous-strength-gains/)
- [How Many Reps for Progressive Overload — Setgraph](https://setgraph.app/ai-blog/how-many-reps-for-progressive-overload)
- [RPE, Intensity & Deloads — Reshape](https://www.reshapeapp.ai/blog/rpe-intensity-guide)

Growth & referrals:
- [Top Fitness Marketing Ideas 2025 — Stack Influence](https://stackinfluence.com/top-fitness-marketing-ideas-2025/)
- [Referral Program Best Practices 2025 — Viral Loops](https://viral-loops.com/blog/referral-program-best-practices-in-2025/)
