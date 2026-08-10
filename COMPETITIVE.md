# CoGym — How We Win

_Competitive strategy. Where the incumbents are weak, and the wedge CoGym drives through._

## The landscape

| App | Strength | Weakness we exploit | Price/yr |
|-----|----------|---------------------|----------|
| **Strong** | Flawless, minimal logging; 3M+ users, 4.9★ | **No programming** — it logs, it never tells you *what to do today* | ~$30 |
| **Hevy** | Clean logging, social feed | Free tier crippled (4 routines, 3-mo history); missing exercises; weak support | ~$24 |
| **Fitbod** | Good adaptive algorithm | **$96/yr (4× Hevy)**; gamification is thin; ignores recovery/HRV; Android worse than iOS | ~$96 |
| **Jefit** | Huge exercise library | Cluttered, overwhelming UI | ~$70 |
| **Duolingo (analogy)** | Best-in-class habit loop | Daily-streak model is *wrong* for lifting (rest days matter) | — |

**The pattern:** the loggers (Strong, Hevy, Jefit) make *you* be the coach. The one real programmer
(Fitbod) is pricey, closed, not conversational, and gamifies thinly. **Nobody** combines a daily AI
coach + honest habit psychology + real programming science + a generous free tier.

## Our wedge: "the coach in your pocket," not another logbook

CoGym's home screen answers the question every other app makes you answer yourself —
**"what should I do today, and am I making progress?"** That single reframing is the whole strategy.

### Seven ways we win

1. **Coach-first, not log-first.** Strong/Hevy/Jefit open to an empty log. CoGym opens to a
   personalized plan with readiness and one-tap start. We remove the cognitive load they leave on the user.
2. **A real AI coach, conversational and free.** Profile-aware chat (form, nutrition, programming) on
   a free LLM (Groq). Fitbod's algorithm can't talk to you; the loggers have no AI at all.
3. **Honest, fitness-appropriate streaks.** We lead with a **week streak that forgives rest days and
   one missed week** — the guilt-free version of Duolingo's loss-aversion loop, adapted for lifting.
   Competitors either have no streak or copy the daily-streak model that punishes recovery.
4. **We surface the science (competence).** Weekly **volume-per-muscle vs the 10–20-set landmark**,
   RPE-autoregulated progressive overload with *reasons*. Most apps hide programming logic or lack it;
   we make the user feel — and become — more capable.
5. **Identity + shareable growth loop.** "Vote #N toward becoming someone who trains" (Atomic Habits)
   plus one-tap shareable progress cards = motivation *and* organic acquisition. Fitbod's gamification
   is described as "thin"; the loggers don't do identity at all.
6. **Price disruption.** Generous free tier (full logging, daily plans, metrics, streaks — no
   4-routine cap, no 3-month history wall like Hevy) and Pro at **$9.99/mo or $59.99/yr — ~40% under
   Fitbod.** Free is genuinely useful; Pro is the AI depth.
7. **Truly cross-platform, installable now.** One PWA installs on Android (APK or home screen) and
   iOS with no feature disparity — unlike Fitbod's weaker Android build — and ships from one codebase.

### Where we must not lose

- **Logging speed** (Strong's moat): keep NL + manual logging fast and frictionless. Roadmap: an
  in-gym "workout mode" with a rest timer (a top Hevy complaint is a flaky timer — easy win).
- **Exercise breadth** (Hevy/Jefit complaints about missing moves): expand the library + allow custom
  exercises so the coach never says "I don't know that lift."
- **Trust:** deterministic, non-hallucinated metrics — already a core design principle.

### The one-line pitch

> **Strong logs your workout. Fitbod plans it for $96. CoGym is the free AI coach that tells you what
> to do today, celebrates the wins, and actually makes you fitter — installable on your phone right now.**

## Beachhead → expansion

1. **Beachhead:** intermediate lifters frustrated that their logger won't program for them, and who
   balk at Fitbod's price. Win them with the free coach + honest streaks.
2. **Expand:** add the social/relatedness layer (friends, kudos, challenges, referrals) once accounts
   exist — this is where Strava-level retention and viral growth come from (ROADMAP P0/P1).
3. **Monetize:** convert on AI depth (unlimited coaching, adaptive periodization, recovery-aware
   programming — the thing *no* competitor does well).

Sources: see `RESEARCH.md`. Competitor specifics from public app reviews/comparisons (Just12Reps,
Sensai.fit, Setgraph, AnecdoteAI) — 2025–2026.
