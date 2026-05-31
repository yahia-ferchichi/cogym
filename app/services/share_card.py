"""Server-rendered shareable progress card (PNG).

A one-tap, screenshot-ready image of the user's progress — social proof and an
organic growth loop (research: shareable artifacts + social mechanics drive ~5×
retention vs solo apps). Rendered with Pillow so it works without a frontend
canvas and looks identical everywhere.
"""

from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from app.services import coach_service, profile_service

W, H = 1080, 1350
BG = (14, 17, 23)
SURFACE = (26, 29, 35)
GREEN = (0, 255, 135)
BLUE = (0, 212, 255)
TEXT = (250, 250, 250)
MUTED = (139, 145, 155)

_FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _font(size: int, bold: bool = False):
    order = _FONT_CANDIDATES if bold else _FONT_CANDIDATES[1:] + _FONT_CANDIDATES[:1]
    for path in order:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _center(draw, y, text, font, fill):
    w = draw.textlength(text, font=font)
    draw.text(((W - w) / 2, y), text, font=font, fill=fill)


def _hero(insights):
    """Big number: week streak, else day streak, else total workouts."""
    if insights.week_streak >= 1:
        return str(insights.week_streak), "WEEK STREAK"
    if insights.current_streak >= 1:
        return str(insights.current_streak), "DAY STREAK"
    return str(insights.total_workouts), "WORKOUTS LOGGED"


def _stat_trio(insights, best_e1rm, units_lb):
    """Up to 3 supporting stats that never repeat the hero metric (no 'DAY STREAK'
    shown twice). Order: total, the *other* streak, top lift."""
    _, hero_label = _hero(insights)
    trio = []
    if hero_label != "WORKOUTS LOGGED":
        trio.append((str(insights.total_workouts), "TOTAL"))
    # A streak that isn't the hero.
    if hero_label == "WEEK STREAK" and insights.current_streak >= 1:
        trio.append((str(insights.current_streak), "DAY STREAK"))
    elif hero_label != "WEEK STREAK" and insights.week_streak >= 1:
        trio.append((str(insights.week_streak), "WK STREAK"))
    elif hero_label != "DAY STREAK" and insights.longest_streak >= 1:
        trio.append((str(insights.longest_streak), "BEST STREAK"))
    if best_e1rm:
        val = best_e1rm[1] * 2.2046226 if units_lb else best_e1rm[1]
        trio.append((f"{val:.0f}{'lb' if units_lb else 'kg'}", best_e1rm[0].upper()[:12]))
    return trio[:3]


def render_card(db: Session) -> bytes:
    profile = profile_service.get_or_create(db)
    insights = coach_service.get_insights(db)
    name = (profile.name or "").strip()

    best_e1rm = None
    try:
        from sqlalchemy import func, select

        from app.db.models import ComputedMetric

        row = db.execute(
            select(ComputedMetric.exercise_name, func.max(ComputedMetric.estimated_1rm)).group_by(
                ComputedMetric.exercise_name
            )
        ).all()
        prs = [(n, e) for n, e in row if e]
        if prs:
            best_e1rm = max(prs, key=lambda x: x[1])
    except Exception:
        best_e1rm = None

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # Top accent bar
    d.rectangle([0, 0, W, 12], fill=GREEN)

    # Wordmark
    d.text((80, 70), "CO", font=_font(64, bold=True), fill=TEXT)
    co_w = d.textlength("CO", font=_font(64, bold=True))
    d.text((80 + co_w, 70), "GYM", font=_font(64, bold=True), fill=GREEN)
    d.text((84, 150), "AI FITNESS COACH", font=_font(26, bold=True), fill=MUTED)

    # Hero stat — week streak if any, else day streak, else total workouts
    big, label = _hero(insights)

    hero_font = _font(380, bold=True)
    hw = d.textlength(big, font=hero_font)
    d.text(((W - hw) / 2, 300), big, font=hero_font, fill=GREEN)
    _center(d, 730, label, _font(60, bold=True), TEXT)

    # Identity line
    who = name if name else "I"
    line = f"{who} — becoming someone who trains {insights.weekly_goal}× a week."
    _center(d, 840, line, _font(34), MUTED)

    # Weekly goal progress bar
    bar_x, bar_w, bar_y = 120, W - 240, 960
    d.rounded_rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + 36], 18, fill=SURFACE)
    pct = min(1.0, insights.week_sessions / max(1, insights.weekly_goal))
    if pct > 0:
        d.rounded_rectangle([bar_x, bar_y, bar_x + int(bar_w * pct), bar_y + 36], 18, fill=GREEN)
    _center(
        d, 1010, f"{insights.week_sessions}/{insights.weekly_goal} sessions this week",
        _font(30), MUTED,
    )

    # Stat trio — distinct from the hero (never shows the same streak twice)
    stats = _stat_trio(insights, best_e1rm, (profile.units or "kg") == "lb")
    seg = W / len(stats) if stats else W
    for i, (val, lab) in enumerate(stats):
        cx = seg * i + seg / 2
        vfont = _font(70, bold=True)
        vw = d.textlength(val, font=vfont)
        d.text((cx - vw / 2, 1090), val, font=vfont, fill=BLUE)
        lfont = _font(26, bold=True)
        lw = d.textlength(lab, font=lfont)
        d.text((cx - lw / 2, 1175), lab, font=lfont, fill=MUTED)

    # Footer
    d.rectangle([0, H - 70, W, H], fill=SURFACE)
    _center(d, H - 52, "Powered by my CoGym AI coach", _font(30, bold=True), GREEN)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
