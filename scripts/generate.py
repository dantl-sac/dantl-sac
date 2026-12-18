#!/usr/bin/env python3
"""Genera las tarjetas SVG del perfil de GitHub con datos reales.

Lo ejecuta GitHub Actions todos los días (.github/workflows/update-profile.yml).
Para cambiar textos, edita profile.json; no hace falta tocar este archivo.

Uso local:  GH_TOKEN=xxxx python scripts/generate.py
            python scripts/generate.py --data datos.json   (sin internet)
"""
import base64
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
USER = os.environ.get("GH_USER", "dantl-sac")
TOKEN = os.environ.get("GH_TOKEN", "")
CFG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))

# ---------- paleta ----------
BG, PANEL, LINE = "#0b0f14", "#0f1620", "#1e2a38"
TEXT, MUTED, DIM = "#d6dde6", "#7d8a99", "#4a5768"
GREEN, CYAN, PURPLE, AMBER = "#3ee08f", "#38bdf8", "#a78bfa", "#fbbf24"
HEAT = ["#141c26", "#0e4429", "#006d32", "#26a641", "#39d353"]
MONO = "'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"
SANS = "'Segoe UI','Inter',-apple-system,Helvetica,Arial,sans-serif"
LANG_COLORS = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "HTML": "#e34c26", "CSS": "#663399", "C++": "#f34b7d", "C": "#555555",
    "Java": "#b07219", "Kotlin": "#A97BFF", "Lua": "#000080", "Luau": "#00A2FF",
    "Shell": "#89e051", "GDScript": "#478cbf", "C#": "#178600",
}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date()  # hora de Lima


def x(s):
    return escape(str(s), quote=True)


# ---------- datos ----------
QUERY = """
query($login:String!){
  user(login:$login){
    name login createdAt
    followers{totalCount}
    repositories(ownerAffiliations:OWNER, privacy:PUBLIC, first:100, orderBy:{field:PUSHED_AT,direction:DESC}){
      totalCount
      nodes{
        name description url stargazerCount forkCount isFork pushedAt
        primaryLanguage{name color}
        languages(first:10, orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}
      }
    }
    contributionsCollection{
      totalCommitContributions restrictedContributionsCount
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
    }
  }
}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-generator"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if payload.get("errors"):
        raise SystemExit(f"GraphQL: {payload['errors']}")
    u = payload["data"]["user"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    repos = []
    for n in u["repositories"]["nodes"]:
        for e in n["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
            LANG_COLORS.setdefault(e["node"]["name"], e["node"]["color"] or "#8b949e")
        repos.append({
            "name": n["name"], "description": n["description"], "url": n["url"],
            "stars": n["stargazerCount"], "forks": n["forkCount"], "fork": n["isFork"],
            "pushed": n["pushedAt"][:10],
            "language": (n["primaryLanguage"] or {}).get("name"),
        })
    return {
        "name": u["name"], "login": u["login"], "created": u["createdAt"][:10],
        "followers": u["followers"]["totalCount"],
        "repo_count": u["repositories"]["totalCount"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "total": cc["contributionCalendar"]["totalContributions"],
        "days": [[d["date"], d["contributionCount"]] for d in days],
        "languages": langs, "repos": repos,
    }


def streaks(days):
    best = cur = 0
    for _, c in days:
        cur = cur + 1 if c else 0
        best = max(best, cur)
    # racha actual: no se corta si hoy todavía no hay contribuciones
    cur, items = 0, list(days)
    if items and items[-1][1] == 0:
        items = items[:-1]
    for _, c in reversed(items):
        if not c:
            break
        cur += 1
    return cur, best


def hace(fecha):
    n = (TODAY - dt.date.fromisoformat(fecha)).days
    if n <= 0:
        return "hoy"
    if n == 1:
        return "ayer"
    if n < 14:
        return f"hace {n} días"
    if n < 60:
        return f"hace {n // 7} sem"
    if n < 365:
        return f"hace {n // 30} meses"
    return f"hace {n // 365} año" + ("s" if n >= 730 else "")


def mes_anio(fecha):
    d = dt.date.fromisoformat(fecha)
    return f"{MESES[d.month - 1]} {d.year}"


def svg_open(w, h, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{x(title)}">'
            f'<title>{x(title)}</title>')


# ---------- HERO ----------
def hero(d):
    W, H = 900, 476
    cur, best = streaks(d["days"])
    top_lang = max(d["languages"], key=d["languages"].get) if d["languages"] else "—"
    img = base64.b64encode((ASSETS / "cat.jpg").read_bytes()).decode()
    s = [svg_open(W, H, f"{CFG['name']} — perfil de GitHub")]
    s.append(f"""<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0d131b"/><stop offset="1" stop-color="{BG}"/></linearGradient>
