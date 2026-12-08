"""Build docs/index.html from results.json. Charts are plain SVG written here; the text comes from docs/text.json."""
import json, html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "results.json").read_text())
T = json.loads((ROOT / "docs" / "text.json").read_text())
INK, MUTED, ACCENT, PAPER = "#1A1712", "#5E584D", "#C45C26", "#F7F4EE"
FS = "font-family:'IBM Plex Mono',monospace;font-size:11px"


def short(w):
    return f"{w[:6]}…{w[-4:]}"


def pct(x, d=1):
    return "n/a" if x is None else f"{x*100:+.{d}f}" if False else f"{x*100:.{d}f}"


def cents(x, d=2):
    return "n/a" if x is None or x != x else f"{x*100:+.{d}f}"


def calib_svg():
    W, H, L, B, Tp, Rt = 460, 380, 48, 44, 16, 12
    pw, ph = W - L - Rt, H - B - Tp
    X = lambda v: L + v * pw
    Y = lambda v: Tp + (1 - v) * ph
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="c1t c1d"><title id="c1t">Calibration of outcome bets</title>'
         f'<desc id="c1d">Share of bets that won against the price paid, in ten bins, with 95% intervals.</desc>']
    for v in (0, .25, .5, .75, 1):
        o.append(f'<line x1="{L}" x2="{W-Rt}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{INK}" stroke-opacity=".12"/>')
        o.append(f'<text x="{L-8}" y="{Y(v)+4:.1f}" text-anchor="end" style="{FS}" fill="{MUTED}">{int(v*100)}%</text>')
        o.append(f'<text x="{X(v):.1f}" y="{H-B+18}" text-anchor="middle" style="{FS}" fill="{MUTED}">{int(v*100)}¢</text>')
    o.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" stroke="{INK}" stroke-dasharray="4 4" stroke-width="1"/>')
    o.append(f'<text x="{X(.62):.0f}" y="{Y(.52):.0f}" style="{FS}" fill="{MUTED}" transform="rotate(-38 {X(.62):.0f} {Y(.52):.0f})">won as often as priced</text>')
    for series, col, dx, solid in ((R["calibration_all_bets"], INK, -4, False), (R["calibration_eligible_wallets"], ACCENT, 4, True)):
        for b in series:
            if not b["n"] or b["n"] < 5:
                continue
            x, y = X(b["mean_price"]) + dx, Y(b["win_rate"])
            o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(b["lo95"]):.1f}" y2="{Y(b["hi95"]):.1f}" stroke="{col}" stroke-width="1"/>')
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{col if solid else PAPER}" stroke="{col}" stroke-width="1.25"/>')
    o.append(f'<text x="{L+8}" y="{Tp+14}" style="{FS}" fill="{INK}">○ every bet, n={sum(b["n"] for b in R["calibration_all_bets"])}</text>')
    o.append(f'<text x="{L+8}" y="{Tp+30}" style="{FS}" fill="{ACCENT}">● wallets with ≥{R["rule"]["n_min"]} bets, n={sum(b["n"] for b in R["calibration_eligible_wallets"])}</text>')
    o.append(f'<text x="{L+pw/2}" y="{H-6}" text-anchor="middle" style="{FS}" fill="{MUTED}">price paid for the side bet on</text>')
    o.append('</svg>')
    return "".join(o)


