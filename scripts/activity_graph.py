"""Render GitHub contributions as two self-contained SVGs with Bikram Sambat dates:
the last 31 days, and the streak card.

Usage: GITHUB_TOKEN=... GRAPH_USER=<login> python scripts/activity_graph.py <graph.svg> <streak.svg>

Needs nepali-datetime. Exits non-zero on any API problem so a broken or flat
graph is never committed.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape

import nepali_datetime

DAYS = 31
BG = "#0a0a0a"
LINE = "#F59E0B"
POINT = "#0891B2"
TEXT = "#8b8b8b"
GRID = "#1f1f1f"
NEPAL = timezone(timedelta(hours=5, minutes=45))
MONTHS = [
    "Baishakh", "Jestha", "Ashadh", "Shrawan", "Bhadra", "Ashwin",
    "Kartik", "Mangsir", "Poush", "Magh", "Falgun", "Chaitra",
]

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def bs(d):
    """AD date to Bikram Sambat (year, month name, day)."""
    n = nepali_datetime.date.from_datetime_date(d)
    return n.year, MONTHS[n.month - 1], n.day


def bs_range(first, last, joiner=" – "):
    """'Mangsir 16 – Poush 15, 2083'; both years only when they differ."""
    (y1, m1, d1), (y2, m2, d2) = bs(first), bs(last)
    if first == last:
        return f"{m1} {d1}, {y1}"
    return f"{m1} {d1}{'' if y1 == y2 else f', {y1}'}{joiner}{m2} {d2}, {y2}"


def fetch_range(login, token, start, end):
    """Join date of the account and {date: count} from start to end (one year at most)."""
    body = json.dumps({
        "query": QUERY,
        "variables": {
            "login": login,
            "from": f"{start.isoformat()}T00:00:00Z",
            "to": f"{end.isoformat()}T23:59:59Z",
        },
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "activity-graph-action",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"GitHub API HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")
    except urllib.error.URLError as e:
        sys.exit(f"GitHub API unreachable: {e}")

    if payload.get("errors"):
        sys.exit(f"GitHub GraphQL errors: {payload['errors']}")
    user = (payload.get("data") or {}).get("user")
    if not user:
        sys.exit(f"No user data returned for {login!r}")

    by_date = {}
    for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            by_date[date.fromisoformat(day["date"])] = day["contributionCount"]

    return date.fromisoformat(user["createdAt"][:10]), by_date


def last_days(by_date):
    # Complete UTC days only: the daily cron runs just after midnight UTC,
    # so including "today" would always end the graph in a near-zero dip.
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = end - timedelta(days=DAYS - 1)
    days = [start + timedelta(days=i) for i in range(DAYS)]
    missing = [d for d in days if d not in by_date]
    if missing:
        sys.exit(f"Calendar is missing {len(missing)} day(s), e.g. {missing[0]}")
    return [(d, by_date[d]) for d in days]


def fetch_all(login, token):
    """Every day since the account was made, one calendar year at a time."""
    today = datetime.now(NEPAL).date()
    joined, counts = fetch_range(login, token, date(today.year, 1, 1), date(today.year, 12, 31))
    for year in range(joined.year, today.year):
        counts.update(fetch_range(login, token, date(year, 1, 1), date(year, 12, 31))[1])
    return today, {d: c for d, c in counts.items() if d <= today}


def streaks(counts, today):
    """(current, longest), each (days, first, last). A still empty today does not end a streak."""
    best = run = (0, None, None)
    for d in sorted(d for d, c in counts.items() if c and d <= today):
        run = (run[0] + 1, run[1], d) if run[2] == d - timedelta(days=1) else (1, d, d)
        best = max(best, run, key=lambda r: r[0])
    alive = run[2] and run[2] >= today - timedelta(days=1)
    return (run if alive else (0, None, None)), best


def nice_max(value):
    if value <= 4:
        return 4
    step = 1
    while value / step > 8:
        for m in (2, 5, 10):
            if value / (step * m) <= 8:
                step *= m
                break
        else:
            step *= 10
    return -(-value // step) * step


def render(login, series):
    width, height = 1200, 420
    left, right, top, bottom = 70, 30, 70, 60
    plot_w = width - left - right
    plot_h = height - top - bottom
    ymax = nice_max(max(c for _, c in series))
    ticks = 4

    def x(i):
        return left + plot_w * i / (len(series) - 1)

    def y(v):
        return top + plot_h * (1 - v / ymax)

    pts = [(x(i), y(c)) for i, (_, c) in enumerate(series)]
    line_path = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area_path = (
        f"{line_path} L{pts[-1][0]:.1f},{y(0):.1f} L{pts[0][0]:.1f},{y(0):.1f} Z"
    )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{escape(login)} contribution graph, last {DAYS} days">',
        "<style>text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',"
        f"Helvetica,Arial,sans-serif;fill:{TEXT}}}</style>",
        f'<rect width="100%" height="100%" fill="{BG}"/>',
        f'<text x="{width / 2}" y="38" text-anchor="middle" font-size="22" '
        f'font-weight="600" style="fill:{LINE}">{escape(login)}\'s Contribution Graph</text>',
    ]
    for t in range(ticks + 1):
        v = ymax * t / ticks
        gy = y(v)
        out.append(
            f'<line x1="{left}" y1="{gy:.1f}" x2="{width - right}" y2="{gy:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        label = f"{v:g}"
        out.append(
            f'<text x="{left - 12}" y="{gy + 4:.1f}" text-anchor="end" font-size="12">{label}</text>'
        )
    for i, (d, _) in enumerate(series):
        _, month, day = bs(d)
        mark = ""
        if day == 1:  # a new BS month: the numbers start again here
            mark = f' font-weight="700" style="fill:{LINE}"'
            side = -1 if i > len(series) - 6 else 1
            out.append(
                f'<line x1="{x(i):.1f}" y1="{top}" x2="{x(i):.1f}" y2="{y(0):.1f}" '
                f'stroke="{TEXT}" stroke-width="1" stroke-dasharray="4 5"/>'
                f'<text x="{x(i) + 8 * side:.1f}" y="{top + 4}" font-size="13" '
                f'text-anchor="{"start" if side > 0 else "end"}">{month}</text>'
            )
        out.append(
            f'<text x="{x(i):.1f}" y="{height - bottom + 22}" text-anchor="middle" '
            f'font-size="12"{mark}>{day}</text>'
        )
    out.append(
        f'<text x="{width / 2}" y="{height - 12}" text-anchor="middle" font-size="13">'
        f"Days ({bs_range(series[0][0], series[-1][0])} BS)</text>"
    )
    out.append(
        f'<text x="20" y="{top + plot_h / 2}" text-anchor="middle" font-size="13" '
        f'transform="rotate(-90 20 {top + plot_h / 2})">Contributions</text>'
    )
    out.append(f'<path d="{area_path}" fill="{LINE}" fill-opacity="0.18" stroke="none"/>')
    out.append(
        f'<path d="{line_path}" fill="none" stroke="{LINE}" stroke-width="2.5" '
        'stroke-linejoin="round" stroke-linecap="round"/>'
    )
    for (px, py), (d, c) in zip(pts, series):
        out.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{POINT}">'
            f"<title>{bs_range(d, d)} BS: {c} contribution{'s' if c != 1 else ''}</title></circle>"
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_streak(login, counts, today):
    """The streak card, 495 x 195: total, current streak, longest streak."""
    current, longest = streaks(counts, today)
    active = [d for d, c in counts.items() if c]
    span = lambda s: bs_range(s[1], s[2], " - ") if s[0] else "No streak yet"
    since = f"{bs_range(min(active), min(active))} BS - Present" if active else "No contributions yet"

    def text(x, y, size, value, fill=TEXT, weight=400):
        # long date ranges get smaller letters, so they stay inside their third
        size = min(size, round(154 / (0.52 * len(value)), 1)) if size == 12 else size
        return (
            f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}">{escape(value)}</text>'
        )

    label = (
        f"{login}: {sum(counts.values()):,} contributions, "
        f"current streak {current[0]} days, longest streak {longest[0]} days"
    )
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" '
        f'role="img" aria-label="{escape(label)}">',
        "<style>text{font-family:'Segoe UI',Ubuntu,sans-serif}g{animation:show .6s both}"
        "@keyframes show{from{opacity:0}}"
        "@media(prefers-reduced-motion:reduce){g{animation:none}}</style>",
        f'<rect width="495" height="195" rx="4.5" fill="{BG}"/>',
        f'<path d="M165 28V170M330 28V170" stroke="{LINE}"/>',
        "<g>", text(82.5, 80, 28, f"{sum(counts.values()):,}", "#fefefe", 700),
        text(82.5, 116, 14, "Total Contributions"), text(82.5, 146, 12, since), "</g>",
        '<g style="animation-delay:.2s">',
        f'<circle cx="247.5" cy="71" r="40" fill="none" stroke="{LINE}" stroke-width="5"/>',
        f'<ellipse cx="247.5" cy="32" rx="13" ry="18" fill="{BG}"/>',
        f'<path d="M249 19C250 26 246 28 243 25C239 29 239 33 239 34A8.5 8.5 0 0 0 256 34C256 28 253 23 249 19Z'
        f'M248 38A4 4 0 0 1 244 34C244 32 246 31 248 31C250 30 251 29 252 28C253 34 252 38 248 38Z" '
        f'fill="{POINT}" fill-rule="evenodd"/>',
        text(247.5, 81, 28, str(current[0]), "#fefefe", 700),
        text(247.5, 140, 14, "Current Streak", LINE, 700), text(247.5, 166, 12, span(current)), "</g>",
        '<g style="animation-delay:.4s">', text(412.5, 80, 28, str(longest[0]), "#fefefe", 700),
        text(412.5, 116, 14, "Longest Streak"), text(412.5, 146, 12, span(longest)), "</g>",
        "</svg>",
    ]) + "\n"


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: activity_graph.py <graph.svg> <streak.svg>")
    token = os.environ.get("GITHUB_TOKEN")
    login = os.environ.get("GRAPH_USER")
    if not token or not login:
        sys.exit("GITHUB_TOKEN and GRAPH_USER must be set")
    today, counts = fetch_all(login, token)
    series = last_days(counts)
    # draw both before writing, so a problem never leaves only one new picture
    pictures = [render(login, series), render_streak(login, counts, today)]
    for path, svg in zip(sys.argv[1:], pictures):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
    current, longest = streaks(counts, today)
    print(
        f"{sum(c for _, c in series)} contributions over {DAYS} days, "
        f"{sum(counts.values())} in total, streak {current[0]}, longest {longest[0]}"
    )


if __name__ == "__main__":
    main()
