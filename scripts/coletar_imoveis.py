"""Coleta imóveis À VENDA, localiza cada um pelo endereço (IBGE CNEFE) e valida bairro e orçamento.

Fontes: Portal Zuk (leilões de bancos), Prefeitura (imóveis municipais à venda),
planilhas da Caixa baixadas por você em data/caixa/*.csv e, com chave, YouTube.
Saída: data/imoveis.json e o banco data/garimpo.sqlite (histórico de preço).
"""
import datetime as dt
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from garimpo import config  # noqa: E402
from garimpo.coletores import caixa_csv, youtube, zuk  # noqa: E402
from garimpo import analise, entorno  # noqa: E402
from garimpo.db import conectar, registrar  # noqa: E402
from garimpo.geo import bairro_oficial, normalizar  # noqa: E402
from garimpo.geocode import geocodificar  # noqa: E402
from garimpo.regras import Anuncio, avaliar  # noqa: E402

DATA = RAIZ / "data"
log = {"inicio": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "fontes": {}, "erros": []}
imoveis = []

# 1) Portal Zuk (ritmo humano, robots.txt respeitado)
try:
    urls = zuk.listar(config.AUTORIZADOS)
    for i, u in enumerate(urls):
        if i:
            zuk._pausa()
        imoveis.append(zuk.detalhar(u))
    log["fontes"]["Portal Zuk"] = {"consultada": True, "anuncios": len(urls)}
except Exception as e:  # noqa: BLE001
    log["fontes"]["Portal Zuk"] = {"consultada": False, "erro": str(e)[:200]}

# 2) Prefeitura — imóveis municipais à venda (SMDE), já com coordenadas
for f in json.loads((DATA / "alienacao.geojson").read_text())["features"]:
    pr, g = f["properties"], f["geometry"]
    if not g:
        continue
    imoveis.append({"fonte": "Prefeitura do Rio (SMDE)", "codigo": f"SMDE-{pr.get('cod')}", "url": None,
                    "titulo": (pr.get("logradouro") or "").strip(), "bairro_anunciado": pr.get("bairro"),
                    "lon": g["coordinates"][0], "lat": g["coordinates"][1], "preco": None,
                    "area": float(pr["area"]) if pr.get("area") not in (None, "", "0") else None,
                    "tipo": pr.get("destinacao"), "residencial": None, "ocupacao": pr.get("ocupacao"),
                    "contato": {"orgao": "Secretaria Municipal de Desenvolvimento Econômico (SMDE)"},
                    "modalidade": "alienacao"})
log["fontes"]["Prefeitura (SMDE)"] = {"consultada": True}

# 3) Caixa — planilhas baixadas manualmente
n_caixa = 0
for arq in sorted((DATA / "caixa").glob("*.csv")) if (DATA / "caixa").exists() else []:
    for r in caixa_csv.ler(arq.read_bytes()):
        if normalizar(r["cidade"]) == "rio de janeiro":
            imoveis.append(r)
            n_caixa += 1
log["fontes"]["Caixa (planilha)"] = {"consultada": n_caixa > 0, "anuncios": n_caixa,
                                     "obs": None if n_caixa else "coloque a planilha baixada em data/caixa/"}

# 3b) Anúncios trazidos por você (Facebook, Instagram, grupos, imobiliárias) — data/manuais/*.json
#     Cada arquivo: lista de {"fonte": "Facebook", "url", "titulo", "texto", "preco", "area", "quartos",
#     "logradouro", "numero", "bairro_anunciado", "contato": {...}}. Campos ausentes ficam ausentes.
n_man = 0
for arq in sorted((DATA / "manuais").glob("*.json")) if (DATA / "manuais").exists() else []:
    for r in json.loads(arq.read_text()):
        if r.get("texto") and not r.get("preco"):
            r["preco"] = youtube._preco(r["texto"])
        r.setdefault("modalidade", "compra")
        r.setdefault("fonte", "Anúncio trazido por você")
        imoveis.append(r)
        n_man += 1
log["fontes"]["Facebook, Instagram e outros (data/manuais)"] = {"consultada": n_man > 0, "anuncios": n_man}

# 4) YouTube (API oficial) — só com chave configurada
try:
    yt, vistos = [], set()
    todos = [f["properties"]["nome"] for f in json.loads((DATA / "bairros.geojson").read_text())["features"]]
    for b in config.AUTORIZADOS:
        for v in youtube.buscar(b, autorizados=config.AUTORIZADOS, todos_bairros=todos):
            if v["url"] not in vistos:
                vistos.add(v["url"])
                yt.append(v)
    imoveis += yt
    log["fontes"]["YouTube"] = {"consultada": True, "anuncios": len(yt), "videos_examinados": youtube.ESTAT["examinados"],
                                "canais_examinados": len(youtube.ESTAT["canais"]),
                                "canais_com_imovel": len({v["canal"] for v in yt})}
except Exception as e:  # noqa: BLE001
    log["fontes"]["YouTube"] = {"consultada": False, "erro": str(e)[:160]}