def interval_svg():
    ov = R["test"]["overall"]
    rows = []
    if ov.get("n"):
        rows.append(("Follow top 10", ov["mean_edge"], ov["ci95"], True))
    ev = ov.get("everyone") or {}
    if ev.get("n"):
        rows.append(("Copy all bets", ev["mean_edge"], ev["ci95"], False))
    pl = ov.get("placebo") or {}
    if pl.get("median") is not None:
        rows.append(("Random wallets", pl["median"], (pl["median"], pl["p95"]), False))
    W, rh, L, Rt, Tp = 460, 44, 120, 16, 24
    H = Tp + rh * len(rows) + 48
    vals = [v for r in rows for v in (r[1], r[2][0], r[2][1]) if v == v] + [0.0]
    lo, hi = min(vals) - 0.01, max(vals) + 0.01
    X = lambda v: L + (v - lo) / (hi - lo) * (W - L - Rt)
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="c2t c2d"><title id="c2t">Mean result per copy</title>'
         f'<desc id="c2d">Mean cents won per 1-dollar contract after a {R["rule"]["cost"]*100:.0f}-cent cost, with 95% intervals.</desc>']
    o.append(f'<line x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{Tp-8}" y2="{H-40}" stroke="{INK}" stroke-width="1"/>')
    t = lo
    import math
    step = 0.02 if hi - lo > 0.08 else 0.01
    t = math.ceil(lo / step) * step
    while t <= hi:
        o.append(f'<text x="{X(t):.1f}" y="{H-24}" text-anchor="middle" style="{FS}" fill="{MUTED}">{t*100:+.0f}</text>')
        t += step
    for i, (name, m, ci, foc) in enumerate(rows):
        y = Tp + rh * i + rh / 2
        col = ACCENT if foc else INK
        o.append(f'<text x="{L-12}" y="{y+4:.1f}" text-anchor="end" style="{FS}" fill="{INK}">{html.escape(name)}</text>')
        if ci[0] == ci[0]:
            o.append(f'<line x1="{X(ci[0]):.1f}" x2="{X(ci[1]):.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{col}" stroke-width="1.5"/>')
        o.append(f'<circle cx="{X(m):.1f}" cy="{y:.1f}" r="4.5" fill="{col}"/>')
    o.append(f'<text x="{(L+W-Rt)/2:.0f}" y="{H-4}" text-anchor="middle" style="{FS}" fill="{MUTED}">cents won per 1-dollar contract, after cost</text>')
    o.append('</svg>')
    return "".join(o)


def table(head, rows, cls=""):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def fold_table():
    import time
    rows = []
    for f in R["test"]["folds"]:
        r = f["result"]
        d = lambda t: time.strftime("%d %b", time.gmtime(t / 1000))
        rows.append([f'{d(f["start"])} to {d(f["end"])}', f["train_bets"], f["eligible"], f["picked"], f["copies"],
                     cents(r.get("mean_edge")) if r.get("n") else "no copies"])
    return table(["fold (UTC)", "train bets", "eligible", "picked", "copies", "edge, ¢"], rows)


def board():
    rows = [[short(r["wallet"]), r["tier"], r["n"], cents(r["edge"]), f'{r["z"]:.1f}', cents(r["shrunk"]), f'{r["bss"]:+.3f}',
             f'{r["brier_market"]:.3f}', f'{r["logloss_market"]:.3f}', f'{r["logloss_wallet"]:.3f}', f'{r["win_rate"]*100:.0f}%']
            for r in R["leaderboard"][:15]]
    return table(["wallet", "tier", "bets", "edge ¢", "z", "shrunk ¢", "Brier skill", "Brier mkt", "logloss mkt", "logloss wallet", "won"], rows)


def build():
    css = (ROOT / "docs" / "style.css").read_text()
    body = T["body"]
    for k, v in {"{{CALIB}}": calib_svg(), "{{INTERVAL}}": interval_svg(), "{{FOLDS}}": fold_table(), "{{BOARD}}": board(),
                 "{{PIPELINE}}": (ROOT / "docs/assets/pipeline.svg").read_text().replace('width="960" height="352" ', '')}.items():
        body = body.replace(k, v)
    page = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>outcome-herd</title><meta name="description" content="{html.escape(T["description"])}">
<style>{css}</style></head><body><main>
<header><h1>outcome-herd</h1><div class="rule"></div></header>
{body}
<footer><p>Paper / untested. Not financial advice. Read-only: this project never places, changes or cancels an order. Data: Hyperliquid public info API, collected {R["generated_utc"][:10]}. Preregistration hash <code>{R["prereg_sha256"]}</code>.</p>
<p><a href="https://github.com/PrafullJ0shi/outcome-herd">Source</a> · <a href="https://github.com/PrafullJ0shi/outcome-herd/blob/main/METHOD.md">Method</a> · <a href="results.json">results.json</a></p></footer>
</main></body></html>'''
    (ROOT / "docs" / "index.html").write_text(page)
    (ROOT / "docs" / "results.json").write_text((ROOT / "results.json").read_text())
    print("built", len(page))


build()
