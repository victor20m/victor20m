"""Generate the animated SVGs for the victor20m profile README.

Usage: python scripts/generate_svgs.py assets
Writes header.svg (typed terminal over falling code, plus an animated architecture
diagram) and stack.svg (tech chips). Animations are SMIL, so they play when GitHub
renders the SVG as an <img>. The output is deterministic (fixed random seed).
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from xml.sax.saxutils import escape

MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
CW = 8.4  # forced width of one monospace character at 14px (via textLength)

BLUE, VIOLET, GREEN, ORANGE = "#58a6ff", "#bc8cff", "#3fb950", "#f0883e"
WIDTH, HEIGHT, BAR = 960, 300, 52  # BAR: y of the line under the title bar


# ------------------------------------------------- text formed by falling code
TEXT_X = 36
CHAR_W = 8.6  # per-character advance at 14px; every character is placed explicitly
COLOURS = {
    "name": "#e6edf3", "out": "#c9d1d9", "hl1": "#d2a8ff", "hl2": "#79c0ff",
    "num": "#7ee787", "dim": "#8b949e",
}
BOLD = {"name", "hl1", "hl2", "num"}
LINES = [  # (baseline y, [(text, style)])
    (128, [("Victor", "name"), (" · software engineer · Montevideo, UY", "out")]),
    (178, [("AI agents", "hl1"), (" that work on ERP data,", "out")]),
    (204, [("and the ", "out"), ("web + mobile apps", "hl2"), (" teams run on.", "out")]),
]
FIRST_LANDING, LANDING_SPAN = 0.6, 3.4  # seconds: first landing, spread of all landings
FALL_SPEED, TRAIL = 260.0, 3  # px per second, trail length behind each falling letter


def form_text(
    rng: random.Random,
    lines: list[tuple[float, float, list[tuple[str, str]]]],
    *,
    first_landing: float,
    span: float,
    top: float,
) -> tuple[str, float]:
    """Letters fall from `top` down their own columns of code and land in random
    order. Each landing flashes a faint square in the letter's cell, then the
    letter sticks. `lines` holds (start x, baseline y, [(text, style)]).
    Returns the SVG and the time of the last landing."""
    letters: list[tuple[float, float, str, str]] = []  # (x, baseline y, char, style)
    for x0, y, segments in lines:
        col = 0
        for text, style in segments:
            for ch in text:
                if ch != " ":
                    letters.append((x0 + col * CHAR_W, y, ch, style))
                col += 1

    order = list(range(len(letters)))
    rng.shuffle(order)
    step = span / len(letters)
    squares: list[str] = []
    glyphs: list[str] = []
    last_land = 0.0
    for rank, index in enumerate(order):
        x, y, ch, style = letters[index]
        land = first_landing + rank * step + rng.uniform(0, step * 0.8)
        last_land = max(last_land, land)
        distance = (y - top) + rng.uniform(0, 70)
        fall = distance / FALL_SPEED
        start = land - fall
        weight = ' font-weight="700"' if style in BOLD else ""
        trail = "".join(
            f'<tspan x="{x:.1f}" y="{y - k * 15}" fill-opacity="{0.7 * (1 - k / (TRAIL + 1)):.2f}">'
            f"{escape(rng.choice(RAIN_CHARS))}</tspan>"
            for k in range(1, TRAIL + 1)
        )
        squares.append(
            f'<rect x="{x - 1:.1f}" y="{y - 13}" width="{CHAR_W:.1f}" height="17" rx="2" class="landing" opacity="0">'
            f'<animate attributeName="opacity" values="0;0.45;0" keyTimes="0;0.15;1" begin="{land:.2f}s" dur="0.55s" fill="freeze"/></rect>'
        )
        glyphs.append(
            f'<g opacity="0"><set attributeName="opacity" to="1" begin="{start:.2f}s"/>'
            f'<animateTransform attributeName="transform" type="translate" values="0 {-distance:.1f};0 0" '
            f'begin="{start:.2f}s" dur="{fall:.2f}s" fill="freeze"/>'
            f'<text class="trail">{trail}<animate attributeName="opacity" to="0" begin="{land:.2f}s" dur="0.25s" fill="freeze"/></text>'
            f'<text x="{x:.1f}" y="{y}" class="glyph" fill="#9be9a8"{weight}>{escape(ch)}'
            f'<set attributeName="fill" to="#ffffff" begin="{land:.2f}s"/>'
            f'<set attributeName="fill" to="{COLOURS[style]}" begin="{land + 0.3:.2f}s"/></text></g>'
        )

    return "\n    ".join(squares + glyphs), last_land


def falling_text(rng: random.Random) -> str:
    """The header's intro lines, formed by falling code, then a blinking cursor."""
    svg, last_land = form_text(
        rng,
        [(TEXT_X, y, segments) for y, segments in LINES],
        first_landing=FIRST_LANDING,
        span=LANDING_SPAN,
        top=BAR - 18,
    )
    last_y, last_segments = LINES[-1]
    cursor_x = TEXT_X + sum(len(text) for text, _ in last_segments) * CHAR_W + 2
    cursor = (
        f'<rect x="{cursor_x:.1f}" y="{last_y - 13}" width="8" height="16" class="cursor" opacity="0">'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1.1s" '
        f'begin="{last_land + 0.4:.2f}s" repeatCount="indefinite"/></rect>'
    )
    return svg + "\n    " + cursor


