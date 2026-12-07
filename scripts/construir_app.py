"""Gera app/dados.json (compacto) a partir de data/*.geojson para o app de swipe."""
import json
import math
import re
import statistics
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from garimpo import config  # noqa: E402
from garimpo.fontes_rio import BBOX  # noqa: E402

DATA, APP = RAIZ / "data", RAIZ / "app"


def L(k):
    return json.loads((DATA / f"{k}.geojson").read_text())["features"]


ZONAS = []  # caixas dos bairros autorizados com folga (~1,5 km), preenchidas em main()


def na_zona(c):
    return any(z[0] <= c[0] <= z[2] and z[1] <= c[1] <= z[3] for z in ZONAS)


def dentro_bbox(lon, lat, folga=0.0):
    return BBOX[0] - folga <= lon <= BBOX[2] + folga and BBOX[1] - folga <= lat <= BBOX[3] + folga


def r5(c):
    return [round(c[0], 5), round(c[1], 5)]


def dp(pts, tol):
    """Douglas-Peucker simples (graus)."""
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1e-12
    dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / n
        if d > dmax:
            dmax, idx = d, i
    if dmax > tol:
        return dp(pts[: idx + 1], tol)[:-1] + dp(pts[idx:], tol)
    return [pts[0], pts[-1]]


def aneis(geom, tol):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    out = []
    for p in polys:
        for a in p:
            # anel fechado: divide no vértice mais distante do primeiro antes do Douglas-Peucker
            k = max(range(len(a)), key=lambda i: (a[i][0] - a[0][0]) ** 2 + (a[i][1] - a[0][1]) ** 2)
            s = [r5(c) for c in (dp(a[: k + 1], tol)[:-1] + dp(a[k:], tol))] if tol else [r5(c) for c in a]
            if len(s) >= 4:
                out.append(s)
    return out


def linhas(geom, tol):
    ls = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
    return [[r5(c) for c in dp(l, tol)] for l in ls if l]


def area_km2(rings):
    """Área esférica aproximada (anel externo menos buracos por paridade não tratada → usa soma assinada)."""
    tot = 0
    for ring in rings:
        s = 0
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            s += math.radians(x2 - x1) * (2 + math.sin(math.radians(y1)) + math.sin(math.radians(y2)))
        tot += s * 6371.0 ** 2 / 2
    return abs(tot)


def ponto(f):
    g = f["geometry"]
    if not g:
        return None
    c = g["coordinates"]
    if g["type"] == "MultiPoint":
        c = c[0]
    return r5(c)


def pontos(k, nome_campo, extra=None):
    out = []
    for f in L(k):
        p = ponto(f)
        if p and dentro_bbox(*p, 0.01):
            pr = f["properties"]
            item = {"c": p, "n": (pr.get(nome_campo) or "").strip()}
            if extra:
                item.update({k2: pr.get(k2) for k2 in extra})
            out.append(item)
    return out


RESTAURANTE = re.compile(r"^(BAR|BARZINHO|BOTEQUIM|BOTECO|RESTAURANTE|PIZZARIA|CAFE|CAFETERIA|LANCHONETE|CHURRASCARIA|PADARIA|CONFEITARIA|SORVETERIA|HAMBURGUERIA|CANTINA|BISTRO|QUIOSQUE)\b")
FORA_RESTAURANTE = re.compile(r"DESATIVAD|FECHAD|ANTIG|FUNDOS|DEPOSITO|ESCRITORIO")
BOMBEIRO = re.compile(r"CORPO DE BOMBEIRO|GRUPAMENTO|\bGBM\b|QUARTEL|BOMBEIROS MILITAR|CBMERJ")
FORA_BOMBEIRO = re.compile(r"LOJA|HIDRA|ESCOLA|FUNDOS|ESTACIONAMENTO|DIRETORIA|SECAO|INATIVOS|CHEFIA|FUNDO ESPECIAL|DDP|CHAVEIRO|CASA DO")
POLICIA = re.compile(r"DELEGACIA|BATALHAO|\bDP\b|\bUPP\b|POLICIA|\bPM\b|DPO|COMPANHIA")
FORA_POLICIA = re.compile(r"DESATIVAD|HOSPITAL|JUDICIARIA|\bBAR\b|ESCOLA|ESTACIONAMENTO|RECEITA|ASSOCIACAO|STAND|EXERCITO")


def cnefe(k, ok=None, fora=None):
    out = []
    for f in L(k):
        n = (f["properties"].get("dsc_estabelecimento") or "").strip().upper()
        p = ponto(f)
        if not p or not na_zona(p) or (ok and not ok.search(n)) or (fora and fora.search(n)):
            continue
        out.append({"c": p, "n": n.title()})
    return out


