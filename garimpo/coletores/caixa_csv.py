"""Importa a planilha "Lista de imóveis" que a Caixa oferece para download no site
venda-imoveis.caixa.gov.br. O site bloqueia robôs; você baixa o arquivo no navegador
e este módulo lê o CSV (separador ';', codificação latin-1, linhas de cabeçalho extras).
"""
from __future__ import annotations

import csv
import io
import re


def _num(s):
    s = (s or "").strip()
    if not s:
        return None
    s = re.sub(r"[^\d,.-]", "", s)
    return float(s.replace(".", "").replace(",", ".")) if "," in s else float(s or 0)


def ler(conteudo: bytes | str) -> list[dict]:
    texto = conteudo.decode("latin-1") if isinstance(conteudo, bytes) else conteudo
    linhas = texto.splitlines()
    ini = next(i for i, l in enumerate(linhas) if "N° do imóvel" in l or "N° do imovel" in l or l.lower().startswith(" n°"))
    rd = csv.DictReader(io.StringIO("\n".join(linhas[ini:])), delimiter=";")
    out = []
    for r in rd:
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
        if not r.get("Cidade"):
            continue
        desc = r.get("Descrição", "")
        area = re.search(r"([\d.,]+)\s*de área privativa", desc) or re.search(r"([\d.,]+)\s*de área total", desc)
        quartos = re.search(r"(\d+)\s*qto", desc)
        end = r.get("Endereço", "")
        num = re.search(r",\s*N\.?\s*(\d+)", end)
        out.append({
            "fonte": "Caixa (planilha oficial)", "codigo": r.get("N° do imóvel") or r.get(" N° do imóvel"),
            "cidade": r.get("Cidade"), "bairro_anunciado": r.get("Bairro"), "endereco": end,
            "logradouro": end.split(",")[0].strip(), "numero": int(num.group(1)) if num else None,
            "preco": _num(r.get("Preço")), "avaliacao": _num(r.get("Valor de avaliação")),
            "desconto": _num(r.get("Desconto")), "descricao": desc,
            "area": _num(area.group(1)) if area else None, "quartos": int(quartos.group(1)) if quartos else None,
            "modalidade_venda": r.get("Modalidade de venda"), "url": r.get("Link de acesso"),
            "residencial": bool(re.search(r"(?i)apartamento|casa|sobrado", desc)), "modalidade": "leilao",
        })
    return out
