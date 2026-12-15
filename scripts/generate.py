#!/usr/bin/env python3
"""Génère les images animées du README de profil (thème eau).

Lancé chaque jour par .github/workflows/update.yml. Avec GITHUB_TOKEN, les
contributions viennent de l'API GraphQL ; sans, de la page publique du profil.
Aucune dépendance : bibliothèque standard uniquement.
"""
import datetime as dt
import json
import math
import os
import re
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "Bielorretto")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path(__file__).resolve().parent.parent / "assets"

NAME_FIRST = "Mouhammed El Amine "
NAME_LAST = "Diouf"
TAGLINE = "Passionné d'entrepreneuriat et de code."

PROJECTS = [
    ("miki", "Prototype d'assistante vocale pour le 115 : elle décroche les appels manqués et transmet un pré-dossier au SI SIAO.", "#4FD8F5"),
    ("Solvena", "Suivi de prévention ICOPE pour les personnes âgées : assistant vocal au téléphone et tableau de bord pour le médecin.", "#8EF0C8"),
    ("map", "Accès Urgences : le temps de route réel jusqu'aux urgences pour chaque habitant de France.", "#FFD08A"),
]

CYAN, MINT, AMBER, PINK, SKY = "#4FD8F5", "#8EF0C8", "#FFD08A", "#FFA8B2", "#A8D0FF"
SANS = "Inter, 'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Consolas, monospace"


# ---------- données ----------

