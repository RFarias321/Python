"""Medidas do entorno a partir do ponto do imóvel (Python), usadas na pontuação e nos boletins."""
from __future__ import annotations

import functools
import json
import math
import pathlib
import re

from .geo import _no_anel

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
KX, KY = 111320 * math.cos(math.radians(-22.95)), 110540


def _L(k):
    p = DATA / f"{k}.geojson"
    return json.loads(p.read_text())["features"] if p.exists() else []


def _pts(feats):
    out = []
    for f in feats:
        g = f.get("geometry")
        if not g:
            continue
        c = g["coordinates"]
        if g["type"] == "MultiPoint":
            c = c[0]
        elif g["type"] in ("Polygon", "MultiPolygon"):
            ring = c[0] if g["type"] == "Polygon" else c[0][0]
            c = [sum(x for x, _ in ring) / len(ring), sum(y for _, y in ring) / len(ring)]
        out.append((c[0], c[1]))
    return out


@functools.lru_cache(maxsize=1)
def _camadas():
    lin = []
    for f in _L("vias_principais"):
        g = f["geometry"]
        lin += g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
    inund = []
    for f in _L("inundacao"):
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for p in polys:
            inund.append((f["properties"].get("classe"), p))
    merc = [p for f, p in zip(_L("cnefe_mercados"), _pts(_L("cnefe_mercados")))
            if re.search(r"MERCADO|HORTIFRUTI|SACOLAO", f["properties"].get("dsc_estabelecimento") or "")
            and not re.search(r"GARAGEM|ESTACIONAMENTO|DESATIVAD", f["properties"].get("dsc_estabelecimento") or "")]
    return {"trans": _pts(_L("metro") + _L("trem") + _L("vlt") + _L("brt")), "praca": _pts(_L("pracas")),
            "vias": lin, "inund": inund, "merc": merc}


def _d(a, b):
    return math.hypot((a[0] - b[0]) * KX, (a[1] - b[1]) * KY)


def _dseg(p, a, b):
    px, py, ax, ay, bx, by = p[0] * KX, p[1] * KY, a[0] * KX, a[1] * KY, b[0] * KX, b[1] * KY
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    t = max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / l2)) if l2 else 0
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


def medir(lon: float, lat: float) -> dict:
    c, p = _camadas(), (lon, lat)
    perto = lambda arr: round(min((_d(p, q) for q in arr), default=float("inf")))  # noqa: E731
    via = min((_dseg(p, l[i - 1], l[i]) for l in c["vias"] for i in range(1, len(l)) if abs(l[i][1] - lat) < 0.03), default=None)
    inund = "fora"
    for classe, poly in c["inund"]:
        if abs(poly[0][0][1] - lat) < 0.05 and sum(_no_anel(lon, lat, r) for r in poly) % 2:
            inund = "alta" if classe == "Alta" else "média" if inund == "fora" else inund
    return {"transporte": perto(c["trans"]), "praca": perto(c["praca"]), "mercado": perto(c["merc"]),
            "via": round(via) if via is not None else None, "inundacao": inund}
