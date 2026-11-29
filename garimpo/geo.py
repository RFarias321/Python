"""Geometria simples sem dependências: distância, ponto-em-polígono, bairro oficial."""
from __future__ import annotations

import json
import math
import pathlib
import unicodedata
from functools import lru_cache

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"


def normalizar(txt: str) -> str:
    t = unicodedata.normalize("NFKD", txt or "").encode("ascii", "ignore").decode()
    return " ".join(t.lower().split())


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _no_anel(lon: float, lat: float, anel: list) -> bool:
    dentro = False
    j = len(anel) - 1
    for i in range(len(anel)):
        xi, yi = anel[i][0], anel[i][1]
        xj, yj = anel[j][0], anel[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def ponto_no_poligono(lon: float, lat: float, geom: dict) -> bool:
    # Regra par-ímpar sobre todos os anéis: o GeoJSON exportado pelo ArcGIS às vezes
    # entrega buracos como polígonos separados, e a paridade trata os dois casos.
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    dentro = False
    for poly in polys:
        for anel in poly:
            if _no_anel(lon, lat, anel):
                dentro = not dentro
    return dentro


@lru_cache(maxsize=1)
def _bairros() -> list:
    return json.loads((DATA / "bairros.geojson").read_text())["features"]


def bairro_oficial(lon: float, lat: float) -> str | None:
    """Bairro pelo limite oficial (Censo 2022/IPP). None se fora do município."""
    for f in _bairros():
        if ponto_no_poligono(lon, lat, f["geometry"]):
            return f["properties"]["nome"]
    return None
