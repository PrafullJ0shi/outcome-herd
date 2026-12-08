"""Pipeline diagram, hand placed on a 4 px grid. 8 nodes, straight connectors only."""
PAPER, INK, MUTED, ACCENT = "#F7F4EE", "#1A1712", "#5E584D", "#C45C26"
W, H = 960, 352
CX = [24, 264, 504, 744]   # column x
RY = [24, 144, 264]        # row y
NW, NH = 192, 64
nodes = {
    "results": (2, 0, "Results", "settledOutcome replies", "store"),
    "wallets": (0, 1, "Wallets", "herd + outcome traders", "input"),
    "fills":   (1, 1, "Fills", "userFills, read-only", "backend"),
    "bets":    (2, 1, "Bets", "wallet x outcome", "backend"),
    "score":   (3, 1, "Score", "edge, Brier, shrinkage", "backend"),
    "lock":    (3, 2, "Preregistration", "SHA-256 before test", "focal"),
    "copy":    (2, 2, "Copy test", "walk-forward, costs", "backend"),
    "report":  (1, 2, "Report", "95% CI, nulls kept", "backend"),
}
edges = [("wallets", "fills"), ("fills", "bets"), ("results", "bets"), ("bets", "score"),
         ("score", "lock"), ("lock", "copy"), ("copy", "report")]


def box(k):
    c, r, *_ = nodes[k]
    return CX[c], RY[r]


def port(a, b):
    ax, ay = box(a); bx, by = box(b)
    if ay == by:  # same row
        if bx > ax:
            return (ax + NW, ay + NH / 2), (bx, by + NH / 2)
        return (ax, ay + NH / 2), (bx + NW, by + NH / 2)
    if by > ay:
        return (ax + NW / 2, ay + NH), (bx + NW / 2, by)
    return (ax + NW / 2, ay), (bx + NW / 2, by + NH)


style = {
    "focal": ("#F6E4D8", ACCENT, ""), "backend": ("#FFFFFF", INK, ""),
    "store": ("rgba(26,23,18,0.05)", MUTED, ""), "input": ("rgba(94,88,77,0.10)", MUTED, ""),
}
out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="dg-t dg-d">',
       '<title id="dg-t">How outcome-herd works</title>',
       '<desc id="dg-d">Wallets lead to fills, fills and settled results become bets, bets are scored, the copy rule is locked with a hash, then a blind walk-forward copy test produces the report.</desc>',
       '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
       f'<path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker>'
       '<marker id="arrow-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
       f'<path d="M0,0 L10,5 L0,10 z" fill="{ACCENT}"/></marker></defs>',
       f'<rect width="{W}" height="{H}" fill="{PAPER}"/>']
for a, b in edges:
    (x1, y1), (x2, y2) = port(a, b)
    acc = b == "copy" or a == "lock"
    col, mk = (ACCENT, "arrow-accent") if acc else (MUTED, "arrow")
    out.append(f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{col}" stroke-width="1.5" marker-end="url(#{mk})"/>')
for k, (c, r, name, sub, kind) in nodes.items():
    x, y = CX[c], RY[r]
    fill, stroke, _ = style[kind]
    out.append(f'<rect x="{x}" y="{y}" width="{NW}" height="{NH}" rx="6" fill="{PAPER}"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{NW}" height="{NH}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.25"/>')
    out.append(f'<text x="{x+16}" y="{y+28}" font-family="Source Serif 4, Source Serif Pro, Georgia, serif" font-weight="600" font-size="17" fill="{INK}">{name}</text>')
    out.append(f'<text x="{x+16}" y="{y+48}" font-family="IBM Plex Mono, monospace" font-size="11" fill="{MUTED}">{sub}</text>')
out.append("</svg>")
svg = "\n".join(out)
open("site/assets/pipeline.svg", "w").write(svg)
open("/workspace/outcome-herd-work/pipeline-check.html", "w").write(f"<!doctype html><html><body>{svg}</body></html>")