<radialGradient id="glow" cx="0.18" cy="0.2" r="0.7"><stop offset="0" stop-color="{GREEN}" stop-opacity="0.10"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></radialGradient>
<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1.3" fill="#000" opacity="0.32"/></pattern>
<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{LINE}"/></pattern>
<linearGradient id="sweep" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset="0.85" stop-color="{GREEN}" stop-opacity="0.16"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0.55"/></linearGradient>
<linearGradient id="vig" x1="0" y1="0" x2="0" y2="1"><stop offset="0.55" stop-color="{BG}" stop-opacity="0"/><stop offset="1" stop-color="{BG}" stop-opacity="0.75"/></linearGradient>
<clipPath id="photo"><rect x="40" y="112" width="268" height="300" rx="8"/></clipPath>
<style>
.m{{font-family:{MONO}}} .s{{font-family:{SANS}}}
.k{{fill:{MUTED};font-size:13px}} .v{{fill:{TEXT};font-size:13px}}
.blink{{animation:b 1.1s steps(1) infinite}} @keyframes b{{50%{{opacity:0}}}}
.pulse{{animation:p 2.4s ease-in-out infinite}} @keyframes p{{50%{{opacity:.35}}}}
.row{{opacity:0;animation:in .45s ease-out forwards}} @keyframes in{{from{{opacity:0;transform:translateX(-6px)}}to{{opacity:1;transform:none}}}}
</style></defs>""")
    s.append(f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="url(#bg)" stroke="{LINE}"/>')
    s.append(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="url(#dots)" opacity="0.45"/>')
    s.append(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="url(#glow)"/>')
    # barra de ventana
    s.append(f'<path d="M1 44 H{W-1}" stroke="{LINE}"/>')
    for i, c in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        s.append(f'<circle cx="{26 + i*20}" cy="22" r="6" fill="{c}"/>')
    s.append(f'<text x="{W/2}" y="27" text-anchor="middle" class="m" font-size="12" fill="{MUTED}">{x(d["login"])}@github: ~/README.md</text>')
    s.append(f'<text x="{W-24}" y="27" text-anchor="end" class="m" font-size="11" fill="{DIM}">auto · {TODAY.isoformat()}</text>')
    # prompt
    s.append(f'<text x="24" y="72" class="m" font-size="14"><tspan fill="{GREEN}">{x(d["login"])}@github</tspan>'
             f'<tspan fill="{MUTED}"> ~ </tspan><tspan fill="{CYAN}">$</tspan><tspan fill="{TEXT}"> neofetch --live</tspan></text>')

    # panel izquierdo: VISUAL.MAP
    s.append(f'<rect x="24" y="86" width="300" height="342" rx="10" fill="{PANEL}" stroke="{LINE}"/>')
    s.append(f'<text x="40" y="104" class="m" font-size="11" fill="{GREEN}" letter-spacing="1.5">VISUAL.MAP</text>')
    s.append(f'<text x="308" y="104" text-anchor="end" class="m" font-size="11" fill="{DIM}">cat.jpg · 1:1</text>')
    s.append('<g clip-path="url(#photo)">')
    s.append(f'<image x="40" y="112" width="268" height="312" preserveAspectRatio="xMidYMin slice" href="data:image/jpeg;base64,{img}"/>')
    s.append('<rect x="40" y="112" width="268" height="300" fill="url(#scan)"/>')
    s.append('<rect x="40" y="112" width="268" height="300" fill="url(#vig)"/>')
    s.append('<rect x="40" y="0" width="268" height="70" fill="url(#sweep)">'
             '<animate attributeName="y" values="42;412;42" keyTimes="0;0.5;1" dur="7s" repeatCount="indefinite"/></rect>')
    s.append('</g>')
    # esquinas
    for (cx, cy, dx, dy) in [(40, 112, 1, 1), (308, 112, -1, 1), (40, 412, 1, -1), (308, 412, -1, -1)]:
        s.append(f'<path d="M{cx} {cy + 16*dy} V{cy} H{cx + 16*dx}" fill="none" stroke="{GREEN}" stroke-width="2"/>')
    s.append(f'<text x="50" y="402" class="m" font-size="10" fill="{GREEN}" opacity="0.9">● REC  subject: gato_dev</text>')

    # panel derecho: SYSTEM.INFO
    px, pw = 340, 536
    s.append(f'<rect x="{px}" y="86" width="{pw}" height="342" rx="10" fill="{PANEL}" stroke="{LINE}"/>')
    s.append(f'<text x="{px+18}" y="110" class="m" font-size="11" fill="{GREEN}" letter-spacing="1.5">SYSTEM.INFO</text>')
    s.append(f'<rect x="{px+pw-98}" y="96" width="80" height="20" rx="10" fill="{GREEN}" fill-opacity="0.12" stroke="{GREEN}" stroke-opacity="0.4"/>')
    s.append(f'<circle cx="{px+pw-84}" cy="106" r="3.5" fill="{GREEN}" class="pulse"/>')
    s.append(f'<text x="{px+pw-74}" y="110" class="m" font-size="10.5" fill="{GREEN}">ONLINE</text>')
    status = f'<tspan fill="{PURPLE}">{x(CFG["status"][0])}</tspan><tspan fill="{DIM}"> | </tspan>' \
             f'<tspan fill="{CYAN}">{x(CFG["status"][1])}</tspan><tspan fill="{DIM}"> | </tspan>' \
             f'<tspan fill="{GREEN}">{x(CFG["status"][2])}</tspan>'
    rows = [
        ("Nombre", f'{x(CFG["name"])} <tspan fill="{MUTED}">("{x(CFG["nickname"])}")</tspan>'),
        ("Handle", f'@{x(d["login"])}'),
        ("Rol", x(CFG["role"])),
        ("Base", x(CFG["location"])),
        ("Formación", x(CFG["education"])),
        ("Estado", status),
        ("Stack", x(CFG["stack"])),
        None,
        ("Repos", f'<tspan fill="{AMBER}">{d["repo_count"]}</tspan> públicos'),
        ("Contribuciones", f'<tspan fill="{GREEN}">{d["total"]}</tspan> en el último año'),
        ("Racha", f'<tspan fill="{CYAN}">{cur}</tspan> días <tspan fill="{MUTED}">(máx. {best})</tspan>') if cur
        else ("Días activos", f'<tspan fill="{CYAN}">{sum(1 for _, c in d["days"] if c)}</tspan> en el último año'),
        ("Lenguaje top", x(top_lang)),
        ("En GitHub desde", mes_anio(d["created"])),
    ]
    y, i = 138, 0
    for r in rows:
        if r is None:
            s.append(f'<path d="M{px+18} {y-8} H{px+pw-18}" stroke="{LINE}" stroke-dasharray="3 4"/>')
            y += 8
            continue
        k, v = r
        dots = "." * 30
        s.append(f'<g class="row" style="animation-delay:{0.15 + i*0.07:.2f}s">'
                 f'<text x="{px+18}" y="{y}" class="m k">{x(k)}<tspan fill="{DIM}"> {dots[:max(2, 16-len(k))]}</tspan></text>'
                 f'<text x="{px+170}" y="{y}" class="m v">{v}</text></g>')
        y += 23
        i += 1

    # línea con efecto de escritura
    tag = f"> {CFG['tagline']}"
    cw = 8.4  # ancho aprox. de un carácter a 14px
    n = len(tag)
    widths = [round(k * cw, 1) for k in range(n + 1)]
    seq = widths + [widths[-1]] * 14 + widths[::-1][::3] + [0] * 3
    vals = ";".join(map(str, seq))
    xs = ";".join(str(round(24 + w, 1)) for w in seq)
    dur = len(seq) * 0.075
    s.append(f'<clipPath id="type"><rect x="24" y="440" height="26" width="0">'
             f'<animate attributeName="width" values="{vals}" dur="{dur:.2f}s" calcMode="discrete" repeatCount="indefinite"/></rect></clipPath>')
    s.append(f'<text x="24" y="458" class="m" font-size="14" fill="{TEXT}" clip-path="url(#type)">'
             f'<tspan fill="{GREEN}">&gt;</tspan>{x(tag[1:])}</text>')
    s.append(f'<rect x="24" y="445" width="8" height="16" fill="{GREEN}" class="blink">'
             f'<animate attributeName="x" values="{xs}" dur="{dur:.2f}s" calcMode="discrete" repeatCount="indefinite"/></rect>')
    s.append("</svg>")
    return "".join(s)


# ---------- SIGNAL (stats + heatmap + lenguajes) ----------
def spark(values, x0, y0, w, h, color):
    if not values:
        return ""
    m = max(values) or 1
    step = w / max(1, len(values) - 1)
    pts = [(x0 + i*step, y0 + h - (v/m)*h) for i, v in enumerate(values)]
    line = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    area = f"M{x0},{y0+h} L" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts) + f" L{x0+w},{y0+h} Z"
    return (f'<path d="{area}" fill="{color}" fill-opacity="0.12"/>'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round"/>')


def signal(d):
    W, H = 900, 372
    days = d["days"]
    cur, best = streaks(days)
    weeks = []
    for i in range(0, len(days), 7):
        weeks.append(sum(c for _, c in days[i:i+7]))
    active = sum(1 for _, c in days if c)
    stars = sum(r["stars"] for r in d["repos"] if not r["fork"])
    s = [svg_open(W, H, "Estadísticas de GitHub")]
    s.append(f"""<defs><style>
