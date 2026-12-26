"""Kleine hulpjes om grafieken op de server te tekenen (SVG-paden)."""
from __future__ import annotations

import math

# Kleur per potje, in vaste volgorde; de pastel ernaast is het vakje in de lade.
POT_COLORS = [("--viz-1", "--p-mon"), ("--viz-2", "--p-tue"), ("--viz-3", "--p-fri"), ("--viz-4", "--p-thu"),
              ("--viz-5", "--p-sat"), ("--viz-6", "--p-sun"), ("--viz-7", "--p-wed")]


def pot_color(i: int) -> dict:
    viz, tint = POT_COLORS[i % len(POT_COLORS)]
    return {"viz": viz, "tint": tint}


def donut(values: list[int], r: float = 78, t: float = 20, c: float = 90) -> list[str]:
    """Ringsegmenten voor positieve waarden; geeft per waarde een pad (leeg bij 0)."""
    total = sum(v for v in values if v > 0)
    out = []
    a = -math.pi / 2
    for v in values:
        if v <= 0 or not total:
            out.append("")
            continue
        frac = v / total
        a2 = a + frac * 2 * math.pi - (1e-4 if frac >= 1 else 0)
        big = 1 if a2 - a > math.pi else 0

        def pt(rad: float, ang: float) -> str:
            return f"{c + rad * math.cos(ang):.2f} {c + rad * math.sin(ang):.2f}"
        out.append(f"M{pt(r, a)} A{r} {r} 0 {big} 1 {pt(r, a2)} L{pt(r - t, a2)} "
                   f"A{r - t} {r - t} 0 {big} 0 {pt(r - t, a)} Z")
        a = a2
    return out
