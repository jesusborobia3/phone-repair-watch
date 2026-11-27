"""Gráfica de líneas en SVG en línea, sin JavaScript ni dependencias.

Eje Y fijo de 0 a 100 (son porcentajes) para que dos marcas se puedan comparar
a simple vista. Cada punto lleva <title> con la semana y el valor.
"""
from html import escape

W, H = 560, 180
PAD_L, PAD_R, PAD_T, PAD_B = 34, 10, 10, 26
COLORS = ("#15803d", "#1d4ed8", "#b45309")


def _e(x):
    return escape(str(x), quote=True)


def line_chart(lines, title):
    """lines: [(etiqueta, [(semana, valor 0-100)])]. Devuelve HTML (figure con SVG)."""
    weeks = sorted({w for _, pts in lines for w, _ in pts})
    if not weeks:
        return ""
    pw, ph = W - PAD_L - PAD_R, H - PAD_T - PAD_B
    step = pw / (len(weeks) - 1) if len(weeks) > 1 else 0
    xpos = {w: PAD_L + (i * step if len(weeks) > 1 else pw / 2) for i, w in enumerate(weeks)}

    def y(v):
        v = max(0.0, min(100.0, float(v)))
        return PAD_T + ph * (1 - v / 100.0)

    parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{_e(title)}" class="chart">']
    for g in (0, 50, 100):
        parts.append(f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{y(g):.1f}" y2="{y(g):.1f}" class="grid"/>'
                     f'<text x="{PAD_L - 4}" y="{y(g) + 4:.1f}" text-anchor="end">{g}%</text>')
    # como mucho ~8 etiquetas de semana en el eje X
    every = max(1, -(-len(weeks) // 8))
    for i, w in enumerate(weeks):
        if i % every == 0 or i == len(weeks) - 1:
            parts.append(f'<text x="{xpos[w]:.1f}" y="{H - 8}" text-anchor="middle">{_e(w)}</text>')
    legend = []
    for n, (label, pts) in enumerate(lines):
        if not pts:
            continue
        c = COLORS[n % len(COLORS)]
        if len(pts) > 1:
            d = " ".join(f"{xpos[w]:.1f},{y(v):.1f}" for w, v in pts)
            parts.append(f'<polyline fill="none" stroke="{c}" stroke-width="2" points="{d}"/>')
        for w, v in pts:
            parts.append(f'<circle cx="{xpos[w]:.1f}" cy="{y(v):.1f}" r="3" fill="{c}">'
                         f'<title>{_e(label)}, {_e(w)}: {_e(v)}%</title></circle>')
        legend.append(f'<span style="color:{c}">■</span> {_e(label)}')
    parts.append("</svg>")
    note = ("" if len(weeks) > 1 else
            ' <span class="note">Only one week so far; the line starts with the next weekly update.</span>')
    return (f'<figure class="trend"><figcaption>{_e(title)}</figcaption>{"".join(parts)}'
            f'<div class="legend">{" · ".join(legend)}{note}</div></figure>')