def grade_airbnb(passo=0.003):
    """Agrega o Inside Airbnb em células de ~300 m: [lon, lat, anúncios, diária mediana, ocupação média]."""
    pts = json.loads((DATA / "airbnb.json").read_text())["pts"]
    cel = {}
    for lon, lat, diaria, oc in pts:
        cel.setdefault((round(lon / passo), round(lat / passo)), []).append((diaria, oc))
    out = []
    for (i, j), v in cel.items():
        ds = [d for d, _ in v if d]
        out.append([round(i * passo, 4), round(j * passo, 4), len(v), round(statistics.median(ds)) if ds else None,
                    round(sum(o for _, o in v) / len(v), 3)])
    return out


def imoveis():
    arq = DATA / "imoveis.json"
    if not arq.exists():
        return [], {}
    d = json.loads(arq.read_text())
    out, vistos = [], set()
    for i in d["imoveis"]:
        if i.get("lon") is None and not i.get("no_alvo"):
            continue
        chave = (i.get("titulo"), i.get("preco"), i.get("area"))
        if i["fonte"] == "YouTube" and chave in vistos:
            continue  # mesmo anúncio repostado em outro vídeo
        vistos.add(chave)
        out.append({k: i.get(k) for k in ("codigo", "fonte", "modalidade", "tipo", "residencial", "titulo", "logradouro", "numero",
                                           "bairro_anunciado", "bairro_validado", "no_alvo", "preco", "area", "quartos", "vagas",
                                           "data_leilao", "ocupacao", "url", "contato", "regras", "eventos", "avaliacao", "desconto",
                                           "canal", "publicado", "dependencia", "suites", "banheiros", "condominio", "iptu",
                                           "especiais", "sinais", "conservacao", "perola_premium", "descoberto_em", "area_terreno")}
                   | {"analise": {k: (i.get("analise") or {}).get(k) for k in ("nota", "confianca", "classe", "pendente_verificacao",
                                                                               "partes", "desconto", "ref", "fraude", "pendencias", "mensagem")}}
                   | {"c": r5([i["lon"], i["lat"]]) if i.get("lon") is not None else None,
                      "geo_exato": (i.get("geocod") or {}).get("exato")})
    return out, d.get("execucao", {})