def get(url, data=None):
    headers = {"User-Agent": "profile-readme-generator", "Accept": "application/vnd.github+json"}
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"bearer {TOKEN}"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def contributions():
    """Renvoie (total sur un an, [(date, niveau 0-4)] du plus ancien au plus récent)."""
    if TOKEN:
        q = {"query": """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
              totalContributions weeks{contributionDays{date contributionLevel}}}}}}""", "variables": {"u": USER}}
        cal = json.loads(get("https://api.github.com/graphql", json.dumps(q).encode()))
        cal = cal["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        lv = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
        days = [(d["date"], lv[d["contributionLevel"]]) for w in cal["weeks"] for d in w["contributionDays"]]
        return cal["totalContributions"], days
    html = get(f"https://github.com/users/{USER}/contributions")
    days = sorted((m.group(1), int(m.group(2))) for m in re.finditer(
        r'data-date="(\d{4}-\d\d-\d\d)"[^>]*data-level="(\d)"', html))
    m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    return (int(m.group(1).replace(",", "")) if m else 0), days


def streak(days):
    today = dt.date.today().isoformat()
    n = 0
    for date, level in reversed(days):
        if date > today:
            continue
        if level == 0:
            if date == today and n == 0:
                continue  # la journée n'est pas finie
            break
        n += 1
    return n


def repos():
    data = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner"))
    return [r for r in data if not r["fork"] and r["name"] != USER]


def languages(rs):
    total = {}
    for r in rs:
        for lang, size in json.loads(get(r["languages_url"])).items():
            total[lang] = total.get(lang, 0) + size
    s = sum(total.values()) or 1
    top = sorted(total.items(), key=lambda kv: -kv[1])
    out = [(k, v / s) for k, v in top[:3]]
    rest = 1 - sum(p for _, p in out)
    if rest > 0.005:
        out.append(("Autres", rest))
    return out


# ---------- briques SVG ----------

def defs_bg(w, h):
    return f"""<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#172E58"/><stop offset=".4" stop-color="#22427C"/>
<stop offset=".75" stop-color="#2F5598"/><stop offset="1" stop-color="#4170BA"/></linearGradient>
<radialGradient id="glow" cx=".3" cy=".3" r=".6"><stop offset="0" stop-color="#5A96FF" stop-opacity=".22"/>
<stop offset="1" stop-color="#5A96FF" stop-opacity="0"/></radialGradient>
<linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#C8E4FF" stop-opacity=".10"/>
<stop offset=".45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#C8E4FF" stop-opacity=".05"/></linearGradient>
<clipPath id="card"><rect width="{w}" height="{h}" rx="28"/></clipPath>"""


def glass(w, h):
    """Fond bleu + effet verre de Solvena : bord clair et reflet en haut à gauche."""
    return f"""<rect width="{w}" height="{h}" rx="28" fill="url(#bg)"/>
<rect width="{w}" height="{h}" rx="28" fill="url(#glow)"/>
<rect width="{w}" height="{h}" rx="28" fill="url(#sheen)"/>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="27.5" fill="none" stroke="#E1F0FF" stroke-opacity=".35"/>
<path d="M2 {h*0.45:.0f} V30 A28 28 0 0 1 30 2 H{w*0.45:.0f}" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="1.5" stroke-linecap="round"/>"""


def waves(w, specs):
    """Bandes translucides qui dérivent, comme le fond animé de Solvena."""
    out = []
    for i, (y, h, amp, dur, rgb, rev) in enumerate(specs):
        p = w  # une période = toute la largeur, on dessine deux périodes
        d = f"M0 {h/2} Q{p/4} {h/2-amp} {p/2} {h/2} T{p} {h/2} T{1.5*p} {h/2} T{2*p} {h/2} V{h} H0 Z"
        direction = "reverse" if rev else "normal"
        out.append(f'<g transform="translate(0 {y})"><path class="drift" style="animation-duration:{dur}s;animation-direction:{direction}" '
                   f'd="{d}" fill="rgb({rgb})" fill-opacity=".05" stroke="rgb({rgb})" stroke-opacity=".22" stroke-width="1.5"/></g>')
    return "\n".join(out)


def bubbles(w, h, n, seed):
    out = []
    for _ in range(n):
        seed = seed * 16807 % 2147483647
        x = seed / 2147483647 * w
        seed = seed * 16807 % 2147483647
        r = 2 + seed / 2147483647 * 7
        seed = seed * 16807 % 2147483647
        dur = 9 + seed / 2147483647 * 10
        seed = seed * 16807 % 2147483647
        delay = seed / 2147483647 * dur
        out.append(f'<circle class="bubble" cx="{x:.0f}" cy="{h + 12}" r="{r:.1f}" style="animation-duration:{dur:.1f}s;animation-delay:-{delay:.1f}s"/>')
    return "\n".join(out)


def style(extra=""):
    return f"""<style>
.drift{{transform-box:fill-box;animation:drift linear infinite}}
@keyframes drift{{to{{transform:translateX(-50%)}}}}
.bubble{{fill:url(#bub);stroke:#D2EBFF;stroke-opacity:.55;animation:rise linear infinite}}
@keyframes rise{{0%{{transform:translateY(0);opacity:0}}10%{{opacity:.8}}100%{{transform:translateY(-420px);opacity:0}}}}
{extra}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs><radialGradient id="bub" cx=".32" cy=".28" r=".7"><stop offset="0" stop-color="#fff" stop-opacity=".5"/>
<stop offset=".6" stop-color="#fff" stop-opacity=".04"/></radialGradient></defs>"""


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(title)}"><title>{escape(title)}</title>\n{body}\n</svg>\n')


def heading(x, y, icon, text):
    return (f'<g transform="translate({x} {y - 17})" fill="none" stroke="{SKY}" stroke-width="2" stroke-linecap="round">{icon}</g>'
            f'<text x="{x + 34}" y="{y}" font-family="{SANS}" font-size="21" font-weight="600" fill="#fff">{escape(text)}</text>')


def wrap(text, n):
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > n:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur]


# ---------- les images ----------

