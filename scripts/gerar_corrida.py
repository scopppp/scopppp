#!/usr/bin/env python3
"""Gera assets/corrida-contribuicoes.svg: um carro de corrida percorre o seu
gráfico de contribuições do GitHub e "recolhe" cada dia com commits.

Uso:
    GITHUB_TOKEN=... python scripts/gerar_corrida.py --user SEU_USUARIO
    python scripts/gerar_corrida.py --demo          # dados de exemplo, sem rede

Só usa a biblioteca padrão do Python (roda direto no GitHub Actions).
"""
import argparse
import json
import os
import random
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

SANS = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
MONO = "'JetBrains Mono', Consolas, 'DejaVu Sans Mono', monospace"
RED, AMBER, WHITE, MUTED = "#ff3d3d", "#ffb300", "#f5f6f8", "#8b949e"
LEVELS = ["#1a2029", "#5a2a14", "#a6401a", "#e8621e", "#ffb300"]  # combustível: vazio → cheio
EATEN = "#2e3846"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}"""
LEVEL_MAP = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "corrida-contribuicoes"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise RuntimeError(data["errors"])
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [[(d["date"], d["contributionCount"], LEVEL_MAP.get(d["contributionLevel"], 0)) for d in w["contributionDays"]] for w in cal["weeks"]]
    return weeks, cal["totalContributions"]


def demo():
    random.seed(42)
    start = date.today() - timedelta(days=date.today().weekday() + 1 + 52 * 7)
    weeks, total = [], 0
    for w in range(53):
        days = []
        for d in range(7):
            day = start + timedelta(days=w * 7 + d)
            if day > date.today():
                break
            n = random.choice([0, 0, 0, 0, 1, 2, 3, 5, 8]) if random.random() < 0.55 + w / 200 else 0
            total += n
            lvl = 0 if n == 0 else 1 if n < 2 else 2 if n < 4 else 3 if n < 7 else 4
            days.append((day.isoformat(), n, lvl))
        weeks.append(days)
    return weeks, total


def top_car():
    return (
        '<rect x="-13" y="-8.5" width="6" height="3.5" rx="1" fill="#0a0a0a"/><rect x="5" y="-8.5" width="6" height="3.5" rx="1" fill="#0a0a0a"/>'
        '<rect x="-13" y="5" width="6" height="3.5" rx="1" fill="#0a0a0a"/><rect x="5" y="5" width="6" height="3.5" rx="1" fill="#0a0a0a"/>'
        f'<path d="M-15,-5 Q-15,-7 -12,-7 L10,-7 Q15,-7 16,-2 L16,2 Q15,7 10,7 L-12,7 Q-15,7 -15,5 Z" fill="{RED}"/>'
        '<path d="M2,-5 L7,-4 Q8,0 7,4 L2,5 Z" fill="#11161f"/><path d="M-9,-5 L-5,-5 L-5,5 L-9,5 Z" fill="#11161f"/>'
        '<rect x="-14" y="-1" width="30" height="2" fill="#fff" opacity=".85"/>'
        '<circle cx="15" cy="-4" r="1.4" fill="#fff6c8"/><circle cx="15" cy="4" r="1.4" fill="#fff6c8"/>'
    )


def build_svg(weeks, total, is_demo=False):
    CELL, GAP = 13, 4
    STEP = CELL + GAP
    ox, oy = 46, 78
    ncols = len(weeks)
    W = ox * 2 + ncols * STEP - GAP
    H = oy + 7 * STEP + 58

    # caminho em "zigue-zague" pelas colunas (desce uma semana, sobe a próxima)
    order = []
    for c in range(ncols):
        rows = range(7) if c % 2 == 0 else range(6, -1, -1)
        order += [(c, r) for r in rows]
    centers = [(ox + c * STEP + CELL / 2, oy + r * STEP + CELL / 2) for c, r in order]
    # entrada e saída da pista
    pts = [(ox - 30, centers[0][1])] + centers + [(centers[-1][0] + 40, centers[-1][1])]
    seg = [abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
    total_len = sum(seg)
    cum = [0.0]
    for s in seg:
        cum.append(cum[-1] + s)

    DUR, RUN = 28.0, 0.9
    cells = []
    idx = {cr: i + 1 for i, cr in enumerate(order)}
    collected = 0
    for c, week in enumerate(weeks):
        for r, (day, count, lvl) in enumerate(week):
            x, y = ox + c * STEP, oy + r * STEP
            col = LEVELS[lvl]
            title = f"<title>{day}: {count} contribuição{'ões' if count != 1 else ''}</title>"
            if lvl == 0:
                cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{col}">{title}</rect>')
                continue
            collected += 1
            t = cum[idx[(c, r)]] / total_len * RUN
            k = f"0;{t:.4f};{min(t + 0.004, 0.999):.4f};1"
            cells.append(
                f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{col}">{title}'
                f'<animate attributeName="fill" values="{col};{col};{EATEN};{EATEN}" keyTimes="{k}" dur="{DUR}s" repeatCount="indefinite"/></rect>'
            )
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    months, last, last_c = [], None, -9
    names = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    for c, week in enumerate(weeks):
        if not week:
            continue
        m = int(week[0][0][5:7])
        if m == last:
            continue
        last = m
        if c < ncols - 2 and c - last_c >= 3:
            months.append(f'<text x="{ox + c * STEP}" y="{oy - 10}" font-family="{MONO}" font-size="11" fill="{MUTED}">{names[m - 1]}</text>')
            last_c = c
    days_lbl = "".join(
        f'<text x="{ox - 10}" y="{oy + r * STEP + 10}" font-family="{MONO}" font-size="10" text-anchor="end" fill="{MUTED}">{t}</text>'
        for r, t in ((1, "seg"), (3, "qua"), (5, "sex"))
    )
    legend_x = W - ox - 5 * STEP - 80
    legend = (
        f'<text x="{legend_x - 8}" y="{H - 22}" font-family="{MONO}" font-size="11" text-anchor="end" fill="{MUTED}">tanque vazio</text>'
        + "".join(f'<rect x="{legend_x + i * STEP}" y="{H - 32}" width="{CELL}" height="{CELL}" rx="3" fill="{c}"/>' for i, c in enumerate(LEVELS))
        + f'<text x="{legend_x + 5 * STEP + 6}" y="{H - 22}" font-family="{MONO}" font-size="11" fill="{MUTED}">cheio</text>'
    )
    tag = "  ·  PRÉVIA (dados de exemplo)" if is_demo else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Corrida de contribuições: {total} contribuições no último ano">
<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#121821"/><stop offset="1" stop-color="#0a0d12"/></linearGradient>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<rect width="{W}" height="{H}" rx="16" fill="url(#bg)" stroke="#2a303a"/>
<text x="{ox}" y="36" font-family="{SANS}" font-size="13" font-weight="700" letter-spacing="3.5" fill="{AMBER}">CORRIDA DE CONTRIBUIÇÕES{tag}</text>
<text x="{W - ox}" y="36" font-family="{MONO}" font-size="13" text-anchor="end" fill="{WHITE}"><tspan fill="{RED}" font-weight="700">{total}</tspan> contribuições · {collected} dias no tanque</text>
{''.join(months)}{days_lbl}
{''.join(cells)}
<path id="rota" d="{path}" fill="none" stroke="none"/>
<g filter="url(#glow)">{top_car()}
<animateMotion dur="{DUR}s" repeatCount="indefinite" rotate="auto" keyPoints="0;1;1" keyTimes="0;{RUN};1" calcMode="linear"><mpath href="#rota"/></animateMotion></g>
<text x="{ox}" y="{H - 22}" font-family="{MONO}" font-size="11" fill="{MUTED}">cada commit é combustível · atualizado todo dia pelo GitHub Actions</text>
{legend}
</svg>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER"))
    ap.add_argument("--out", default="assets/corrida-contribuicoes.svg")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        weeks, total = demo()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not (a.user and token):
            sys.exit("Defina --user e a variável GITHUB_TOKEN (ou use --demo).")
        weeks, total = fetch(a.user, token)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(build_svg(weeks, total, a.demo), encoding="utf-8")
    print(f"Gerado {a.out}: {total} contribuições")


if __name__ == "__main__":
    main()
