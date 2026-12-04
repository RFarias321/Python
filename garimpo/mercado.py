"""Sinais de mercado e avaliação (não são preço de um imóvel específico).

- CVM: imóveis de fundos imobiliários (FII) no Rio — endereço, área, vacância; compras e vendas recentes.
- Banco Central: IVG-R (SGS 21340), índice nacional feito com valores de AVALIAÇÃO de imóveis
  dados em garantia de financiamento (base mar/2001 = 100).
"""
from __future__ import annotations

import csv
import re
import time
import datetime as dt
import io
import json
import urllib.request
import zipfile

from . import config
from .geo import normalizar

CVM = "https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/inf_trimestral_fii_{ano}.zip"
BCB = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.21340/dados?formato=json"
UA = {"User-Agent": "GarimpoImobiliario/0.1 (dados abertos)"}


def _get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return r.read()


def _bairro(endereco: str) -> str | None:
    """Pré-filtro por texto, com palavra inteira ("Leme" não casa com "Sem Complemento")."""
    e = normalizar(endereco)
    for b in sorted(config.AUTORIZADOS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(normalizar(b))}\b", e):
            return b
    return None


def _log_num(endereco: str):
    """'Rua X, nº 387, Ipanema...' -> ('Rua X', 387). Só o primeiro endereço quando há dois."""
    m = re.match(r"\s*([^,\d]+?)\s*,?\s*(?:n[ºo°]\.?\s*)?(\d+)", endereco)
    return (m.group(1).strip(" -"), int(m.group(2))) if m else (None, None)


def localizar(item: dict, geocodificar, bairro_oficial) -> dict:
    log, num = _log_num(item["endereco"])
    g = geocodificar(log, num) if log else None
    if g:
        item.update(lon=g["lon"], lat=g["lat"], geo_exato=g["exato"], bairro=bairro_oficial(g["lon"], g["lat"]))
    else:
        item["bairro"] = None
    return item


def fii(destino, ano: int | None = None) -> dict:
    ano = ano or dt.date.today().year
    z = zipfile.ZipFile(io.BytesIO(_get(CVM.format(ano=ano))))
    ler = lambda n: list(csv.DictReader(io.StringIO(z.read(n.format(ano=ano)).decode("latin1")), delimiter=";"))  # noqa: E731
    out = {"ano": ano, "fonte": CVM.format(ano=ano), "imoveis": [], "aquisicoes": [], "alienacoes": []}
    vistos = set()
    for r in sorted(ler("inf_trimestral_fii_imovel_{ano}.csv"), key=lambda r: r["Data_Referencia"], reverse=True):
        if "rio de janeiro" not in normalizar(r["Endereco"]):
            continue
        b = _bairro(r["Endereco"])
        chave = (r["CNPJ_Fundo_Classe"], r["Nome_Imovel"])
        if not b or chave in vistos:
            continue
        vistos.add(chave)
        out["imoveis"].append({"bairro": b, "nome": r["Nome_Imovel"], "endereco": r["Endereco"], "area": r["Area"],
                               "vacancia": r["Percentual_Vacancia"], "classe": r["Classe"], "ref": r["Data_Referencia"],
                               "cnpj": r["CNPJ_Fundo_Classe"]})
    for nome, chave in [("inf_trimestral_fii_aquisicao_imovel_{ano}.csv", "aquisicoes"),
                        ("inf_trimestral_fii_alienacao_imovel_{ano}.csv", "alienacoes")]:
        for r in ler(nome):
            if "rio de janeiro" in normalizar(r["Endereco"]) and _bairro(r["Endereco"]):
                out[chave].append({"bairro": _bairro(r["Endereco"]), "nome": r["Nome_Imovel"], "endereco": r["Endereco"],
                                   "area": r["Area"], "ref": r["Data_Referencia"], "cnpj": r["CNPJ_Fundo_Classe"]})
    # bairro final pelo limite oficial, a partir do endereço geocodificado (CNEFE)
    from .geo import bairro_oficial
    from .geocode import geocodificar
    cache: dict = {}
    for chave in ("imoveis", "aquisicoes", "alienacoes"):
        for it in out[chave]:
            if it["endereco"] not in cache:
                cache[it["endereco"]] = localizar(dict(it), geocodificar, bairro_oficial)
                time.sleep(0.5)
            it.update({k: cache[it["endereco"]].get(k) for k in ("lon", "lat", "geo_exato", "bairro")})
        out[chave] = [it for it in out[chave] if it["bairro"] in config.AUTORIZADOS]
    destino.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    return out


def ivgr(destino) -> dict:
    serie = json.loads(_get(BCB))
    out = {"fonte": BCB, "descricao": "IVG-R (Banco Central), mediana de avaliações bancárias, Brasil, mar/2001=100",
           "serie": [[s["data"][3:], float(s["valor"])] for s in serie]}
    destino.write_text(json.dumps(out, separators=(",", ":")))
    return out
