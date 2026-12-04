"""Inside Airbnb (insideairbnb.com): retrato aberto dos anúncios do Airbnb no Rio.
Usado só para estimar renda de temporada perto de um imóvel (modo Investir).
Ocupação estimada pelo modelo do próprio Inside Airbnb: avaliações/mês ÷ 50% de taxa
de avaliação × 3 noites por estadia, limitada a 70%.
"""
from __future__ import annotations

import csv
import io
import json
import re
import urllib.request

PAGINA = "https://insideairbnb.com/get-the-data/"
UA = {"User-Agent": "Mozilla/5.0 (GarimpoImobiliario; dados abertos)"}


def _get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180) as r:
        return r.read()


def baixar(bbox, destino) -> dict:
    h = _get(PAGINA).decode("utf-8", "ignore")
    urls = sorted(set(re.findall(r"https://data\.insideairbnb\.com/brazil/rj/rio-de-janeiro/(\d{4}-\d{2}-\d{2})/visualisations/listings\.csv", h)))
    data = urls[-1]
    texto = _get(f"https://data.insideairbnb.com/brazil/rj/rio-de-janeiro/{data}/visualisations/listings.csv").decode("utf-8")
    pts = []
    for r in csv.DictReader(io.StringIO(texto)):
        try:
            lon, lat, preco = float(r["longitude"]), float(r["latitude"]), float(r["price"] or 0)
        except ValueError:
            continue
        if r["room_type"] != "Entire home/apt" or not preco or not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
            continue
        rpm = float(r["reviews_per_month"] or 0)
        if not int(r.get("number_of_reviews_ltm") or 0):
            continue  # sem atividade nos últimos 12 meses
        occ = min(0.70, rpm / 0.5 * 3 / 30)
        pts.append([round(lon, 5), round(lat, 5), round(preco), round(occ, 3)])
    out = {"data": data, "fonte": f"https://data.insideairbnb.com/brazil/rj/rio-de-janeiro/{data}/visualisations/listings.csv",
           "campos": ["lon", "lat", "diaria", "ocupacao"], "pts": pts}
    destino.write_text(json.dumps(out, separators=(",", ":")))
    return out
