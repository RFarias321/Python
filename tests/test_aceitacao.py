"""Testes de aceitação da especificação (seção 30)."""
import json
import pathlib

import pytest

from garimpo import flip
from garimpo.db import conectar, registrar
from garimpo.geo import ponto_no_poligono
from garimpo.regras import Anuncio, avaliar, contato_para_exibir

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"


def ponto_interno(nome):
    f = next(f for f in json.loads((DATA / "bairros.geojson").read_text())["features"]
             if f["properties"]["nome"] == nome)
    g = f["geometry"]
    anel = (g["coordinates"][0] if g["type"] == "Polygon" else g["coordinates"][0][0])
    xs, ys = [p[0] for p in anel], [p[1] for p in anel]
    for i in range(1, 30):
        for j in range(1, 30):
            x = min(xs) + (max(xs) - min(xs)) * i / 30
            y = min(ys) + (max(ys) - min(ys)) * j / 30
            if ponto_no_poligono(x, y, g):
                return x, y
    raise AssertionError(nome)


def test_meier_compra_810k_rejeita():
    r = avaliar(Anuncio("compra", "Méier", 810_000, justificativas=["vista"]))
    assert not r.aceito and r.faixa == "acima"


def test_meier_aluguel_total_4950_rejeita():
    r = avaliar(Anuncio("aluguel", "Méier", 4_000, condominio=700, iptu_mensal=250))
    assert r.custo_mensal_total == 4_950 and not r.aceito


def test_zona_sul_900k_excepcional_exige_justificativa():
    sem = avaliar(Anuncio("compra", "Botafogo", 900_000))
    assert not sem.aceito and sem.faixa == "flex15"
    com = avaliar(Anuncio("compra", "Botafogo", 900_000, justificativas=["terraço", "180 m²"]))
    assert com.aceito and com.faixa == "flex15" and "justificada" in com.motivos[-1]


def test_zona_sul_acima_920k_rejeita_mesmo_justificado():
    assert not avaliar(Anuncio("compra", "Leblon", 930_000, justificativas=["vista"])).aceito


def test_170m2_premium_750k_perola_premium():
    lon, lat = ponto_interno("Flamengo")
    r = avaliar(Anuncio("compra", "Flamengo", 750_000, lon=lon, lat=lat, area_privativa=170, quartos=3,
                        dependencia=True, desconto_mercado=0.25, localizacao_premium=True, verificavel=True))
    assert r.aceito and r.perola_premium and r.bairro_validado == "Flamengo"


def test_perola_premium_nao_dispara_com_dado_desconhecido():
    r = avaliar(Anuncio("compra", "Flamengo", 750_000, area_privativa=170, quartos=4,
                        localizacao_premium=True, verificavel=True))  # desconto desconhecido
    assert r.aceito and not r.perola_premium


def test_engenho_de_dentro_anunciado_como_meier_rejeita():
    lon, lat = ponto_interno("Engenho de Dentro")
    r = avaliar(Anuncio("compra", "Méier", 500_000, lon=lon, lat=lat))
    assert not r.aceito and r.bairro_validado == "Engenho de Dentro"
    assert any("anunciado como Méier" in m for m in r.motivos)


def test_bairro_fora_da_lista_rejeita():
    assert not avaliar(Anuncio("compra", "Tijuca", 500_000)).aceito


def test_duplicata_em_tres_imobiliarias_agrupa(tmp_path):
    con = conectar(str(tmp_path / "t.sqlite"))
    base = dict(endereco="Rua Paissandu", numero="100", area=160, quartos=4, preco=850_000, modalidade="compra")
    ids = []
    for i, end in enumerate(["Rua Paissandu", "R. Paissandu", "rua paissandú"]):
        r = registrar(con, {**base, "endereco": end, "url": f"https://exemplo.test/{i}", "area": 160 + i})
        ids.append(con.execute("SELECT imovel_id FROM anuncio WHERE id=?", (r["anuncio_id"],)).fetchone()[0])
    assert len(set(ids)) == 1
    # mesmo prédio, outro apartamento (metragem bem diferente) não é unido
    r = registrar(con, {**base, "url": "https://exemplo.test/x", "area": 90, "quartos": 2})
    assert r["eventos"] == ["novo_imovel"]


def test_reducao_de_preco_registrada(tmp_path):
    con = conectar(str(tmp_path / "t.sqlite"))
    a = dict(url="https://exemplo.test/a", endereco="Rua X", numero="1", preco=900_000)
    registrar(con, a, "2026-01-01")
    r = registrar(con, {**a, "preco": 820_000}, "2026-02-01")
    assert r["eventos"] == ["reducao_preco:900000->820000"]
    assert [x[0] for x in con.execute("SELECT preco FROM preco_hist ORDER BY data")] == [900_000, 820_000]


def test_contato_ausente_nao_inventa():
    c = contato_para_exibir({"imobiliaria": "Fulano Imóveis"})
    assert c["telefone"] == "não informado no anúncio" and c["imobiliaria"] == "Fulano Imóveis"


def test_flip_lance_maximo_respeita_roi():
    lm = flip.lance_maximo(1_000_000, 100, roi_alvo=0.2, reforma_m2=1500)
    assert flip.simular(lm, 1_000_000, 100, reforma_m2=1500)["roi"] == pytest.approx(0.2, abs=0.01)