def main():
    ids = {f["properties"]["nome"]: f["properties"]["ids"] for f in L("ids_bairro")}
    verde = {f["properties"]["nome"]: f["properties"] for f in L("verde_bairro")}
    bairros = []
    for f in L("bairros"):
        pr = f["properties"]
        rings_full = aneis(f["geometry"], 0)
        if not any(dentro_bbox(*c, 0.005) for r in rings_full for c in r[::10]):
            continue
        a = area_km2(rings_full)
        v = verde.get(pr["nome"], {})
        bairros.append({
            "nome": pr["nome"],
            "aut": pr["nome"] in config.AUTORIZADOS, "ra": pr.get("regiao_adm"),
            "regiao": "zona_sul" if pr["nome"] in config.ZONA_SUL else ("meier" if pr["nome"] in config.MEIER else None),
            "pop22": pr["Total_de_pessoas_2022"], "pop10": pr["Total_de_pessoas_2010"],
            "dom22": pr["Total_de_domicilios_2022"], "km2": round(a, 3),
            "dens": round(pr["Total_de_pessoas_2022"] / a) if a else None,
            "ids": ids.get(pr["nome"]), "ndvi": v.get("ndvi_bairr"),
            "verde_pct": round(100 * v["area_verde"] / v["area_bairr"], 1) if v.get("area_bairr") else None,
            "r": aneis(f["geometry"], 0.00008),
        })

    for f in L("bairros"):
        if f["properties"]["nome"] in config.AUTORIZADOS:
            cs = [c for r in aneis(f["geometry"], 0) for c in r]
            ZONAS.append((min(c[0] for c in cs) - 0.015, min(c[1] for c in cs) - 0.015,
                          max(c[0] for c in cs) + 0.015, max(c[1] for c in cs) + 0.015))
    pracas = []
    for f in L("pracas"):
        rs = aneis(f["geometry"], 0)
        if not rs:
            continue
        xs = [c[0] for c in rs[0]]
        ys = [c[1] for c in rs[0]]
        c = [round(sum(xs) / len(xs), 5), round(sum(ys) / len(ys), 5)]
        if dentro_bbox(*c, 0.01):
            pracas.append({"c": c, "n": (f["properties"].get("nome") or "").strip(),
                           "m2": round(area_km2(rs) * 1e6)})

    alien = []
    for f in L("alienacao"):
        p = ponto(f)
        if not p:
            continue
        pr = f["properties"]
        alien.append({"c": p, "end": (pr.get("logradouro") or "").strip(), "bairro": pr.get("bairro"),
                      "area": pr.get("area"), "dest": pr.get("destinacao"), "ocup": pr.get("ocupacao"),
                      "cod": pr.get("cod")})

    cisp_ind = json.loads((DATA / "cisp_indicadores.json").read_text())
    fii = json.loads((DATA / "fii.json").read_text())
    ivgr = json.loads((DATA / "ivgr.json").read_text())
    imovs, execucao = imoveis()
    dados = {
        "bbox": BBOX,
        "imoveis": imovs,
        "execucao": execucao,
        "bairros": bairros,
        "pts": {
            "metro": pontos("metro", "nome"),
            "trem": pontos("trem", "nome"),
            "vlt": pontos("vlt", "nome"),
            "brt": pontos("brt", "nome"),
            "saude": pontos("saude", "nome") + pontos("saude_estfed", "nome_fanta"),
            "escolas": pontos("escolas", "nome_escola"),
            "cultura": pontos("cultura", "equipamento", ["tipologia"]),
            "pracas": pracas,
            "policia": cnefe("cnefe_policia", POLICIA, FORA_POLICIA),
            "bombeiros": cnefe("cnefe_bombeiros", BOMBEIRO, FORA_BOMBEIRO),
            "restaurantes": cnefe("cnefe_restaurantes", RESTAURANTE, FORA_RESTAURANTE),
            "hoteis": cnefe("cnefe_hoteis"),
            "mercados": cnefe("cnefe_mercados", re.compile(r"MERCADO|HORTIFRUTI|SACOLAO|ATACAD"), re.compile(r"GARAGEM|ESTACIONAMENTO|DESATIVAD")),
            "tombados": [{"c": p, "n": (f["properties"].get("nome") or "").strip(), "e": f["properties"].get("esfera_de_tombamento"),
                          "a": f["properties"].get("ano_do_tombamento")} for f in L("tombados") if (p := ponto(f)) and na_zona(p)],
            "preservados": [{"c": [round(p[0], 4), round(p[1], 4)], "g": f["properties"].get("grau_de_pr"),
                             "ap": f["properties"].get("área_de_proteção")} for f in L("preservados") if (p := ponto(f)) and na_zona(p)],
        },
        "linhas": {
            "ciclovias": [l for f in L("ciclovias") for l in linhas(f["geometry"], 0.00005)],
            "vias": [l for f in L("vias_principais") for l in linhas(f["geometry"], 0.00005)],
        },
        "poli": {
            "inund_alta": [r for f in L("inundacao") if f["properties"]["classe"] == "Alta" for r in aneis(f["geometry"], 0.00005)],
            "inund_media": [r for f in L("inundacao") if f["properties"]["classe"] == "Média" for r in aneis(f["geometry"], 0.00005)],
            "favelas": [r for f in L("favelas") for r in aneis(f["geometry"], 0.00005)],
        },
        "apac": [{"n": f["properties"]["nome"], "r": aneis(f["geometry"], 0.00003)} for f in L("apac")
                 if any(dentro_bbox(*c) for r in aneis(f["geometry"], 0.001) for c in r)],
        "mundial": [{"n": f["properties"]["nome"], "r": aneis(f["geometry"], 0.00003)} for f in L("patrimonio_mundial")],
        "cisp": [{"id": f["properties"]["cisp"], "r": aneis(f["geometry"], 0.0001)} for f in L("cisp")],
        "crime": {"ate": cisp_ind["ate"], "nomes": cisp_ind["indicadores"],
                  "cisp": {c: {"u": v["ult12"], "a": v["ant12"], "p": v["pct"],
                               "h": {ano: v["anual"][ano] for ano in sorted(v["anual"])}} for c, v in cisp_ind["cisp"].items()}},
        "airbnb": grade_airbnb(),
        "fii": [{k: x.get(k) for k in ("nome", "endereco", "area", "vacancia", "classe", "ref", "bairro")} | {"c": r5([x["lon"], x["lat"]])}
                for x in fii["imoveis"] if x.get("lon")],
        "fii_mov": {k: [{kk: x.get(kk) for kk in ("nome", "endereco", "area", "ref", "bairro")} for x in fii[k]] for k in ("aquisicoes", "alienacoes")},
        "fii_fonte": fii["fonte"],
        "ivgr": ivgr,
        "alienacao": alien,
        "limites": {f"{k[0]}|{k[1]}": v for k, v in config.LIMITES.items()},
        "excluidos": config.EXCLUIDOS_EXPLICITOS,
        "flip": config.PREMISSAS_FLIP,
        "manifesto": json.loads((DATA / "manifesto.json").read_text()),
    }
    APP.mkdir(exist_ok=True)
    out = APP / "dados.json"
    out.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
    print(f"{out} {out.stat().st_size/1024:.0f} KB; bairros={len(bairros)} imoveis={len(imovs)} alienacao={len(alien)} "
          + " ".join(f"{k}={len(v)}" for k, v in dados["pts"].items()) + f" airbnb_celulas={len(dados['airbnb'])} fii={len(dados['fii'])}")


if __name__ == "__main__":
    main()