def hero():
    w, h = 1200, 340
    tx, ty, fs = 64, 222, 20
    cw = fs * 0.6  # largeur d'un caractère en police mono
    n = len(TAGLINE)
    start, per = 0.6, 0.075
    total = start + n * per + 4  # on retape la phrase toutes les ~7 s
    a = start / total * 100  # début de la frappe, en %
    b = (start + n * per) / total * 100  # fin de la frappe, en %
    typing = (f".type{{transform-box:fill-box;transform-origin:left;animation:type {total:.2f}s infinite}}"
              f"@keyframes type{{0%,{a:.2f}%{{transform:scaleX(0);animation-timing-function:steps({n},end)}}{b:.2f}%,100%{{transform:scaleX(1)}}}}"
              f".caret{{animation:caret {total:.2f}s infinite,blink 1s step-end infinite}}"
              f"@keyframes caret{{0%,{a:.2f}%{{transform:translateX(0);animation-timing-function:steps({n},end)}}{b:.2f}%,100%{{transform:translateX({n * cw:.1f}px)}}}}")
    body = f"""{style('.bob{animation:bob 4s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-8px)}}'
               '@keyframes blink{50%{opacity:0}}' + typing)}
<defs>{defs_bg(w, h)}<clipPath id="type"><rect class="type" x="{tx + 26}" y="{ty - 22}" height="32" width="{n * cw:.1f}"/></clipPath></defs>
{glass(w, h)}
<g clip-path="url(#card)">
{waves(w, [(40, 160, 70, 38, "150,205,255", False), (190, 150, 60, 52, "110,175,255", True)])}
{bubbles(w, h, 16, 7)}
</g>
<text x="{tx}" y="104" font-family="{SANS}" font-size="14" font-weight="600" letter-spacing="2" fill="{SKY}">{USER.upper()} / README.MD</text>
<text x="{tx}" y="170" font-family="{SANS}" font-size="54" font-weight="700" letter-spacing="-1" fill="#fff">{escape(NAME_FIRST)}<tspan fill="{CYAN}">{escape(NAME_LAST)}</tspan></text>
<text x="{tx}" y="{ty}" font-family="{MONO}" font-size="{fs}" fill="{MINT}">~</text>
<text x="{tx + 26}" y="{ty}" font-family="{MONO}" font-size="{fs}" fill="#fff" fill-opacity=".92" clip-path="url(#type)">{escape(TAGLINE)}</text>
<rect class="caret" x="{tx + 26}" y="{ty - 18}" width="2.5" height="24" fill="{CYAN}"/>
<g transform="translate(1030 168)"><g class="bob">
<g transform="scale(2.4)" fill="none" stroke-linecap="round">
<g stroke="{CYAN}" stroke-width="1.6" opacity=".7"><path d="M-14 -30 A32 32 0 0 1 12 -31"/><path d="M31 -6 A32 32 0 0 1 27 14"/><path d="M-10 31 A32 32 0 0 1 -28 18"/></g>
<path d="M0 -24 C10 -11 17 -2 17 7 A17 17 0 0 1 -17 7 C-17 -2 -10 -11 0 -24 Z" fill="{CYAN}" fill-opacity=".18" stroke="{CYAN}" stroke-width="1.6"/>
<path d="M-8 9 A8 8 0 0 0 0 16" stroke="{MINT}" stroke-width="2"/></g></g></g>"""
    return svg(w, h, body, f"{NAME_FIRST}{NAME_LAST} — {TAGLINE}")


def stack(langs):
    w, h = 590, 330
    colors = [CYAN, MINT, AMBER, PINK]
    rows = []
    for i, (name, p) in enumerate(langs[:4]):
        y = 112 + i * 56
        c = colors[i]
        full = (w - 104) * p
        rows.append(f"""<text x="52" y="{y}" font-family="{SANS}" font-size="17" font-weight="600" fill="#fff">{escape(name)}</text>
<text x="{w - 52}" y="{y}" text-anchor="end" font-family="{SANS}" font-size="15" font-weight="600" fill="{c}">{p * 100:.0f} %</text>
<rect x="52" y="{y + 12}" width="{w - 104}" height="8" rx="4" fill="#fff" fill-opacity=".1"/>
<rect x="52" y="{y + 12}" width="{full:.1f}" height="8" rx="4" fill="{c}" filter="url(#g{i})">
<animate attributeName="width" from="0" to="{full:.1f}" dur="1.6s" begin="{0.2 + i * 0.15:.2f}s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines="0 0 .2 1"/></rect>
<filter id="g{i}" x="-20%" y="-200%" width="140%" height="500%"><feGaussianBlur in="SourceGraphic" stdDeviation="3" result="b"/>
<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>""")
    icon = '<path d="M4 17l6-5-6-5"/><path d="M12 19h8"/>'
    body = f"""{style()}<defs>{defs_bg(w, h)}</defs>{glass(w, h)}
<g clip-path="url(#card)">{waves(w, [(200, 140, 40, 30, "110,175,255", False)])}</g>
{heading(52, 58, icon, "Ma stack")}
<line x1="52" y1="78" x2="{w - 52}" y2="78" stroke="#fff" stroke-opacity=".18"/>
{''.join(rows)}"""
    return svg(w, h, body, "Ma stack : " + ", ".join(f"{n} {p * 100:.0f} %" for n, p in langs))