# ---------------------------------------------------------------- code rain
RAIN_CHARS = "01{}[]<>/=+*;:#&|abcdef0123456789ABCDEF"


def code_rain(rng: random.Random) -> str:
    """Columns of characters falling at different speeds, already mid-fall at load."""
    line_h, col_w = 15, 19
    columns: list[str] = []
    for x in range(12, WIDTH - 8, col_w):
        if rng.random() < 0.3:
            continue
        length = rng.randint(7, 15)
        dur = rng.uniform(4.0, 9.0)
        start = -rng.uniform(0, dur)  # negative begin: the column is already falling
        size = rng.choice((11, 12, 13))
        spans = []
        for k in range(length):  # k = 0 is the bright head, the tail fades upwards
            ch = escape(rng.choice(RAIN_CHARS))
            if k == 0:
                spans.append(f'<tspan x="{x}" y="0" fill="#d7ffe0" fill-opacity="0.95">{ch}</tspan>')
            else:
                opacity = 0.85 * (1 - k / length) + 0.05
                spans.append(f'<tspan x="{x}" y="{-k * line_h}" fill-opacity="{opacity:.2f}">{ch}</tspan>')
        travel_from = BAR - 4
        travel_to = HEIGHT + length * line_h
        columns.append(
            f'<g><animateTransform attributeName="transform" type="translate" values="0 {travel_from};0 {travel_to}" '
            f'dur="{dur:.2f}s" begin="{start:.2f}s" repeatCount="indefinite"/>'
            f'<text class="rain" font-size="{size}">{"".join(spans)}</text></g>'
        )
    return "\n    ".join(columns)


# --------------------------------------------------------- architecture graph
# name: (centre x, centre y, tech, colour)
NODES = {
    "web": (525, 112, "react", GREEN),
    "mobile": (525, 232, "react native", GREEN),
    "api": (640, 172, "node.js", BLUE),
    "agent": (765, 110, "fastapi", VIOLET),
    "LLM": (893, 82, "gpt · claude", VIOLET),
    "MCP": (893, 185, "tool server", BLUE),
    "ERP": (765, 252, "netsuite", ORANGE),
}
BOX_W, BOX_H = 90, 44
EDGES = [  # (a, b, label)
    ("web", "api", ""),
    ("mobile", "api", ""),
    ("api", "agent", "chat"),
    ("api", "ERP", "sync"),
    ("agent", "LLM", ""),
    ("agent", "MCP", "tools"),
    ("MCP", "ERP", "SuiteQL"),
]
CYCLE, HOP = 8.0, 0.5  # seconds per full loop, seconds per hop
# Two real flows share the loop: a chat request that the agent answers with ERP
# data via MCP, and a mobile order that the API syncs straight to the ERP.
TRIPS = [  # (from, to, start, colour)
    ("web", "api", 0.1, BLUE),
    ("api", "agent", 0.6, BLUE),
    ("agent", "LLM", 1.1, VIOLET),
    ("LLM", "agent", 1.9, VIOLET),
    ("agent", "MCP", 2.4, VIOLET),
    ("MCP", "ERP", 2.9, ORANGE),
    ("ERP", "MCP", 3.7, ORANGE),
    ("MCP", "agent", 4.2, ORANGE),
    ("agent", "LLM", 4.7, VIOLET),
    ("LLM", "agent", 5.5, VIOLET),
    ("agent", "api", 6.0, BLUE),
    ("api", "web", 6.5, BLUE),
    ("mobile", "api", 1.3, GREEN),
    ("api", "ERP", 1.8, GREEN),
    ("ERP", "api", 2.7, GREEN),
    ("api", "mobile", 3.2, GREEN),
    ("mobile", "api", 5.1, GREEN),
    ("api", "ERP", 5.6, GREEN),
    ("ERP", "api", 6.5, GREEN),
    ("api", "mobile", 7.0, GREEN),
]
GRAPH_START = 1.0  # when the flows begin, after the diagram fades in


