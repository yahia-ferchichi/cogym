# CoGym Design System — research-backed visual language

Derived from a deep-research pass (peer-reviewed + design sources, adversarially
verified). The redesign optimizes the **aesthetic-usability effect**: a beautiful,
*prototypical* (category-conventional) interface is perceived as more usable, more
credible, and more trustworthy — and that judgment forms viscerally in the first
~2–3 seconds. So aesthetics is a real product investment, not polish.

## Evidence we relied on (confirmed)
- **Aesthetic-usability effect** — beauty↑ ⇒ perceived usability↑ (r≈0.66–0.71; d=0.86 in a functionally-identical-app RCT). Invest in visual quality. (NN/g; Tractinsky 2000; Perrig 2023)
- **Visual credibility is visceral** — identical content looks more credible with better aesthetics (amelioration effect), judged in ~2–3s. (Robins & Holmes 2008)
- **Prototypicality** — conforming to category conventions raises beauty, usability, and trust (explained 29–68% of trust variance). Keep familiar fitness-app patterns. (Miniukovich & Figl 2023)
- **Dark mode**: never pure black bg / pure white text — use elevated greys + tiered off-white text to avoid halation and preserve elevation. (Material dark spec; corroborated)
- **Type**: a display + UI dual-font system reads premium (Strava = Inter UI + display face). We keep **Oswald** (condensed, athletic display) + **Inter** (data/UI).
- **Motivation via loss aversion** (streaks/goals) is real but double-edged → pair with an **encouraging, kind tone** (Gentler Streak won an Apple Design Award for exactly this). Celebrate, never shame.
- **Semantic color** (WHOOP) — every hue carries meaning; no arbitrary accents.

## Explicitly REFUTED (do NOT design around these)
- Color→emotion mappings (blue=calm, red=energy…), red-arousal physiology — folklore.
- "Points / confetti / micro-interactions trigger dopamine" — unsupported.
→ Use color for **brand + semantics + clarity**, and motion for **legibility & delight**, not as pseudo-psychological behavior levers. Verify contrast with **WCAG AA**, not vibes.

## Tokens (the binding spec — see app.css `:root`)
**Surfaces (elevated, never #000):** bg `#0F1216` · surface `#161A20` · surface-2 `#1E242C` · surface-3 `#262E39` (inputs) · border `#283039` · border-strong `#39424E`
**Text tiers (WCAG AA on bg):** text `#ECEEF2` (~primary) · muted `#9AA4B2` (secondary) · faint `#6A7380` (tertiary)
**Brand + semantic accents (refined, not neon):** brand/green `#19D981` (+ deep `#0FB46B` for gradients/press) · accent (data) `#5AA9FF` · gold (PR) `#FFC93C` · warn/orange `#FF7A45` · danger `#FF5C5C`
**Gradients:** brand `linear-gradient(135deg,#23E58D,#0FB46B)` · hero veil for depth.
**Radii:** sm 10 · md 14 · lg 20 · pill 999. **Motion:** 160–220ms `cubic-bezier(.4,0,.2,1)`.
**Elevation (dark = soft shadow + faint top highlight + subtle border):** see `--shadow-*`.

## Principles in use
1. One **brand green** for "go/done/progress"; **gold** only for PR/achievement; **orange** only for at-risk; **accent blue** for data/secondary. Nothing decorative.
2. Generous spacing + larger radii + soft depth → premium, calm, trustworthy.
3. Big **Oswald** numbers for stats/PRs (the brag moments); Inter everywhere else.
4. Encouraging copy; celebrate wins; never punish misses.
