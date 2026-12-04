"""YouTube Data API v3 (oficial). Busca vídeos de imóveis à venda por bairro e extrai
da descrição o que o anunciante publicou (preço, metragem, quartos, contato).
Requer chave de API; nenhuma raspagem de página.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/youtube/v3"


def _get(path, **p):
    # chave local (YOUTUBE_API_KEY) ou cabeçalho que o proxy do ambiente substitui pela chave salva
    h = {"X-Goog-Api-Key": os.environ.get("YOUTUBE_API_KEY", "substituida-pelo-proxy")}
    req = urllib.request.Request(f"{API}/{path}?{urllib.parse.urlencode(p)}", headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def buscar(bairro: str, dias: int = 30, maximo: int = 25) -> list[dict]:
    import datetime as dt
    depois = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = f'"{bairro}" apartamento OR casa OR cobertura à venda Rio de Janeiro'
    ids = [i["id"]["videoId"] for i in _get("search", part="snippet", q=q, type="video", maxResults=maximo,
                                             publishedAfter=depois, regionCode="BR", relevanceLanguage="pt")["items"]]
    if not ids:
        return []
    out = []
    for v in _get("videos", part="snippet", id=",".join(ids))["items"]:
        sn = v["snippet"]
        t = sn["title"] + "\n" + sn["description"]
        preco = re.search(r"R\$\s*([\d.]{5,}(?:,\d{2})?)", t)
        area = re.search(r"(\d{2,4})\s*m(?:²|2)\b", t)
        quartos = re.search(r"(\d)\s*(?:quartos|qtos|dormit)", t, re.I)
        tel = re.findall(r"\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}", t)
        out.append({"fonte": "YouTube", "url": f"https://www.youtube.com/watch?v={v['id']}", "titulo": sn["title"],
                    "canal": sn["channelTitle"], "publicado": sn["publishedAt"], "bairro_anunciado": bairro,
                    "preco": float(preco.group(1).replace(".", "").replace(",", ".")) if preco else None,
                    "area": float(area.group(1)) if area else None, "quartos": int(quartos.group(1)) if quartos else None,
                    "contato": {"canal": sn["channelTitle"], "telefone": ", ".join(sorted(set(tel))) or None},
                    "modalidade": "compra", "pendente": "dados extraídos da descrição; confirmar com o anunciante"})
    return out