def box_exit(cx: float, cy: float, dx: float, dy: float, pad: float = 4) -> tuple[float, float]:
    """Point where a ray from a box's centre leaves the box (plus padding)."""
    hw, hh = BOX_W / 2 + pad, BOX_H / 2 + pad
    t = min(hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
    return cx + dx * t, cy + dy * t


def segment(a: str, b: str) -> tuple[float, float, float, float]:
    ax, ay = NODES[a][:2]
    bx, by = NODES[b][:2]
    x1, y1 = box_exit(ax, ay, bx - ax, by - ay)
    x2, y2 = box_exit(bx, by, ax - bx, ay - by)
    return x1, y1, x2, y2


def loop_keys(points: list[tuple[float, float]]) -> tuple[str, str]:
    """keyTimes/values for one CYCLE from (time, value) points, kept strictly increasing."""
    times: list[float] = []
    values: list[float] = []
    for t, v in points:
        t = min(max(t, times[-1] + 0.001 if times else 0.0), CYCLE)
        if times and t <= times[-1]:
            continue
        times.append(t)
        values.append(v)
    if times[-1] < CYCLE:
        times.append(CYCLE)
        values.append(values[-1])
    return ";".join(f"{t / CYCLE:.4f}" for t in times), ";".join(f"{v:g}" for v in values)


def architecture() -> str:
    out: list[str] = []
    for a, b, label in EDGES:
        x1, y1, x2, y2 = segment(a, b)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="edge"/>')
        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if angle > 90 or angle < -90:
                angle -= 180
            out.append(
                f'<text x="{mx:.1f}" y="{my - 5:.1f}" class="edge-label" '
                f'transform="rotate({angle:.1f} {mx:.1f} {my:.1f})">{label}</text>'
            )

    begin = f'{GRAPH_START}s'
    for src, dst, start, colour in TRIPS:
        x1, y1, x2, y2 = segment(src, dst)
        a, b = start / CYCLE, (start + HOP) / CYCLE
        e = 0.03 / CYCLE
        out.append(
            f'<circle r="3.4" fill="{colour}" opacity="0" filter="url(#glow)">'
            f'<animateMotion path="M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}" keyPoints="0;0;1;1" '
            f'keyTimes="0;{a:.4f};{b:.4f};1" calcMode="linear" dur="{CYCLE}s" begin="{begin}" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0;1;1;0;0" '
            f'keyTimes="0;{a:.4f};{a + e:.4f};{b - e:.4f};{b:.4f};1" dur="{CYCLE}s" begin="{begin}" repeatCount="indefinite"/>'
            "</circle>"
        )

    arrivals: dict[str, list[float]] = {name: [] for name in NODES}
    for _src, dst, start, _colour in TRIPS:
        arrivals[dst].append(start + HOP)

    for name, (cx, cy, tech, colour) in NODES.items():
        x, y = cx - BOX_W / 2, cy - BOX_H / 2
        points: list[tuple[float, float]] = [(0, 0)]
        for t in sorted(arrivals[name]):
            points += [(t, 0), (t + 0.08, 1), (t + 0.6, 0)]
        key_times, values = loop_keys(points)
        out.append(
            f'<rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="10" class="box" stroke="{colour}"/>'
            f'<rect x="{x - 2}" y="{y - 2}" width="{BOX_W + 4}" height="{BOX_H + 4}" rx="12" fill="none" '
            f'stroke="{colour}" stroke-width="2" opacity="0" filter="url(#glow)">'
            f'<animate attributeName="opacity" values="{values}" keyTimes="{key_times}" dur="{CYCLE}s" '
            f'begin="{begin}" repeatCount="indefinite"/></rect>'
            f'<text x="{cx}" y="{cy - 2}" class="node-title">{name}</text>'
            f'<text x="{cx}" y="{cy + 13}" class="node-sub">{escape(tech)}</text>'
        )
    return "\n    ".join(out)


# ------------------------------------------------------------------- header
def header_svg() -> str:
    rng = random.Random(7)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title">
  <title id="title">Victor, software engineer in Montevideo: AI agents that work on ERP data, and the web and mobile apps teams run on. An architecture diagram shows web and mobile apps calling an API, which syncs with the ERP and hands chat requests to an agent that uses an LLM and reaches the ERP through MCP tools.</title>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#161b22"/>
    </linearGradient>
    <linearGradient id="rain-fade" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#3a3a3a"/><stop offset="0.44" stop-color="#3a3a3a"/>
      <stop offset="0.54" stop-color="#ffffff"/><stop offset="1" stop-color="#ffffff"/>
    </linearGradient>
    <mask id="rain-mask"><rect width="{WIDTH}" height="{HEIGHT}" fill="url(#rain-fade)"/></mask>
    <clipPath id="body"><rect x="1" y="{BAR + 1}" width="{WIDTH - 2}" height="{HEIGHT - BAR - 2}" rx="15"/></clipPath>
    <filter id="glow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .glyph {{ font-family: {MONO}; font-size: 14px; }}
      .trail {{ font-family: {MONO}; font-size: 14px; fill: {GREEN}; }}
      .cursor {{ fill: #e6edf3; }}
      .landing {{ fill: {GREEN}; }}
      .title {{ font-family: {MONO}; font-size: 13px; fill: #8b949e; }}
      .rain {{ font-family: {MONO}; fill: {GREEN}; }}
      .edge {{ stroke: #30363d; stroke-width: 1.5; }}
      .edge-label {{ font-family: {MONO}; font-size: 9px; fill: #6e7681; text-anchor: middle; }}
      .box {{ fill: #0d1117; stroke-width: 1.3; stroke-opacity: 0.7; }}
      .node-title {{ font-family: {MONO}; font-size: 12px; font-weight: 700; fill: #e6edf3; text-anchor: middle; }}
      .node-sub {{ font-family: {MONO}; font-size: 9.5px; fill: #8b949e; text-anchor: middle; }}
    </style>
  </defs>
  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="16" fill="url(#bg)" stroke="#30363d"/>
  <g clip-path="url(#body)"><g mask="url(#rain-mask)" opacity="0.3">
    {code_rain(rng)}
  </g></g>
  <circle cx="28" cy="28" r="6" fill="#ff5f57"/><circle cx="48" cy="28" r="6" fill="#febc2e"/><circle cx="68" cy="28" r="6" fill="#28c840"/>
  <text x="92" y="33" class="title">victor@montevideo: ~</text>
  <line x1="1" y1="{BAR}" x2="{WIDTH - 1}" y2="{BAR}" stroke="#21262d"/>
  <g clip-path="url(#body)">
    {falling_text(rng)}
  </g>
  <g opacity="0">
    <animate attributeName="opacity" from="0" to="1" begin="0.3s" dur="1.2s" fill="freeze"/>
    {architecture()}
  </g>
</svg>
"""


# ----------------------------------------------------------------- stack.svg
STACK = [
    ("Python", VIOLET), ("FastAPI", BLUE), ("LangGraph", VIOLET), ("MCP", VIOLET),
    ("TypeScript", GREEN), ("Node.js", BLUE), ("React", GREEN), ("React Native", GREEN),
    ("NetSuite SuiteCloud", ORANGE), ("C# / .NET", BLUE),
]


def stack_svg(width: int = WIDTH) -> str:
    char_w, height_chip, gap, pad = 7.8, 36, 10, 2
    chips = []
    for label, colour in STACK:
        text_w = len(label) * char_w
        chips.append((label, colour, text_w, 34 + text_w + 18))

    rows: list[list[tuple]] = [[]]
    row_w = 0.0
    for chip in chips:
        w = chip[3]
        if rows[-1] and row_w + gap + w > width - 2 * pad:
            rows.append([])
            row_w = 0.0
        row_w += (gap if rows[-1] else 0) + w
        rows[-1].append(chip)

    parts: list[str] = []
    index = 0
    for r, row in enumerate(rows):
        total = sum(c[3] for c in row) + gap * (len(row) - 1)
        x = (width - total) / 2
        y = pad + r * (height_chip + gap)
        for label, colour, text_w, w in row:
            begin = 0.2 + index * 0.09
            parts.append(
                f'\n  <g transform="translate({x:.1f},{y})"><g opacity="0">'
                f'<animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur="0.4s" fill="freeze"/>'
                f'<animateTransform attributeName="transform" type="translate" values="0 10;0 0" begin="{begin:.2f}s" dur="0.4s" fill="freeze"/>'
                f'<rect width="{w:.1f}" height="{height_chip}" rx="{height_chip / 2}" class="chip"/>'
                f'<circle cx="19" cy="{height_chip / 2}" r="4.5" fill="{colour}"/>'
                f'<text x="32" y="{height_chip / 2 + 5}" class="chip-text" textLength="{text_w:.1f}" lengthAdjust="spacing">{escape(label)}</text>'
                "</g></g>"
            )
            x += w + gap
            index += 1

    height = int(pad * 2 + len(rows) * height_chip + (len(rows) - 1) * gap)
    names = ", ".join(label for label, _ in STACK)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">
  <title id="title">Stack: {escape(names)}</title>
  <style>
    .chip {{ fill: #161b22; stroke: #30363d; stroke-width: 1; }}
    .chip-text {{ font-family: {SANS}; font-size: 14px; fill: #e6edf3; }}
  </style>{"".join(parts)}
</svg>
"""


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "header.svg").write_text(header_svg(), encoding="utf-8")
    (out / "stack.svg").write_text(stack_svg(), encoding="utf-8")
    print(f"wrote {out / 'header.svg'} and {out / 'stack.svg'}")


if __name__ == "__main__":
    main()
