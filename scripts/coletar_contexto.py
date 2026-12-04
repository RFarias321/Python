"""Baixa as bases de contexto que não estão no servidor da Prefeitura: ISP-RJ e Inside Airbnb."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from garimpo import airbnb, isp, mercado  # noqa: E402
from garimpo.fontes_rio import BBOX  # noqa: E402

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
man_p = DATA / "manifesto.json"
man = json.loads(man_p.read_text())
for chave, desc, fn, fonte in [
    ("cisp", "Áreas de delegacia (CISP) — ISP-RJ", lambda: isp.areas_cisp(BBOX, DATA / "cisp.geojson"), isp.URL_SHP),
    ("cisp_indicadores", "Registros de ocorrência mensais por delegacia desde 2003 — ISP-RJ",
     lambda: isp.indicadores(DATA / "cisp_indicadores.json"), isp.URL_MENSAL),
    ("airbnb", "Anúncios ativos do Airbnb (casa/apto inteiro) — Inside Airbnb",
     lambda: airbnb.baixar(BBOX, DATA / "airbnb.json"), airbnb.PAGINA),
    ("fii", "Imóveis de fundos imobiliários nos bairros-alvo — CVM", lambda: mercado.fii(DATA / "fii.json"), "dados.cvm.gov.br"),
    ("ivgr", "IVG-R: índice de valores de avaliação de imóveis — Banco Central", lambda: mercado.ivgr(DATA / "ivgr.json"), mercado.BCB),
]:
    try:
        r = fn()
        n = len(r.get("features") or r.get("cisp") or r.get("pts") or r.get("imoveis") or r.get("serie") or [])
        man["camadas"][chave] = {"ok": True, "n": n, "fonte": fonte, "descricao": desc}
        print("ok", chave, n)
    except Exception as e:  # noqa: BLE001
        man["camadas"][chave] = {"ok": False, "erro": str(e)[:300], "fonte": fonte, "descricao": desc}
        print("FALHA", chave, e)
man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1))
