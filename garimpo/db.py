"""Banco persistente (SQLite) com histórico de preços, anúncios e fontes.

O esquema guarda qualquer horizonte de tempo (inclusive 20 anos de anúncios e
transações), mas só contém o que foi realmente coletado ou importado.
"""
from __future__ import annotations

import datetime as dt
import sqlite3

from rapidfuzz import fuzz

from .geo import normalizar

SCHEMA = """
CREATE TABLE IF NOT EXISTS fonte (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL, tipo TEXT, site TEXT, telefone TEXT, whatsapp TEXT,
  email TEXT, creci TEXT, bairros TEXT, status TEXT DEFAULT 'ativa', verificado_em TEXT,
  ultima_consulta TEXT, anuncios_encontrados INTEGER DEFAULT 0, oportunidades INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS imovel (            -- um imóvel físico (agrupa anúncios duplicados)
  id INTEGER PRIMARY KEY, endereco_norm TEXT, numero TEXT, bairro_validado TEXT,
  lon REAL, lat REAL, area REAL, quartos INTEGER);
CREATE TABLE IF NOT EXISTS anuncio (
  id INTEGER PRIMARY KEY, imovel_id INTEGER REFERENCES imovel(id), fonte_id INTEGER REFERENCES fonte(id),
  codigo TEXT, url TEXT UNIQUE, modalidade TEXT, origem TEXT,   -- origem: portal|imobiliaria|proprietario|leilao|alienacao
  titulo TEXT, endereco TEXT, bairro_anunciado TEXT, area REAL, quartos INTEGER, preco REAL,
  condominio REAL, iptu REAL, status TEXT DEFAULT 'ativo', primeira_vez TEXT, ultima_vez TEXT);
CREATE TABLE IF NOT EXISTS preco_hist (
  anuncio_id INTEGER REFERENCES anuncio(id), data TEXT, preco REAL, PRIMARY KEY (anuncio_id, data));
CREATE TABLE IF NOT EXISTS transacao (         -- vendas efetivas (ITBI, cartório) quando houver fonte
  id INTEGER PRIMARY KEY, data TEXT, endereco TEXT, bairro TEXT, area REAL, valor REAL, fonte TEXT);
CREATE TABLE IF NOT EXISTS evento (
  id INTEGER PRIMARY KEY, data TEXT, anuncio_id INTEGER, tipo TEXT, detalhe TEXT);
CREATE TABLE IF NOT EXISTS avaliacao_usuario (
  anuncio_id INTEGER, data TEXT, rotulo TEXT);
"""


def conectar(caminho: str = "data/garimpo.sqlite") -> sqlite3.Connection:
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _agora() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _mesmo_imovel(con, a: dict) -> int | None:
    """Agrupa por endereço+número parecido e metragem/quartos compatíveis.
    Sem número de porta não une (evita juntar apartamentos distintos do mesmo prédio)."""
    if not a.get("numero"):
        return None
    end = normalizar(a.get("endereco", ""))
    for r in con.execute("SELECT * FROM imovel WHERE numero=?", (str(a["numero"]),)):
        if fuzz.token_set_ratio(end, r["endereco_norm"]) < 85:
            continue
        if a.get("area") and r["area"] and abs(a["area"] - r["area"]) / r["area"] > 0.08:
            continue
        if a.get("quartos") and r["quartos"] and a["quartos"] != r["quartos"]:
            continue
        return r["id"]
    return None


def registrar(con, a: dict, data: str | None = None) -> dict:
    """Insere/atualiza um anúncio. Retorna eventos gerados (novo, reducao_preco…)."""
    data = data or _agora()
    eventos = []
    row = con.execute("SELECT * FROM anuncio WHERE url=?", (a["url"],)).fetchone()
    if row is None:
        im = _mesmo_imovel(con, a)
        if im is None:
            im = con.execute(
                "INSERT INTO imovel(endereco_norm,numero,bairro_validado,lon,lat,area,quartos) VALUES(?,?,?,?,?,?,?)",
                (normalizar(a.get("endereco", "")), str(a.get("numero") or ""), a.get("bairro_validado"),
                 a.get("lon"), a.get("lat"), a.get("area"), a.get("quartos"))).lastrowid
            eventos.append("novo_imovel")
        else:
            eventos.append("duplicata_agrupada")
        aid = con.execute(
            "INSERT INTO anuncio(imovel_id,codigo,url,modalidade,origem,titulo,endereco,bairro_anunciado,area,quartos,"
            "preco,condominio,iptu,primeira_vez,ultima_vez) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (im, a.get("codigo"), a["url"], a.get("modalidade"), a.get("origem"), a.get("titulo"), a.get("endereco"),
             a.get("bairro_anunciado"), a.get("area"), a.get("quartos"), a["preco"], a.get("condominio"),
             a.get("iptu"), data, data)).lastrowid
    else:
        aid = row["id"]
        if a["preco"] < row["preco"]:
            eventos.append(f"reducao_preco:{row['preco']:.0f}->{a['preco']:.0f}")
        elif a["preco"] > row["preco"]:
            eventos.append(f"aumento_preco:{row['preco']:.0f}->{a['preco']:.0f}")
        con.execute("UPDATE anuncio SET preco=?, ultima_vez=?, status='ativo' WHERE id=?", (a["preco"], data, aid))
    con.execute("INSERT OR REPLACE INTO preco_hist VALUES(?,?,?)", (aid, data, a["preco"]))
    for e in eventos:
        con.execute("INSERT INTO evento(data,anuncio_id,tipo) VALUES(?,?,?)", (data, aid, e))
    con.commit()
    return {"anuncio_id": aid, "eventos": eventos}
