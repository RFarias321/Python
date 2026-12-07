"""Cadastro de imobiliárias e corretores a partir do CNPJ aberto da Receita Federal.

Filtra estabelecimentos do município do Rio (código RFB 6001) com CNAE principal ou secundário de
corretagem/administração de imóveis e bairro nas regiões autorizadas. Guarda situação cadastral
(ativa, baixada...) e data de abertura, para acompanhar quem abre e quem fecha a cada mês.
Contatos vêm do cadastro público da Receita e precisam ser confirmados no site do anunciante.
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import re
import urllib.request
import zipfile

from . import config
from .geo import normalizar

DAV = "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/"
UA = {"User-Agent": "GarimpoImobiliario/0.1 (dados abertos)"}
CNAES = {"6821801": "corretagem na compra e venda", "6821802": "corretagem no aluguel",
         "6822600": "gestão e administração de imóveis", "6810201": "compra e venda de imóveis próprios"}
MUNICIPIO_RIO = "6001"
SITUACAO = {"01": "nula", "02": "ativa", "03": "suspensa", "04": "inapta", "08": "baixada"}
COLS = ["cnpj_basico", "cnpj_ordem", "cnpj_dv", "matriz_filial", "nome_fantasia", "situacao", "data_situacao", "motivo",
        "cidade_exterior", "pais", "inicio", "cnae", "cnae_sec", "tipo_logr", "logradouro", "numero", "complemento",
        "bairro", "cep", "uf", "municipio", "ddd1", "tel1", "ddd2", "tel2", "ddd_fax", "fax", "email", "sit_esp", "data_sit_esp"]
PROVEDORES = {"gmail.com", "hotmail.com", "yahoo.com.br", "yahoo.com", "outlook.com", "live.com", "bol.com.br",
              "uol.com.br", "terra.com.br", "ig.com.br", "globo.com", "icloud.com", "msn.com", "oi.com.br", "r7.com"}

# bairros como a Receita grava (sem acento, abreviações comuns)
ALIAS = {"jardim botanico": "Jardim Botânico", "jd botanico": "Jardim Botânico", "j botanico": "Jardim Botânico",
         "gloria": "Glória", "humaita": "Humaitá", "gavea": "Gávea", "meier": "Méier", "lagoa": "Lagoa"}


def bairro_alvo(b: str) -> str | None:
    n = normalizar(b)
    n = re.sub(r"\s+", " ", n).strip()
    for k, v in ALIAS.items():
        if n == k:
            return v
    for a in config.AUTORIZADOS:
        if n == normalizar(a):
            return a
    return None


def _req(url, metodo="GET", **h):
    return urllib.request.Request(url, method=metodo, headers={**UA, **h})


def ultimo_mes() -> str:
    t = urllib.request.urlopen(_req(DAV, "PROPFIND", Depth="1"), timeout=60).read().decode()
    return sorted(set(re.findall(r"/(\d{4}-\d{2})/", t)))[-1]


def _baixar(url: str, destino: pathlib.Path):
    """Download grande e retomável (o servidor da Receita derruba conexões longas)."""
    import subprocess
    import time
    for tentativa in range(30):
        r = subprocess.run(["curl", "-sSL", "--fail", "-C", "-", "--speed-limit", "1000", "--speed-time", "60", "-A", UA["User-Agent"],
                            "-o", str(destino), url], capture_output=True, text=True)
        if r.returncode == 0:
            try:
                zipfile.ZipFile(destino).testzip
                zipfile.ZipFile(destino).namelist()
                return
            except zipfile.BadZipFile:
                pass
        if "416" in r.stderr:  # já completo
            return
        time.sleep(min(60, 5 * (tentativa + 1)))
    raise RuntimeError(f"download não completou: {url}")


def _linhas(zpath: pathlib.Path):
    with zipfile.ZipFile(zpath) as z:
        with z.open(z.namelist()[0]) as f:
            yield from csv.reader(io.TextIOWrapper(f, encoding="latin1", newline=""), delimiter=";")


def coletar(destino: pathlib.Path, mes: str | None = None, log=print) -> dict:
    mes = mes or ultimo_mes()
    achados: dict[str, dict] = {}
    cache = pathlib.Path.home() / ".cache" / "garimpo" / "cnpj" / mes
    cache.mkdir(parents=True, exist_ok=True)
    if True:
        for i in range(10):
            zp = cache / f"Estabelecimentos{i}.zip"
            _baixar(f"{DAV}{mes}/Estabelecimentos{i}.zip", zp)
            n = 0
            for row in _linhas(zp):
                if len(row) < 28 or row[20] != MUNICIPIO_RIO:
                    continue
                cnaes = {row[11], *row[12].split(",")}
                if not cnaes & CNAES.keys():
                    continue
                b = bairro_alvo(row[17])
                if not b:
                    continue
                r = dict(zip(COLS, row))
                cnpj = r["cnpj_basico"] + r["cnpj_ordem"] + r["cnpj_dv"]
                email = r["email"].strip().lower() or None
                dom = email.split("@")[-1] if email and "@" in email else None
                achados[cnpj] = {
                    "cnpj": cnpj, "nome_fantasia": r["nome_fantasia"].strip() or None, "bairro": b,
                    "situacao": SITUACAO.get(r["situacao"], r["situacao"]), "data_situacao": r["data_situacao"],
                    "inicio": r["inicio"], "cnae_principal": r["cnae"],
                    "atividades": sorted(CNAES[c] for c in cnaes & CNAES.keys()),
                    "endereco": " ".join(x for x in (r["tipo_logr"], r["logradouro"].strip(), r["numero"].strip()) if x).title(),
                    "complemento": r["complemento"].strip() or None, "cep": r["cep"],
                    "telefones": [f"({d}) {t}" for d, t in ((r["ddd1"], r["tel1"]), (r["ddd2"], r["tel2"])) if t.strip()],
                    "email": email, "site_provavel": f"https://{dom}" if dom and dom not in PROVEDORES else None,
                }
                n += 1
            log(f"Estabelecimentos{i}: {n} no alvo (total {len(achados)})")
            zp.unlink()
        # razão social e porte (arquivo Empresas), só para os CNPJs achados
        basicos = {c[:8] for c in achados}
        razao = {}
        for i in range(10):
            zp = cache / f"Empresas{i}.zip"
            _baixar(f"{DAV}{mes}/Empresas{i}.zip", zp)
            for row in _linhas(zp):
                if row and row[0] in basicos:
                    razao[row[0]] = {"razao_social": row[1].strip(), "porte": {"01": "micro", "03": "pequena", "05": "demais"}.get(row[5], row[5]),
                                     "capital": row[4]}
            log(f"Empresas{i}: {len(razao)} razões sociais")
            zp.unlink()
    for c, v in achados.items():
        v.update(razao.get(c[:8], {}))
        # MEI/empresário individual costuma ter o nome da pessoa: marcar como corretor autônomo
        v["tipo"] = "corretor autônomo" if v.get("porte") == "micro" and re.search(r"\d{11}$", v.get("razao_social") or "") else "empresa"
    out = {"mes_base": mes, "fonte": DAV + mes, "cnaes": CNAES, "registros": sorted(achados.values(), key=lambda x: (x["bairro"], x["cnpj"]))}
    destino.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    return out


def comparar(anterior: dict, atual: dict) -> dict:
    """Quem abriu, fechou ou mudou de situação entre dois meses."""
    a = {r["cnpj"]: r for r in anterior["registros"]}
    b = {r["cnpj"]: r for r in atual["registros"]}
    return {"novas": [b[c] for c in b.keys() - a.keys()],
            "sumiram": [a[c] for c in a.keys() - b.keys()],
            "mudaram_situacao": [{"cnpj": c, "de": a[c]["situacao"], "para": b[c]["situacao"], "nome": b[c].get("nome_fantasia") or b[c].get("razao_social")}
                                 for c in a.keys() & b.keys() if a[c]["situacao"] != b[c]["situacao"]]}
