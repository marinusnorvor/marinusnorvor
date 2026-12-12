"""Draws assets/activity.svg from your public GitHub data. Run by the workflow."""
import datetime, json, os, urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "activity.svg"
SANS = "'Space Grotesk','Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,monospace"
COLORS = ["#22d3ee", "#fbbf24", "#fb7185", "#a3e635", "#a78bfa"]
QUERY = """query($login: String!) { user(login: $login) {
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount } } } }
  repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
    nodes { name primaryLanguage { name } } } } }"""


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", body,
                                     {"Authorization": f"bearer {token}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise SystemExit(result["errors"])
    return result["data"]["user"]


def summarise(user, login):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    longest = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        longest = max(longest, run)
    recent = days[::-1]
    if recent and not recent[0]["contributionCount"]:
        recent = recent[1:]  # today is not over yet
    current = 0
    for day in recent:
        if not day["contributionCount"]:
            break
        current += 1
    counts = {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"].lower() != login.lower() and repo["primaryLanguage"]:
            name = repo["primaryLanguage"]["name"]
            counts[name] = counts.get(name, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: -item[1])
    if len(ranked) > 5:
        ranked = ranked[:4] + [("Other", sum(n for _, n in ranked[4:]))]
    total = sum(n for _, n in ranked) or 1
    return {"total": calendar["totalContributions"], "longest": longest,
            "current": current, "langs": [(n, c / total) for n, c in ranked]}


def text(x, y, value, size, fill="#ffffff", weight=700, font=SANS, anchor="start"):
    value = str(value).replace("&", "&amp;").replace("<", "&lt;")
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{value}</text>')


def render(data):
    today = datetime.date.today().strftime("%d %b %Y")
    tiles = [("total", "Contributions", "in the last year"),
             ("longest", "Longest streak", "days in a row, last year"),
             ("current", "Current streak", f"days, on {today}" if data else "updates soon")]
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 350" width="920" height="350">',
         '<rect width="920" height="350" rx="24" fill="#070b1c"/>',
         '<rect x="24" y="20" width="14" height="14" rx="4" fill="#22d3ee"/>',
         text(50, 35, "GitHub activity", 26)]
    for i, (key, label, note) in enumerate(tiles):
        x = 24 + i * 294
        cx = x + 142
        s += [f'<rect x="{x}" y="56" width="284" height="150" rx="18" fill="#131b3d"/>',
              f'<rect x="{x + 18}" y="56" width="248" height="6" rx="3" fill="{COLORS[i]}"/>',
              text(cx, 124, data[key] if data else "–", 48, COLORS[i], 700, MONO, "middle"),
              text(cx, 160, label, 18, anchor="middle"),
              text(cx, 186, note, 13, "#aab3d6", 500, anchor="middle")]
    s += ['<rect x="24" y="220" width="872" height="112" rx="18" fill="#131b3d"/>',
          text(48, 254, "Most used languages", 18),
          '<clipPath id="bar"><rect x="48" y="268" width="824" height="14" rx="7"/></clipPath>']
    x = key_x = 48
    for i, (name, share) in enumerate(data["langs"] if data else []):
        s.append(f'<rect x="{x}" y="268" width="{824 * share + 0.5}" height="14" '
                 f'fill="{COLORS[i]}" clip-path="url(#bar)"/>')
        x += 824 * share
        label = f"{name} {round(share * 100)}%"
        s += [f'<circle cx="{key_x + 6}" cy="306" r="6" fill="{COLORS[i]}"/>',
              text(key_x + 20, 311, label, 15, weight=500)]
        key_x += 52 + len(label) * 8
    s.append("</svg>")
    return "".join(s)


if __name__ == "__main__":
    login = os.environ["GH_USER"]
    OUT.write_text(render(summarise(fetch(login, os.environ["GH_TOKEN"]), login)), encoding="utf-8")
