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

from ..geo import normalizar

API = "https://www.googleapis.com/youtube/v3"


def _get(path, **p):
    # chave local (YOUTUBE_API_KEY) ou cabeçalho que o proxy do ambiente substitui pela chave salva
    h = {"X-Goog-Api-Key": os.environ.get("YOUTUBE_API_KEY", "substituida-pelo-proxy")}
    req = urllib.request.Request(f"{API}/{path}?{urllib.parse.urlencode(p)}", headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


VENDA = re.compile(r"\b(a|à) venda\b|\bvend[eo]\b|\bvendo\b|\bvenda\b", re.I)
ENDERECO = re.compile(r"\b((?:Rua|R\.|Avenida|Av\.|Praia|Travessa|Tv\.|Largo|Praça|Ladeira|Estrada)\s+[A-ZÀ-Ú][\wÀ-ú.' ]{2,40}?)\s*,?\s*(?:n[ºo°]\.?\s*)?(\d{1,5})\b")


OUTRAS_CIDADES = re.compile(r"\b(marica|niteroi|curitiba|manaus|sao paulo|petropolis|teresopolis|cabo frio|iguaba|rio das ostras|"
                            r"buzios|araruama|saquarema|angra|parati|paraty|nova iguacu|duque de caxias|sao goncalo|macae|"
                            r"florianopolis|belo horizonte|salvador|fortaleza|recife|brasilia|santos|campinas)\b")
ALUGUEL = re.compile(r"alug|locacao|temporada", re.I)


def _ocorre(nome: str, texto_norm: str) -> bool:
    return re.search(rf"\b{re.escape(normalizar(nome))}\b", texto_norm) is not None


def triagem(titulo: str, descricao: str, autorizados, todos_bairros) -> dict | None:
    """Decide se o vídeo é anúncio de venda num bairro autorizado. Não adivinha:
    - precisa falar em venda;
    - o bairro autorizado tem de aparecer no título ou na descrição;
    - se o TÍTULO cita outro bairro do Rio (ex.: Tijuca, Cachambi) e nenhum autorizado, descarta."""
    t, d = normalizar(titulo), normalizar(descricao)
    if not VENDA.search(titulo + " " + descricao):
        return None
    if OUTRAS_CIDADES.search(t):
        return None
    if ALUGUEL.search(t) and "venda" not in t and "vend" not in t:
        return None
    no_titulo = [b for b in todos_bairros if _ocorre(b, t)]
    aut_tit = [b for b in no_titulo if b in autorizados]
    if any(b not in autorizados for b in no_titulo):
        return None  # título cita bairro fora da lista (ex.: "Barra da Tijuca ... Nova Ipanema")
    aut = aut_tit or [b for b in autorizados if _ocorre(b, d)]
    if not aut:
        return None
    m = ENDERECO.search(titulo + "\n" + descricao)
    return {"bairro": max(aut, key=len), "logradouro": m.group(1).strip() if m else None, "numero": int(m.group(2)) if m else None}


def _preco(t: str):
    v = _preco_bruto(t)
    return v if v and 50_000 <= v <= 100_000_000 else None  # fora disso é aluguel, sinal ou erro de digitação


def _preco_bruto(t: str):
    m = re.search(r"R\$\s*(\d{1,3}(?:[.,]\d{1,3})?)\s*(mil|milh[ãa]o|milh[õo]es|mi)\b", t, re.I)
    if m:
        v = float(m.group(1).replace(".", "").replace(",", ".")) if m.group(2).lower() == "mil" else float(m.group(1).replace(",", "."))
        return v * (1e3 if m.group(2).lower() == "mil" else 1e6)
    m = re.search(r"R\$\s*(\d{1,3}(?:[.,]\d{3})+)(?:,\d{2})?(?!\d)", t)
    return float(re.sub(r"[.,]", "", m.group(1))) if m else None


ESTAT = {"examinados": 0, "canais": set()}


def buscar(bairro: str, dias: int = 90, paginas: int = 2, autorizados=None, todos_bairros=None) -> list[dict]:
    """Até 50 vídeos por página da API (cota: 100 unidades por página de busca)."""
    import datetime as dt
    depois = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = f'"{bairro}" apartamento OR casa OR cobertura à venda Rio de Janeiro'
    ids, token = [], None
    for _ in range(paginas):
        extra = {"pageToken": token} if token else {}
        r = _get("search", part="snippet", q=q, type="video", maxResults=50, publishedAfter=depois,
                 regionCode="BR", relevanceLanguage="pt", **extra)
        ids += [i["id"]["videoId"] for i in r["items"]]
        token = r.get("nextPageToken")
        if not token:
            break
    if not ids:
        return []
    itens = []
    for k in range(0, len(ids), 50):
        itens += _get("videos", part="snippet", id=",".join(ids[k:k + 50]))["items"]
    ESTAT["examinados"] += len(itens)
    ESTAT["canais"].update(v["snippet"]["channelTitle"] for v in itens)
    out = []
    for v in itens:
        sn = v["snippet"]
        t = sn["title"] + "\n" + sn["description"]
        tri = triagem(sn["title"], sn["description"], autorizados or [bairro], todos_bairros or [bairro])
        if not tri:
            continue
        area = re.search(r"(\d{2,4})\s*m(?:²|2)\b", t)
        quartos = re.search(r"(\d)\s*(?:quartos|qtos|dormit)", t, re.I)
        tel = re.findall(r"\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}", t)
        out.append({"fonte": "YouTube", "url": f"https://www.youtube.com/watch?v={v['id']}", "titulo": sn["title"],
                    "canal": sn["channelTitle"], "publicado": sn["publishedAt"], "bairro_anunciado": tri["bairro"],
                    "logradouro": tri["logradouro"], "numero": tri["numero"], "preco": _preco(t),
                    "area": float(area.group(1)) if area else None, "quartos": int(quartos.group(1)) if quartos else None,
                    "contato": {"canal": sn["channelTitle"], "telefone": ", ".join(sorted(set(tel))) or None},
                    "modalidade": "compra", "texto": t[:3000], "pendente": "dados extraídos da descrição; confirmar com o anunciante"})
    return out