def water(since, contribs, cur_streak, n_repos, stars):
    w, h = 590, 330
    years = dt.date.today().year - since
    level = min(0.9, 0.25 + years * 0.08)  # la jauge monte un peu chaque année
    cx, cy, r = 112, 158, 60
    top = cy + r - 2 * r * level
    period = 2 * r

    def gauge_wave(dy, amp, dur, color, op, rev):
        d = (f"M{cx - r} {top + dy} q{period / 4} {-amp} {period / 2} 0 t{period / 2} 0 t{period / 2} 0 t{period / 2} 0 "
             f"V{cy + r + 4} H{cx - r} Z")
        return (f'<path class="drift" style="animation-duration:{dur}s;animation-direction:{"reverse" if rev else "normal"}" '
                f'd="{d}" fill="{color}" fill-opacity="{op}"/>')

    stats = [(contribs, "contributions / an", MINT), (cur_streak, "jour de série" if cur_streak < 2 else "jours de série", CYAN),
             (n_repos, "repos publics", AMBER), (stars, "étoiles reçues", PINK)]
    cells = []
    for i, (v, label, c) in enumerate(stats):
        x = 52 + i * ((w - 104) / 4)
        cells.append(f'<text x="{x:.0f}" y="282" font-family="{SANS}" font-size="28" font-weight="700" fill="{c}">{v}</text>'
                     f'<text x="{x:.0f}" y="304" font-family="{SANS}" font-size="13" fill="#fff" fill-opacity=".8">{escape(label)}</text>')
    icon = '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>'
    body = f"""{style('.pulse{animation:pulse 2.8s ease-in-out infinite}@keyframes pulse{50%{opacity:.7}}')}
<defs>{defs_bg(w, h)}<clipPath id="gauge"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath></defs>{glass(w, h)}
{heading(52, 58, icon, "Niveau d'eau")}
<line x1="52" y1="78" x2="{w - 52}" y2="78" stroke="#fff" stroke-opacity=".18"/>
<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" fill-opacity=".04"/>
<g clip-path="url(#gauge)">{gauge_wave(0, 12, 4, CYAN, .55, False)}{gauge_wave(4, 10, 6, MINT, .45, True)}</g>
<circle class="pulse" cx="{cx}" cy="{cy}" r="{r + 1.5}" fill="none" stroke="{MINT}" stroke-width="3"/>
<text x="{cx}" y="{cy + 9}" text-anchor="middle" font-family="{SANS}" font-size="26" font-weight="700" fill="#fff" stroke="#081022" stroke-opacity=".35" stroke-width="3" paint-order="stroke">{years} ans</text>
<text x="{cx + r + 30}" y="{cy - 4}" font-family="{SANS}" font-size="16" fill="#fff" fill-opacity=".88">de code,</text>
<text x="{cx + r + 30}" y="{cy + 20}" font-family="{SANS}" font-size="16" fill="#fff" fill-opacity=".88">depuis <tspan font-weight="700" fill="{CYAN}">{since}</tspan></text>
<line x1="52" y1="242" x2="{w - 52}" y2="242" stroke="#fff" stroke-opacity=".1"/>
{''.join(cells)}"""
    return svg(w, h, body, f"{years} ans de code depuis {since}, {contribs} contributions sur un an, série de {cur_streak} jour{"s" if cur_streak > 1 else ""}")


