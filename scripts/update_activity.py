"""Draws assets/activity.svg from your public GitHub data. Run by the workflow."""
import datetime, json, os, urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "activity.svg"
SANS = "'Space Grotesk','Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,monospace"
COLORS = ["#22d3ee", "#fbbf24", "#fb7185", "#a3e635", "#a78bfa",
          "#fb923c", "#f472b6", "#2dd4bf", "#60a5fa", "#94a3b8"]
QUERY = """query($login: String!) { user(login: $login) {
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount } } } }
  repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
    nodes { name languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
      edges { size node { name } } } } } } }"""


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
    return {"total": calendar["totalContributions"], "longest": longest,
            "current": current,
            "langs": languages(user["repositories"]["nodes"], login)}


def languages(repos, login):
    """Every language in every project. Each project counts equally, split by
    how much code it has in each language, so one big project cannot take over."""
    scores = {}
    for repo in repos:
        edges = repo["languages"]["edges"]
        size = sum(e["size"] for e in edges)
        if repo["name"].lower() == login.lower() or not size:
            continue
        for e in edges:
            name = e["node"]["name"]
            scores[name] = scores.get(name, 0) + e["size"] / size
    total = sum(scores.values())
    ranked = sorted(((n, v / total) for n, v in scores.items()), key=lambda i: -i[1])
    shown = [i for i in ranked[:9] if i[1] >= 0.01]
    rest = 1 - sum(v for _, v in shown)
    if ranked and rest >= 0.005:  # leave out "Other" when it would read 0%
        shown.append(("Other", rest))
    kept = sum(v for _, v in shown) or 1
    return [(n, v / kept) for n, v in shown]


def percentages(shares):
    """Whole numbers that always add up to 100."""
    exact = [v * 100 for v in shares]
    whole = [int(v) for v in exact]
    order = sorted(range(len(exact)), key=lambda i: whole[i] - exact[i])
    for i in order[:100 - sum(whole)] if shares else []:
        whole[i] += 1
    return whole


def text(x, y, value, size, fill="#ffffff", weight=700, font=SANS, anchor="start"):
    value = str(value).replace("&", "&amp;").replace("<", "&lt;")
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{value}</text>')


def render(data):
    today = datetime.date.today().strftime("%d %b %Y")
    tiles = [("total", "Contributions", "in the last year"),
             ("longest", "Longest streak", "days in a row, last year"),
             ("current", "Current streak", f"days, on {today}" if data else "updates soon")]
    langs = data["langs"] if data else []
    legend, x, y = [], 48, 306
    for (name, _), percent in zip(langs, percentages([v for _, v in langs])):
        label = f"{name} {percent}%"
        width = 52 + len(label) * 8
        if x + width - 32 > 872:
            x, y = 48, y + 28
        legend.append((x, y, label))
        x += width
    extra = y - 306
    height = 350 + extra
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 {height}" width="920" height="{height}">',
         f'<rect width="920" height="{height}" rx="24" fill="#070b1c"/>',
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
    s += [f'<rect x="24" y="220" width="872" height="{112 + extra}" rx="18" fill="#131b3d"/>',
          text(48, 254, "Most used languages", 18),
          '<clipPath id="bar"><rect x="48" y="268" width="824" height="14" rx="7"/></clipPath>']
    x = 48
    for i, ((_, share), (key_x, key_y, label)) in enumerate(zip(langs, legend)):
        s += [f'<rect x="{x}" y="268" width="{824 * share + 0.5}" height="14" '
              f'fill="{COLORS[i]}" clip-path="url(#bar)"/>',
              f'<circle cx="{key_x + 6}" cy="{key_y}" r="6" fill="{COLORS[i]}"/>',
              text(key_x + 20, key_y + 5, label, 15, weight=500)]
        x += 824 * share
    s.append("</svg>")
    return "".join(s)


if __name__ == "__main__":
    login = os.environ["GH_USER"]
    OUT.write_text(render(summarise(fetch(login, os.environ["GH_TOKEN"]), login)), encoding="utf-8")
