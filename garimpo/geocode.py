"""Geocodificação de endereços do Rio pelo CNEFE 2022 (IBGE), servido pela Prefeitura.

O CNEFE traz cada endereço do Censo com coordenadas. Busca por logradouro + número;
se o número exato não existir, usa o número mais próximo na mesma via e avisa.
"""
from __future__ import annotations

import re

from .fontes_rio import BASE, CNEFE, _get
from .geo import normalizar

TIPOS = r"^(rua|r\.?|avenida|av\.?|travessa|tv\.?|praca|pca\.?|estrada|estr\.?|ladeira|alameda|largo|beco|vila)\s+"


def _nucleo(logradouro: str) -> str:
    n = normalizar(logradouro)
    n = re.sub(TIPOS, "", n)
    n = re.sub(r"\b(de|da|do|das|dos|e)\b", " ", n)
    return " ".join(n.split())


def geocodificar(logradouro: str, numero: int | None) -> dict | None:
    nucleo = _nucleo(logradouro)
    if not nucleo:
        return None
    termos = [t for t in nucleo.split() if len(t) > 2][:3] or nucleo.split()[:1]
    onde = " AND ".join(f"UPPER(nom_completo_logr) LIKE '%{t.upper()}%'" for t in termos)
    onde += " AND cod_municipio=3304557"
    if numero:
        onde += f" AND num_endereco BETWEEN {max(0, numero - 40)} AND {numero + 40}"
    d = _get(f"{BASE}/{CNEFE}/query", {
        "where": onde, "outFields": "nom_completo_logr,num_endereco,dsc_localidade,cep,latitude,longitude",
        "returnGeometry": "false", "resultRecordCount": 200, "f": "json"})
    cands = [f["attributes"] for f in d.get("features", []) if f["attributes"].get("latitude")]
    if not cands:
        return None
    cands.sort(key=lambda a: (abs((a["num_endereco"] or 0) - (numero or 0)), a["nom_completo_logr"]))
    a = cands[0]
    return {"lon": float(a["longitude"]), "lat": float(a["latitude"]), "logradouro": a["nom_completo_logr"],
            "numero": a["num_endereco"], "cep": a.get("cep"), "localidade": a.get("dsc_localidade"),
            "exato": bool(numero) and a["num_endereco"] == numero, "fonte": "IBGE CNEFE 2022"}