def contrib(total, days):
    w, h = 1200, 268
    shades = ["#FFFFFF", "#4F8CDC", "#43AAEE", CYAN, MINT]
    alpha = [0.08, 0.6, 0.8, 1, 1]
    days = days[-53 * 7:]
    first = dt.date.fromisoformat(days[0][0])
    off = (first.weekday() + 1) % 7  # la grille GitHub commence le dimanche
    step, rad = 20, 7
    cols = (off + len(days) + 6) // 7
    x0 = (w - cols * step) / 2 + step / 2
    cells = []
    for i, (date, lv) in enumerate(days):
        k = i + off
        c, d = divmod(k, 7)
        dist = math.hypot(c - cols / 2, (d - 3) * 2)
        cells.append(f'<circle class="c" cx="{x0 + c * step:.0f}" cy="{102 + d * step}" r="{rad}" fill="{shades[lv]}" '
                     f'fill-opacity="{alpha[lv]}" style="animation-delay:{dist * 0.07:.2f}s"><title>{date}</title></circle>')
    icon = '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="7" opacity=".6"/><circle cx="12" cy="12" r="10.5" opacity=".3"/>'
    body = f"""{style('.c{transform-box:fill-box;transform-origin:center;animation:ripple 6s ease-out infinite}'
               '@keyframes ripple{0%,100%{transform:none}6%{transform:scale(1.4)}14%{transform:none}}')}
<defs>{defs_bg(w, h)}</defs>{glass(w, h)}
{heading(52, 58, icon, "Contributions, en ondes")}
<text x="{w - 52}" y="58" text-anchor="end" font-family="{SANS}" font-size="15" fill="#fff" fill-opacity=".8"><tspan font-weight="700" fill="{MINT}">{total}</tspan> contributions sur un an</text>
<line x1="52" y1="78" x2="{w - 52}" y2="78" stroke="#fff" stroke-opacity=".18"/>
{''.join(cells)}"""
    return svg(w, h, body, f"{total} contributions sur un an")


def project(name, desc, color, lang):
    w, h = 390, 190
    lines = wrap(desc, 46)
    text = "".join(f'<tspan x="32" dy="{0 if i == 0 else 21}">{escape(l)}</tspan>' for i, l in enumerate(lines))
    body = f"""{style()}<defs>{defs_bg(w, h)}</defs>{glass(w, h)}
<circle cx="38" cy="46" r="6" fill="{color}"/><circle cx="38" cy="46" r="10" fill="{color}" fill-opacity=".25"/>
<text x="56" y="52" font-family="{SANS}" font-size="20" font-weight="600" fill="#fff">{escape(name)}</text>
<text x="32" y="88" font-family="{SANS}" font-size="14" fill="#fff" fill-opacity=".85">{text}</text>
<text x="32" y="{h - 24}" font-family="{SANS}" font-size="13" fill="{SKY}">{escape(lang)}</text>"""
    return svg(w, h, body, f"{name} — {desc}")


def main():
    OUT.mkdir(exist_ok=True)
    user = json.loads(get(f"https://api.github.com/users/{USER}"))
    since = int(user["created_at"][:4])
    rs = repos()
    total, days = contributions()
    by_name = {r["name"].lower(): r for r in rs}
    files = {
        "hero.svg": hero(),
        "stack.svg": stack(languages(rs)),
        "water.svg": water(since, total, streak(days), user["public_repos"], sum(r["stargazers_count"] for r in rs)),
        "contrib.svg": contrib(total, days),
    }
    for name, desc, color in PROJECTS:
        lang = (by_name.get(name.lower()) or {}).get("language") or ""
        files[f"project-{name.lower()}.svg"] = project(name, desc, color, lang)
    for fname, content in files.items():
        (OUT / fname).write_text(content, encoding="utf-8")
        print("écrit", fname)


if __name__ == "__main__":
    main()