# Localização, bairro oficial e regras
con = conectar(str(DATA / "garimpo.sqlite"))
saida = []
agora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
for im in imoveis:
    # o que o texto do anúncio diz (não sobrescreve campos estruturados da fonte)
    lido = analise.ler_texto(" ".join(str(im.get(k) or "") for k in ("texto", "descricao")), im.get("titulo") or "")
    for k, v in lido.items():
        if im.get(k) in (None, [], ""):
            im[k] = v
    if not im.get("area"):
        im["area"] = lido.get("area_privativa") or lido.get("area_util") or lido.get("area_anunciada")
    im.setdefault("descoberto_em", agora)
    if im.get("lon") is None and im.get("logradouro"):
        try:
            g = geocodificar(im["logradouro"], im.get("numero"))
        except Exception as e:  # noqa: BLE001
            g = None
            log["erros"].append(f"geocodificação {im.get('codigo')}: {e}")
        if g:
            im.update(lon=g["lon"], lat=g["lat"], geocod=g)
    im["bairro_validado"] = bairro_oficial(im["lon"], im["lat"]) if im.get("lon") is not None else None
    b = im["bairro_validado"] or im.get("bairro_anunciado") or ""
    im.setdefault("fonte", "Anúncio")
    im["no_alvo"] = normalizar(b) in {normalizar(x) for x in config.AUTORIZADOS}
    if not im["no_alvo"] and im["fonte"] in ("Prefeitura do Rio (SMDE)", "YouTube"):
        continue  # imóveis municipais fora da região de interesse ficam de fora
    if im.get("preco"):
        r = avaliar(Anuncio("compra", im.get("bairro_anunciado") or b, im["preco"], lon=im.get("lon"), lat=im.get("lat"),
                            area_privativa=im.get("area"), quartos=im.get("quartos")))
        im["regras"] = {"aceito": r.aceito, "faixa": r.faixa, "motivos": r.motivos, "pendencias": r.pendencias}
    else:
        im["regras"] = {"aceito": None, "faixa": None, "motivos": ["preço não publicado na fonte"], "pendencias": []}
    if im.get("url") and im.get("preco"):
        ev = registrar(con, {"url": im["url"], "codigo": im.get("codigo"), "modalidade": im.get("modalidade"),
                             "origem": im["fonte"], "titulo": im.get("titulo"), "endereco": im.get("logradouro"),
                             "numero": im.get("numero"), "bairro_anunciado": im.get("bairro_anunciado"),
                             "bairro_validado": im["bairro_validado"], "lon": im.get("lon"), "lat": im.get("lat"),
                             "area": im.get("area"), "quartos": im.get("quartos"), "preco": im["preco"]})
        im["eventos"] = ev["eventos"]
    saida.append(im)

# Inteligência de preços, pontuação, fraude, Pérola Premium e mensagem pronta
merc = analise.mercado(saida)
alertas_arq = DATA / "alertas.json"
alertas = json.loads(alertas_arq.read_text()) if alertas_arq.exists() else {}
novos_alertas = []
for im in saida:
    ent = entorno.medir(im["lon"], im["lat"]) if im.get("lon") is not None else None
    loc = analise.nota_localizacao(ent)
    desc, ref = analise.desconto(im, merc)
    fraude = analise.sinais_fraude(" ".join(str(im.get(k) or "") for k in ("titulo", "texto")), im.get("preco"),
                                   (ref or {}).get("mediana_m2"), im.get("area"), im.get("modalidade") in ("leilao", "alienacao"))
    sc = analise.pontuar(im, loc, desc)
    pend = []
    if ent is None:
        pend.append("endereço não localizado: localização não pontuada")
    if desc is None:
        pend.append("sem comparáveis suficientes para estimar desconto")
    im["entorno"] = ent
    im["analise"] = {**sc, "localizacao": loc, "desconto": round(desc, 3) if desc is not None else None, "ref": ref,
                     "fraude": fraude, "pendencias": pend, "mensagem": analise.mensagem(im)}
    im["perola_premium"] = analise.perola_premium(im, loc, desc, fraude) and (im.get("regras") or {}).get("aceito")
    if im["perola_premium"]:
        chave = im.get("url") or im.get("codigo")
        if alertas.get(chave) != im.get("preco"):  # não repete alerta de anúncio inalterado
            alertas[chave] = im.get("preco")
            novos_alertas.append(analise.alerta_perola(im))
alertas_arq.write_text(json.dumps(alertas, ensure_ascii=False, indent=1))
(DATA / "alertas_novos.txt").write_text("\n\n".join(novos_alertas))
log["mercado"] = merc
log["alertas_perola"] = len(novos_alertas)
log["fim"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
log["total"] = len(saida)
(DATA / "imoveis.json").write_text(json.dumps({"execucao": log, "imoveis": saida}, ensure_ascii=False, indent=1))
print(json.dumps(log, ensure_ascii=False, indent=1))
for im in saida:
    print(im["fonte"], "|", im.get("titulo"), "|", im.get("bairro_validado"), "|", im.get("preco"), "|", im["regras"]["motivos"])