.m{{font-family:{MONO}}} .s{{font-family:{SANS}}}
.cell{{opacity:0;animation:f .5s ease-out forwards}} @keyframes f{{to{{opacity:1}}}}
.bar{{transform-origin:left;transform:scaleX(0);animation:g 1.1s cubic-bezier(.2,.8,.2,1) forwards}} @keyframes g{{to{{transform:scaleX(1)}}}}
</style></defs>""")
    s.append(f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14" fill="{BG}" stroke="{LINE}"/>')
    s.append(f'<text x="24" y="34" class="m" font-size="12" fill="{GREEN}" letter-spacing="1.5">PROFILE.SIGNAL</text>')
    s.append(f'<text x="{W-24}" y="34" text-anchor="end" class="m" font-size="11" fill="{DIM}">datos en vivo · se actualiza solo cada día</text>')

    tiles = [
        ("Contribuciones", d["total"], "último año", GREEN, weeks[-16:]),
        ("Commits", d["commits"], f"{active} días activos", PURPLE, None),
        ("Repositorios", d["repo_count"], f"★ {stars} estrellas", AMBER, None),
        ("Racha", cur, f"máxima: {best} días", CYAN, None) if cur else
        ("Mejor racha", best, "días seguidos", CYAN, None),
    ]
    tw, gap = 204, 12
    for i, (lab, val, sub, col, sp) in enumerate(tiles):
        tx = 24 + i * (tw + gap)
        s.append(f'<rect x="{tx}" y="50" width="{tw}" height="92" rx="10" fill="{PANEL}" stroke="{LINE}"/>')
        s.append(f'<rect x="{tx+8}" y="66" width="3" height="60" rx="1.5" fill="{col}"/>')
        s.append(f'<text x="{tx+18}" y="74" class="s" font-size="12.5" fill="{MUTED}">{x(lab)}</text>')
        s.append(f'<text x="{tx+18}" y="111" class="s" font-size="30" font-weight="700" fill="{col}">{val}</text>')
        s.append(f'<text x="{tx+18}" y="130" class="m" font-size="11" fill="{DIM}">{x(sub)}</text>')
        if sp:
            s.append(spark(sp, tx + 110, 86, 80, 38, col))

    # heatmap
    hx, hy, cs, cg = 40, 180, 8, 2
    s.append(f'<rect x="24" y="154" width="584" height="204" rx="10" fill="{PANEL}" stroke="{LINE}"/>')
    s.append(f'<text x="{hx}" y="168" class="m" font-size="11" fill="{GREEN}" letter-spacing="1.5">CONTRIBUTION.ACTIVITY</text>')
    if days:
        first = dt.date.fromisoformat(days[0][0])
        offset = (first.weekday() + 1) % 7  # domingo = 0
        mx = max(c for _, c in days) or 1
        last_m = None
        for i, (date, c) in enumerate(days):
            k = i + offset
            col, row = k // 7, k % 7
            dd = dt.date.fromisoformat(date)
            if row == 0 or i == 0:
                if dd.month != last_m and dd.day <= 7 and col < 52:
                    s.append(f'<text x="{hx + 28 + col*(cs+cg)}" y="{hy + 8}" class="m" font-size="9.5" fill="{DIM}">{MESES[dd.month-1]}</text>')
                    last_m = dd.month
            lvl = 0 if c == 0 else 1 + min(3, int(4 * c / (mx + 1)))
            delay = 0.2 + col * 0.012
            s.append(f'<rect class="cell" style="animation-delay:{delay:.2f}s" x="{hx + 28 + col*(cs+cg)}" y="{hy + 16 + row*(cs+cg)}" '
                     f'width="{cs}" height="{cs}" rx="2" fill="{HEAT[lvl]}"><title>{date}: {c}</title></rect>')
        for row, lab in [(1, "lun"), (3, "mié"), (5, "vie")]:
            s.append(f'<text x="{hx}" y="{hy + 24 + row*(cs+cg)}" class="m" font-size="9.5" fill="{DIM}">{lab}</text>')
    ly = hy + 16 + 7*(cs+cg) + 22
    s.append(f'<text x="{hx}" y="{ly}" class="m" font-size="11" fill="{MUTED}">{d["total"]} contribuciones en el último año</text>')
    lx = hx + 28 + 53*(cs+cg) - 5*(cs+3) - 70
    s.append(f'<text x="{lx}" y="{ly}" class="m" font-size="10" fill="{DIM}">menos</text>')
    for i, c in enumerate(HEAT):
        s.append(f'<rect x="{lx + 38 + i*(cs+3)}" y="{ly-9}" width="{cs}" height="{cs}" rx="2" fill="{c}"/>')
    s.append(f'<text x="{lx + 38 + 5*(cs+3) + 4}" y="{ly}" class="m" font-size="10" fill="{DIM}">más</text>')
    # semanas (mini resumen)
    s.append(f'<path d="M{hx} {ly+14} H{hx + 28 + 53*(cs+cg)}" stroke="{LINE}"/>')
    s.append(spark(weeks, hx, ly + 22, 28 + 53*(cs+cg) - 2, 34, GREEN))

    # lenguajes
    lx0, lw = 636, 228
    s.append(f'<rect x="{lx0-12}" y="154" width="{lw+24}" height="204" rx="10" fill="{PANEL}" stroke="{LINE}"/>')
    s.append(f'<text x="{lx0}" y="178" class="m" font-size="11" fill="{GREEN}" letter-spacing="1.5">LANGUAGE.STACK</text>')
    langs = sorted(d["languages"].items(), key=lambda kv: -kv[1])
    tot = sum(v for _, v in langs) or 1
    top = langs[:5]
    if len(langs) > 5:
        top.append(("Otros", sum(v for _, v in langs[5:])))
    # barra apilada
    bx = lx0
    s.append(f'<g class="bar" style="animation-delay:.3s">')
    for name, v in top:
        w = lw * v / tot
        s.append(f'<rect x="{bx:.1f}" y="192" width="{max(w, 0):.1f}" height="8" fill="{LANG_COLORS.get(name, "#8b949e")}"/>')
        bx += w
    s.append('</g>')
    for i, (name, v) in enumerate(top):
        yy = 224 + i * 22
        pct = 100 * v / tot
        col = LANG_COLORS.get(name, "#8b949e")
        s.append(f'<circle cx="{lx0+5}" cy="{yy-4}" r="4.5" fill="{col}"/>')
        s.append(f'<text x="{lx0+18}" y="{yy}" class="m" font-size="12" fill="{TEXT}">{x(name)}</text>')
        s.append(f'<text x="{lx0+lw}" y="{yy}" text-anchor="end" class="m" font-size="12" fill="{MUTED}">{pct:.1f}%</text>')
        s.append(f'<rect x="{lx0+104}" y="{yy-8}" width="70" height="5" rx="2.5" fill="{LINE}"/>')
        s.append(f'<rect class="bar" style="animation-delay:{0.4 + i*0.1:.1f}s" x="{lx0+104}" y="{yy-8}" width="{70*v/top[0][1]:.1f}" height="5" rx="2.5" fill="{col}"/>')
    if not top:
        s.append(f'<text x="{lx0}" y="230" class="m" font-size="12" fill="{MUTED}">sin datos todavía</text>')
    s.append("</svg>")
    return "".join(s)


# ---------- tarjetas de repos ----------
def wrap(text, n):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][: n - 1].rstrip() + "…"
    return lines


def repo_card(r):
    W, H = 440, 132
    desc = r.get("override") or CFG.get("descriptions", {}).get(r["name"]) or r["description"] or "Proyecto en desarrollo"
    lang = r["language"]
    col = LANG_COLORS.get(lang, "#8b949e")
    s = [svg_open(W, H, r["name"])]
    s.append(f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{PANEL}" stroke="{LINE}"/>')
    s.append(f'<clipPath id="c"><rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12"/></clipPath>')
    s.append(f'<rect x="0" y="0" width="{W}" height="3" fill="{col}" opacity="0.9" clip-path="url(#c)"/>')
    s.append(f'<rect x="20" y="22" width="30" height="30" rx="8" fill="{col}" fill-opacity="0.15" stroke="{col}" stroke-opacity="0.5"/>')
    s.append(f'<text x="35" y="42" text-anchor="middle" font-family="{MONO}" font-size="13" font-weight="700" fill="{col}">{x((lang or "·")[:2])}</text>')
    s.append(f'<text x="62" y="35" font-family="{MONO}" font-size="15" font-weight="700" fill="{CYAN}">{x(r.get("title") or r["name"])}</text>')
    sub = "código privado · en desarrollo" if r.get("private") else f"actualizado {hace(r['pushed'])}"
    s.append(f'<text x="62" y="52" font-family="{MONO}" font-size="11" fill="{DIM}">{sub}</text>')
    for i, line in enumerate(wrap(desc, 52)):
        s.append(f'<text x="20" y="{78 + i*18}" font-family="{SANS}" font-size="13" fill="{MUTED}">{x(line)}</text>')
    y = 118
    if lang:
        s.append(f'<circle cx="25" cy="{y-4}" r="5" fill="{col}"/>')
        s.append(f'<text x="36" y="{y}" font-family="{MONO}" font-size="11.5" fill="{TEXT}">{x(lang)}</text>')
    if r.get("private"):
        s.append(f'<rect x="{W-98}" y="{y-14}" width="78" height="20" rx="10" fill="{AMBER}" fill-opacity="0.12" stroke="{AMBER}" stroke-opacity="0.45"/>')
        s.append(f'<text x="{W-59}" y="{y}" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{AMBER}">PRIVADO</text>')
    else:
        s.append(f'<text x="{W-20}" y="{y}" text-anchor="end" font-family="{MONO}" font-size="11.5" fill="{MUTED}">★ {r["stars"]}   ⑂ {r["forks"]}</text>')
    s.append("</svg>")
    return "".join(s)


def update_readme(d, featured):
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    cells = []
    for r in featured:
        img = f'<img src="assets/repos/{r["name"]}.svg" width="100%" alt="{x(r.get("title") or r["name"])}"/>'
        cells.append(img if r.get("private") else f'<a href="{r["url"]}">{img}</a>')
    rows = []
    for i in range(0, len(cells), 2):
        pair = cells[i:i+2]
        rows.append("<tr>" + "".join(f'<td width="50%">{c}</td>' for c in pair) + "</tr>")
    block = "<table>\n" + "\n".join(rows) + "\n</table>" if rows else "_Pronto…_"
    text = re.sub(r"(<!-- PROJECTS:START -->).*?(<!-- PROJECTS:END -->)",
                  lambda m: f"{m.group(1)}\n{block}\n{m.group(2)}", text, flags=re.S)
    text = re.sub(r"(<!-- UPDATED:START -->).*?(<!-- UPDATED:END -->)",
                  lambda m: f"{m.group(1)}{TODAY.isoformat()}{m.group(2)}", text, flags=re.S)
    readme.write_text(text, encoding="utf-8")


def main():
    if "--data" in sys.argv:
        d = json.loads(Path(sys.argv[sys.argv.index("--data") + 1]).read_text())
    else:
        if not TOKEN:
            raise SystemExit("Falta GH_TOKEN")
        d = fetch()
    by_name = {r["name"]: r for r in d["repos"]}
    featured = []
    for f in CFG.get("featured", []):
        if f.get("private"):
            featured.append({"name": f["repo"], "title": f.get("title"), "override": f.get("description"),
                             "description": None, "language": f.get("language"), "private": True,
                             "stars": 0, "forks": 0, "url": None, "pushed": None})
        elif f["repo"] in by_name:
            featured.append(dict(by_name[f["repo"]], override=f.get("description"), title=f.get("title")))
    (ASSETS / "repos").mkdir(parents=True, exist_ok=True)
    for old in (ASSETS / "repos").glob("*.svg"):
        old.unlink()
    (ASSETS / "hero.svg").write_text(hero(d), encoding="utf-8")
    (ASSETS / "signal.svg").write_text(signal(d), encoding="utf-8")
    for r in featured:
        (ASSETS / "repos" / f"{r['name']}.svg").write_text(repo_card(r), encoding="utf-8")
    update_readme(d, featured)
    print(f"OK: {d['total']} contribuciones, {len(featured)} proyectos destacados")


if __name__ == "__main__":
    main()
