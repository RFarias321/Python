"""Portal Zuk (leilões de bancos e judiciais). Respeita o robots.txt do site:
lê só as listagens públicas e as páginas /imovel/ (proibidos: /edital, /ajax-lote*).
Ritmo humano: uma página a cada 8–20 s e limite de páginas por rodada.
"""
from __future__ import annotations

import html
import random
import re
import time
import urllib.request
import urllib.robotparser

from ..geo import normalizar

BASE = "https://www.portalzuk.com.br"
LISTAGENS = ["/leilao-de-imoveis/c/todos-imoveis/rj/capital/rio-de-janeiro", "/leilao-de-imoveis/u/todos-imoveis/rj"]
UA = "Mozilla/5.0 (GarimpoImobiliario; uso pessoal; contato via repositorio)"


def _robots():
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(_get(BASE + "/robots.txt").splitlines())
    return rp


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def _pausa(a=8, b=20):
    time.sleep(random.uniform(a, b))


def _texto(h: str) -> str:
    h = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))


def _num(s: str | None) -> float | None:
    if not s:
        return None
    return float(s.replace(".", "").replace(",", "."))


def listar(bairros_alvo: list[str], max_listagens: int = 2) -> list[str]:
    """URLs de imóveis no Rio cujos bairros (pelo endereço da URL) estão na lista alvo."""
    rp = _robots()
    alvo = {normalizar(b).replace(" ", "-") for b in bairros_alvo}
    urls: set[str] = set()
    for i, path in enumerate(LISTAGENS[:max_listagens]):
        if not rp.can_fetch(UA, BASE + path):
            continue
        if i:
            _pausa()
        h = _get(BASE + path)
        for m in re.finditer(r'/imovel/rj/rio-de-janeiro/([a-z0-9-]+)/[^"\'\s<]+', h):
            if m.group(1) in alvo:
                urls.add(BASE + m.group(0))
    return sorted(u for u in urls if rp.can_fetch(UA, u))


def detalhar(url: str) -> dict:
    h = _get(url)
    t = _texto(h)
    m = re.search(r"/imovel/rj/rio-de-janeiro/([a-z0-9-]+)/([a-z0-9-]+?)-(\d+)/(\d+-\d+)", url)
    titulo = re.search(r"<title>(.*?)</title>", h, re.S)
    lance = re.search(r"Lance inicial:?\s*Data\s*([\d/]+)\s*às\s*([\dh:]+)\s*\d*\s*R\$\s*([\d.]+,\d{2})", t)
    if not lance:
        lance = re.search(r"valor de R\$\s*([\d.]+,\d{2})", t)
    area = re.search(r"Área (?:privativa|útil|edificada|construída|total)[^:]*:\s*([\d.]+,\d+|\d+)\s*m²", t, re.I)
    tipo_area = re.search(r"(Área (?:privativa|útil|edificada|construída|total))", t, re.I)
    quartos = re.search(r"(\d+)\s*(?:dormitórios|quartos|dorms?)", t, re.I)
    vagas = re.search(r"(\d+)\s*vagas?", t, re.I)
    tipo = re.search(r"Leilão de ([^-|]+?) -", html.unescape(titulo.group(1)) if titulo else "")
    ocup = re.search(r"\b(Desocupado|Ocupado)\b", t)
    tel = sorted(set(re.findall(r'href="tel:([^"]+)"', h)))
    preco = None
    data = None
    if lance:
        if lance.lastindex == 3:
            data, preco = f"{lance.group(1)} {lance.group(2)}", _num(lance.group(3))
        else:
            preco = _num(lance.group(1))
    return {
        "url": url, "fonte": "Portal Zuk", "codigo": m.group(4) if m else None,
        "titulo": html.unescape(titulo.group(1)).strip() if titulo else None,
        "bairro_anunciado": m.group(1).replace("-", " ").title() if m else None,
        "tipo": tipo.group(1).strip() if tipo else None,
        "residencial": bool(tipo and re.search(r"(?i)apartamento|casa|cobertura|sobrado|kitnet|flat|duplex", tipo.group(1))),
        "logradouro": m.group(2).replace("-", " ").title() if m else None,  # do endereço na URL do anúncio
        "numero": int(m.group(3)) if m else None,
        "preco": preco, "data_leilao": data,
        "area": _num(area.group(1)) if area else None, "tipo_area": tipo_area.group(1) if tipo_area else None,
        "quartos": int(quartos.group(1)) if quartos else None, "vagas": int(vagas.group(1)) if vagas else None,
        "ocupacao": ocup.group(1) if ocup else None,
        "contato": {"leiloeiro": "Portal Zuk", "telefone": ", ".join(tel) or None, "link": url},
        "modalidade": "leilao",
    }
