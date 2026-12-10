"""Draw the last year of GitHub contributions with a Fourier series.

Usage: python3 scripts/contributions.py <github-user> <output.svg> [--html saved.html]

Each day of the year sits at an angle around a circle, and busier days push the
curve outward. That closed curve is decomposed with a discrete Fourier transform
and redrawn by a chain of rotating circles (epicycles): every circle spins at one
frequency, and the tip of the chain traces the year. The stats form with the same
falling-letter effect as the header.

Reads GitHub's public contribution calendar (the one on the profile page), which
counts private contributions when "Include private contributions" is on.
Standard library only, so the workflow needs no installs.
"""

from __future__ import annotations

import cmath
import datetime as dt
import math
import random
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # works with python -I too
from generate_svgs import BLUE, GREEN, MONO, VIOLET, WIDTH, escape, form_text  # noqa: E402

HEIGHT = 320
CX, CY = 250.0, 162.0  # centre of the year
R_BASE, R_MAX = 40.0, 132.0  # radius of a quiet day and of the busiest day
TERMS = 36  # rotating circles in the chain
PERIOD = 16.0  # seconds for the chain to trace the whole year once
BEGIN = 0.8  # when the chain starts drawing
STATS_X = 540


# ----------------------------------------------------------------------- data
def fetch_html(user: str) -> str:
    request = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={"User-Agent": "profile-contributions-renderer"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def parse_calendar(html: str) -> list[tuple[dt.date, int]]:
    """(date, contribution count) for every day in the calendar (about 53 weeks)."""
    tips: dict[str, str] = {}
    for match in re.finditer(r"<tool-tip\b([^>]*)>([^<]*)</tool-tip>", html):
        target = re.search(r'\bfor="([^"]+)"', match.group(1))
        if target:
            tips[target.group(1)] = match.group(2).strip()

    days: list[tuple[dt.date, int]] = []
    for match in re.finditer(r"<td\b[^>]*\bContributionCalendar-day\b[^>]*>", html):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', match.group(0)))
        if "data-date" not in attrs:
            continue
        count = re.match(r"([\d,]+) contributions?", tips.get(attrs.get("id", ""), ""))
        days.append((dt.date.fromisoformat(attrs["data-date"]), int(count.group(1).replace(",", "")) if count else 0))

    days.sort()
    if len(days) < 300:
        raise SystemExit(f"Expected about a year of days in the calendar, found {len(days)}; the page format may have changed.")
    return days


def longest_streak(days: list[tuple[dt.date, int]]) -> int:
    best = run = 0
    for _, count in days:
        run = run + 1 if count else 0
        best = max(best, run)
    return best


# ----------------------------------------------------------------------- math
def activity_curve(counts: list[int]) -> list[complex]:
    """One point per day: angle = time of year (clockwise from the top), radius = activity.
    Counts are log-scaled and smoothed around the circle so one huge day doesn't dominate."""
    n = len(counts)
    raw = [math.log1p(c) for c in counts]
    sigma = 2.5
    kernel = [math.exp(-(k * k) / (2 * sigma * sigma)) for k in range(-8, 9)]
    smooth = [sum(w * raw[(i + k - 8) % n] for k, w in enumerate(kernel)) / sum(kernel) for i in range(n)]
    peak = max(smooth) or 1.0
    points = []
    for i, v in enumerate(smooth):
        theta = -math.pi / 2 + 2 * math.pi * i / n
        r = R_BASE + (R_MAX - R_BASE) * v / peak
        points.append(complex(r * math.cos(theta), r * math.sin(theta)))
    return points


def dft(points: list[complex]) -> tuple[complex, list[tuple[int, complex]]]:
    """Centre offset and the TERMS strongest (frequency, coefficient) pairs, largest first."""
    n = len(points)
    coefficients = []
    for f in range(-(n // 2), n - n // 2):
        c = sum(p * cmath.exp(-2j * math.pi * f * k / n) for k, p in enumerate(points)) / n
        coefficients.append((f, c))
    centre = next(c for f, c in coefficients if f == 0)
    rest = sorted(((f, c) for f, c in coefficients if f != 0), key=lambda fc: -abs(fc[1]))
    return centre, rest[:TERMS]


def series_at(centre: complex, terms: list[tuple[int, complex]], s: float) -> complex:
    return centre + sum(c * cmath.exp(2j * math.pi * f * s) for f, c in terms)


# ----------------------------------------------------------------------- draw
def hand(centre: complex, terms: list[tuple[int, complex]]) -> str:
    """A straight hand from the centre to the tip of the Fourier series, sweeping the year.
    Positions are keyed at the same evenly spaced samples as the trace, so the line grows
    exactly under the tip. The ring is the series' strongest term, its main circle."""
    samples = 360
    pts = [series_at(centre, terms, j / samples) for j in range(samples + 1)]
    xs = ";".join(f"{CX + p.real:.1f}" for p in pts)
    ys = ";".join(f"{CY + p.imag:.1f}" for p in pts)
    moves = ";".join(f"{CX + p.real:.1f},{CY + p.imag:.1f}" for p in pts)
    timing = f'dur="{PERIOD}s" begin="{BEGIN}s" repeatCount="indefinite"'
    first = pts[0]
    ring_radius = abs(terms[0][1])
    return (
        f'<circle cx="{CX + centre.real:.2f}" cy="{CY + centre.imag:.2f}" r="{ring_radius:.2f}" fill="none" '
        f'stroke="{BLUE}" stroke-opacity="0.7" stroke-width="0.8"/>'
        f'<g opacity="0"><set attributeName="opacity" to="1" begin="{BEGIN}s"/>'
        f'<line x1="{CX}" y1="{CY}" x2="{CX + first.real:.1f}" y2="{CY + first.imag:.1f}" '
        f'stroke="#c9d1d9" stroke-opacity="0.7" stroke-width="1" stroke-linecap="round">'
        f'<animate attributeName="x2" values="{xs}" {timing}/>'
        f'<animate attributeName="y2" values="{ys}" {timing}/></line>'
        f'<g transform="translate({CX + first.real:.1f},{CY + first.imag:.1f})">'
        f'<animateTransform attributeName="transform" type="translate" values="{moves}" {timing}/>'
        f'<circle r="7" fill="{GREEN}" fill-opacity="0.25"/><circle r="3.2" fill="#d7ffe0" filter="url(#glow)"/></g></g>'
    )


def trace(centre: complex, terms: list[tuple[int, complex]]) -> str:
    """The curve the hand draws. Its dash offset follows the tip by arc length,
    keyed per sample, so the line grows exactly under the tip; a bright comet then rides it."""
    samples = 360
    pts = [series_at(centre, terms, j / samples) for j in range(samples + 1)]
    cumulative = [0.0]
    for a, b in zip(pts, pts[1:]):
        cumulative.append(cumulative[-1] + abs(b - a))
    total = cumulative[-1]
    d = "M" + " L".join(f"{CX + p.real:.1f},{CY + p.imag:.1f}" for p in pts) + " Z"
    key_times = ";".join(f"{j / samples:.4f}" for j in range(samples + 1))
    draw = ";".join(f"{total - length:.1f}" for length in cumulative)
    comet_len = 0.09 * total
    comet = ";".join(f"{comet_len - length:.1f}" for length in cumulative)
    return (
        f'<path d="{d}" fill="url(#area)" opacity="0">'
        f'<animate attributeName="opacity" to="1" begin="{BEGIN + PERIOD:.1f}s" dur="1.5s" fill="freeze"/></path>'
        f'<path d="{d}" fill="none" stroke="{GREEN}" stroke-width="1.6" stroke-linejoin="round" '
        f'stroke-dasharray="{total + 2:.1f}" stroke-dashoffset="{total:.1f}">'
        f'<animate attributeName="stroke-dashoffset" values="{draw}" keyTimes="{key_times}" '
        f'dur="{PERIOD}s" begin="{BEGIN}s" fill="freeze"/></path>'
        f'<path d="{d}" fill="none" stroke="#d7ffe0" stroke-width="2.4" stroke-linecap="round" filter="url(#glow)" '
        f'stroke-dasharray="{comet_len:.1f} {total + comet_len:.1f}" stroke-dashoffset="{comet_len:.1f}" opacity="0">'
        f'<set attributeName="opacity" to="1" begin="{BEGIN}s"/>'
        f'<animate attributeName="stroke-dashoffset" values="{comet}" keyTimes="{key_times}" '
        f'dur="{PERIOD}s" begin="{BEGIN}s" repeatCount="indefinite"/></path>'
    )


def dial(days: list[tuple[dt.date, int]]) -> str:
    """Guide rings, month spokes and labels, and the 'today' mark at the top."""
    n = len(days)
    parts = [
        f'<circle cx="{CX}" cy="{CY}" r="{R_BASE}" fill="none" stroke="#30363d" stroke-dasharray="2 4"/>',
        f'<circle cx="{CX}" cy="{CY}" r="{R_MAX}" fill="none" stroke="#21262d"/>',
    ]
    for i, (date, _) in enumerate(days):
        if date.day != 1 or min(i, n - i) < 14:
            continue
        theta = -math.pi / 2 + 2 * math.pi * i / n
        cos, sin = math.cos(theta), math.sin(theta)
        parts.append(
            f'<line x1="{CX + R_BASE * cos:.1f}" y1="{CY + R_BASE * sin:.1f}" x2="{CX + (R_MAX + 4) * cos:.1f}" '
            f'y2="{CY + (R_MAX + 4) * sin:.1f}" stroke="#21262d"/>'
            f'<text x="{CX + (R_MAX + 17) * cos:.1f}" y="{CY + (R_MAX + 17) * sin + 3.5:.1f}" class="month">{date.strftime("%b")}</text>'
        )
    parts.append(
        f'<line x1="{CX}" y1="{CY - R_BASE + 6}" x2="{CX}" y2="{CY - R_MAX - 6}" stroke="{VIOLET}" stroke-opacity="0.6" stroke-dasharray="1 3"/>'
        f'<text x="{CX}" y="{CY - R_MAX - 12}" class="today">today</text>'
    )
    return "".join(parts)


def render(calendar: list[tuple[dt.date, int]]) -> str:
    days = calendar[-365:]
    counts = [c for _, c in calendar]
    total, active, streak = sum(counts), sum(1 for c in counts if c), longest_streak(calendar)

    centre, terms = dft(activity_curve([c for _, c in days]))

    stats, _ = form_text(
        random.Random(5),
        [
            (STATS_X, 132, [(f"{total:,}", "num"), (" contributions in the last year", "dim")]),
            (STATS_X, 164, [(str(active), "num"), (" active days", "dim")]),
            (STATS_X, 196, [(f"{streak}-day", "num"), (" longest streak", "dim")]),
        ],
        first_landing=0.4,
        span=2.2,
        top=-10,
    )
    summary = f"{total:,} contributions in the last year, {active} active days, longest streak {streak} days."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title">
  <title id="title">GitHub contributions drawn by a Fourier series: {escape(summary)}</title>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#161b22"/>
    </linearGradient>
    <radialGradient id="area" cx="{CX}" cy="{CY}" r="{R_MAX}" gradientUnits="userSpaceOnUse">
      <stop offset="0.4" stop-color="{GREEN}" stop-opacity="0"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0.18"/>
    </radialGradient>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .month {{ font-family: {MONO}; font-size: 10.5px; fill: #6e7681; text-anchor: middle; }}
      .today {{ font-family: {MONO}; font-size: 10.5px; fill: {VIOLET}; text-anchor: middle; }}
      .glyph {{ font-family: {MONO}; font-size: 14px; }}
      .trail {{ font-family: {MONO}; font-size: 14px; fill: {GREEN}; }}
      .landing {{ fill: {GREEN}; }}
    </style>
  </defs>
  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="16" fill="url(#bg)" stroke="#30363d"/>
  {dial(days)}
  {trace(centre, terms)}
  {hand(centre, terms)}
  {stats}
</svg>
"""


def main() -> None:
    args = sys.argv[1:]
    if len(args) < 2:
        raise SystemExit(__doc__)
    user, output = args[0], Path(args[1])
    html = Path(args[args.index("--html") + 1]).read_text(encoding="utf-8") if "--html" in args else fetch_html(user)
    days = parse_calendar(html)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(days), encoding="utf-8")
    print(f"wrote {output} ({len(days)} days, {sum(c for _, c in days):,} contributions)")


if __name__ == "__main__":
    main()
