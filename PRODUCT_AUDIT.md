# CoGym — Product Audit

_Phase 2 — findings ranked by impact on retention, satisfaction, and monetization._

Scoring: **Impact** (revenue/retention leverage) and **Effort** are 1–5. Findings are ordered by
impact-to-effort.

---

## TOP FINDINGS (ranked)

| # | Finding | Impact | Effort | Status after this evolution |
|---|---------|:------:|:------:|------|
| 1 | No answer to "what do I do today?" — coach value is buried | 5 | 3 | **Fixed** — TODAY home is the new front door |
| 2 | No onboarding / personalization → AI can't actually coach | 5 | 3 | **Fixed** — 5-step wizard + profile-aware coach |
| 3 | No habit loop → no reason to return tomorrow | 5 | 3 | **Fixed** — weekly goal, streak, milestones, achievements |
| 4 | PRs not celebrated → biggest motivation event wasted | 4 | 1 | **Fixed** — PR + achievement celebrations on log |
| 5 | No monetization surface | 5 | 4 | **Designed + scaffolded** — free/premium, upgrade triggers |
| 6 | Suggestion ignores goals & split | 4 | 2 | **Fixed** — profile-driven daily plan |
| 7 | Logging-first IA, weak mobile | 3 | 3 | **Improved** — top-tab nav, responsive cards |
| 8 | No weekly review / progress narrative | 4 | 2 | **Added** — insights + weekly review |
| 9 | Trust: no provenance, weak empty/error states | 3 | 2 | **Improved** — explainers, empty states |
| 10 | No body-weight / measurement tracking | 3 | 3 | Roadmapped (P1) |

---

## First impression

- **Trust:** Medium. Clean theme reads "real product," but an empty dark grid with no guidance
  reads "unfinished tool." Deterministic metrics help once data exists.
- **Professionalism:** Good visual identity; let down by sidebar-driven flow and silent empty states.
- **Clarity:** Low for a newcomer — it isn't obvious what to do first or what the app is *for*.
- **Value proposition:** Implicit ("log workouts"), not the compelling one ("a coach in your pocket").

**Fix applied:** A coach greeting + a daily plan card is the first thing a returning user sees. New
users get an onboarding wizard that states the value prop and personalizes immediately.

## User experience

- **Navigation:** Two tabs + a sidebar of actions. Primary action (log) and key value (suggest)
  are both in the sidebar — easy to miss. **Fix:** promoted to top-level tabs and the home screen.
- **Cognitive load:** The dashboard shows a week grid, 4 metrics, an editable table, and a heatmap
  all at once. Reasonable for power users, overwhelming for new ones. **Fix:** TODAY home leads with
  one clear next action; depth lives in PLAN/PROGRESS.
- **Friction:** Logging requires opening the sidebar and typing. **Fix:** quick-log on the home
  screen + accept the coach's plan in one click.
- **Discoverability:** Suggest, chat, and stats are all hidden. **Fix:** surfaced on home.

## Mobile experience

- Streamlit's collapsed sidebar is awkward on phones; wide `data_editor` tables overflow; the
  floating chat overlaps content. **Fixes applied:** top-tab navigation (no reliance on sidebar for
  core flows), card-based layouts that stack, and a chat toggle that doesn't block the home CTA.
  Full native-grade mobile remains a roadmap item (Streamlit ceiling).

## Fitness value

- **Usefulness:** Good logging, weak prescription. A lifter's recurring need is *programming* — what
  to do and when to push or back off. **Fix:** profile-aware daily plan with progressive-overload
  logic and readiness.
- **Coaching quality:** The chat is generic; suggestions ignore goals. **Fix:** profile context
  (goal, level, frequency, equipment) is injected into both.
- **Motivation:** Numbers without narrative. **Fix:** streaks, weekly goal progress, milestones,
  PR celebrations, encouraging copy.
- **Progress tracking:** Charts are solid — kept and elevated into PROGRESS.

## Retention

- **Habit loops:** None today. **Fix:** the Hooked loop — trigger (daily plan + streak), action
  (log/accept), variable reward (PRs, achievements, encouraging insight), investment (history,
  streak, profile that makes tomorrow's coaching better).
- **Re-engagement:** No nudges. **Designed:** streak-risk messaging in-app; push/email roadmapped.
- **Goal systems:** None today → weekly session goal derived from chosen frequency; milestones.
- **Progress systems:** Achievements, milestones, PR board, weekly review.

## Monetization

- **Upgrade opportunities:** None today. **Designed:** see `MONETIZATION_PLAN.md`. Natural paywall
  at unlimited AI coaching, advanced analytics, and full program generation.
- **Premium value:** The AI coach is the premium hook — daily personalized programming, unlimited
  chat, deep analytics, and adaptive periodization are worth paying for; basic logging stays free.

---

## Guiding principle for every change

Optimize for the user getting stronger and staying consistent. Use behavioral science (SDT,
goal-setting, Fogg, Hooked) to build *honest* habit loops — celebrate real wins, never fabricate
urgency or guilt. Long-term user success is the only durable path to revenue.
