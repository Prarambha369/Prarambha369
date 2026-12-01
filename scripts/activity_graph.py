"""Render the last 31 days of GitHub contributions as a self-contained SVG.

Usage: GITHUB_TOKEN=... GRAPH_USER=<login> python scripts/activity_graph.py <out.svg>

Standard library only. Exits non-zero on any API problem so a broken or flat
graph is never committed.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape

DAYS = 31
BG = "#0a0a0a"
LINE = "#F59E0B"
POINT = "#0891B2"
TEXT = "#8b8b8b"
GRID = "#1f1f1f"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch_counts(login, token):
    # Complete UTC days only: the daily cron runs just after midnight UTC,
    # so including "today" would always end the graph in a near-zero dip.
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = end - timedelta(days=DAYS - 1)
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

    days = [start + timedelta(days=i) for i in range(DAYS)]
    missing = [d for d in days if d not in by_date]
    if missing:
        sys.exit(f"Calendar is missing {len(missing)} day(s), e.g. {missing[0]}")
    return [(d, by_date[d]) for d in days]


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
        out.append(
            f'<text x="{x(i):.1f}" y="{height - bottom + 22}" text-anchor="middle" '
            f'font-size="12">{d.day}</text>'
        )
    out.append(
        f'<text x="{width / 2}" y="{height - 12}" text-anchor="middle" font-size="13">'
        f"Days ({series[0][0]:%b %d} – {series[-1][0]:%b %d, %Y})</text>"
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
            f"<title>{d.isoformat()}: {c} contribution{'s' if c != 1 else ''}</title></circle>"
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: activity_graph.py <out.svg>")
    token = os.environ.get("GITHUB_TOKEN")
    login = os.environ.get("GRAPH_USER")
    if not token or not login:
        sys.exit("GITHUB_TOKEN and GRAPH_USER must be set")
    series = fetch_counts(login, token)
    svg = render(login, series)
    out_path = sys.argv[1]
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(svg)
    total = sum(c for _, c in series)
    print(f"Wrote {out_path}: {total} contributions over {DAYS} days")


if __name__ == "__main__":
    main()
