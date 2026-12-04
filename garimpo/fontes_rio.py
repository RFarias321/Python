"""Coleta de dados abertos oficiais da Prefeitura do Rio (IPP / SIURB, servidor pgeo3).

Somente endpoints públicos de ArcGIS REST. Nenhum bloqueio é contornado: se uma
camada falhar, o erro é registrado no manifesto e a coleta segue.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

BASE = "https://pgeo3.rio.rj.gov.br/arcgis/rest/services"
UA = "GarimpoImobiliario/0.1 (pesquisa pessoal; dados abertos)"

# Caixa que envolve Zona Sul + Méier com folga (lon_min, lat_min, lon_max, lat_max)
BBOX = (-43.31, -23.02, -43.15, -22.88)

CNEFE = "Censo/CNEFE_2022/FeatureServer/0"
CNEFE_CAMPOS = "dsc_estabelecimento,nom_completo_logr,num_endereco,dsc_localidade,cod_especie"


@dataclass
class Camada:
    chave: str
    caminho: str  # relativo a BASE, termina no índice da camada
    campos: str = "*"
    descricao: str = ""
    usar_bbox: bool = True
    simplificar: float | None = None  # tolerância em graus (maxAllowableOffset)
    onde: str = "1=1"


CAMADAS: list[Camada] = [
    Camada("bairros", "Censo/Limites_administrativos_Censo_2022/MapServer/2",
           "nome,codbairro,regiao_adm,Total_de_pessoas_2010,Total_de_pessoas_2022,Total_de_domicilios_2022",
           "Limites oficiais de bairros com população do Censo 2022 (IBGE/IPP)", usar_bbox=False),
    Camada("metro", "Transporte_Trafego/Transporte_publico/MapServer/19", "nome,flg_ativa,status",
           "Estações de metrô"),
    Camada("vlt", "Transporte_Trafego/Transporte_publico/MapServer/9", "nome,em_operação",
           "Paradas do VLT"),
    Camada("trem", "Transporte_Trafego/Transporte_publico/MapServer/16", "*", "Estações da SuperVia"),
    Camada("brt", "Basicos/Mapa_Básico_Híbrido_2024/MapServer/6", "*", "Estações de BRT"),
    Camada("saude", "Basicos/Mapa_Básico_Híbrido_2024/MapServer/2", "*", "Unidades de Saúde Municipais"),
    Camada("saude_estfed", "Saude/Unidades_de_Saude_Estaduais_Federais/MapServer/0", "*",
           "Unidades de saúde estaduais e federais"),
    Camada("escolas", "Basicos/Mapa_Básico_Híbrido_2024/MapServer/1", "*", "Escolas municipais"),
    Camada("vias_principais", "Basicos/Mapa_Básico_Híbrido_2024/MapServer/22", "*",
           "Principais logradouros (usado como indicador aproximado de ruído de tráfego)", simplificar=0.0001),
    Camada("cultura", "Cultura/Equipamentos_SMC/MapServer/0", "equipamento,tipologia,endereco,bairro",
           "Equipamentos culturais da Secretaria Municipal de Cultura"),
    Camada("pracas", "Meio_Ambiente/Praças/MapServer/0", "nome,bairro,tipo_espaco",
           "Praças e espaços livres (Fundação Parques e Jardins)", simplificar=0.0002),
    Camada("ciclovias", "Hosted/Rede_Cicloviária_do_Rio/FeatureServer/0", "status,vias,tipo_infra,ext",
           "Rede cicloviária", simplificar=0.0001),
    Camada("inundacao", "Hosted/Suscetibilidade_à_Inundação___CPRM/FeatureServer/0", "classe,processo,fonte",
           "Suscetibilidade a inundação (CPRM/SGB)", simplificar=0.0002),
    Camada("favelas", "Hosted/Limites_de_Favelas/FeatureServer/0", "*",
           "Limites de favelas (IPP/SABREN) — apenas informativo, NÃO é indicador de criminalidade", simplificar=0.0002),
    Camada("ids_bairro", "Hosted/IDS_2022_mapa_bairro_versão_quantis_V5_SIURB/FeatureServer/0", "nome,bairro,ids",
           "Índice de Desenvolvimento Social 2022 por bairro (IPP)", usar_bbox=False, simplificar=0.01),
    Camada("verde_bairro", "Hosted/Áreas_verdes_por_bairros/FeatureServer/0", "nome,area_bairr,ndvi_bairr,area_verde",
           "Áreas verdes e NDVI por bairro", usar_bbox=False, simplificar=0.01),
    Camada("alienacao", "Hosted/SMDE_Alienação_de_Imóveis_NOVO/FeatureServer/0",
           "cod,logradouro,bairro,area,destinacao,ocupacao,ocupacaotp",
           "Imóveis municipais em processo de alienação (venda/leilão) — SMDE", usar_bbox=False),
    # --- Patrimônio (consolida tombamentos federais/IPHAN, estaduais/INEPAC e municipais/IRPH) ---
    Camada("tombados", "Hosted/Patrimônio_Cultural_Carioca_visualização/FeatureServer/1",
           "nome,ano_do_tombamento,bairro,esfera_de_tombamento,endereço",
           "Bens tombados (federal/IPHAN, estadual/INEPAC, municipal)"),
    Camada("preservados", "Hosted/Patrimônio_Cultural_Carioca_visualização/FeatureServer/0",
           "logradouro,complemento,área_de_proteção,grau_de_pr", "Bens preservados (dentro de APAC)"),
    Camada("apac", "Hosted/Patrimônio_Cultural_Carioca_visualização/FeatureServer/3", "nome,decreto,subarea",
           "Áreas de Proteção do Ambiente Cultural (APAC)", simplificar=0.0001),
    Camada("patrimonio_mundial", "Hosted/Patrimônio_Cultural_Carioca_visualização/FeatureServer/4", "nome,categoria",
           "Rio Paisagem Cultural — Patrimônio Mundial (UNESCO)", simplificar=0.0001),
    # --- IBGE CNEFE 2022 (endereços com coordenadas; estabelecimentos com nome) ---
    Camada("cnefe_policia", CNEFE, CNEFE_CAMPOS, "Delegacias e batalhões (IBGE CNEFE 2022)",
           onde="dsc_estabelecimento LIKE '%DELEGACIA%' OR dsc_estabelecimento LIKE '%BATALHAO%' "
                "OR dsc_estabelecimento LIKE '%POLICIA MILITAR%' OR dsc_estabelecimento LIKE '%UPP %'"),
    Camada("cnefe_bombeiros", CNEFE, CNEFE_CAMPOS, "Quartéis de bombeiros (IBGE CNEFE 2022)",
           onde="dsc_estabelecimento LIKE '%BOMBEIRO%' OR dsc_estabelecimento LIKE '%GBM%'"),
    Camada("cnefe_hoteis", CNEFE, CNEFE_CAMPOS, "Hotéis, pousadas e hostels (IBGE CNEFE 2022)",
           onde="dsc_estabelecimento LIKE '%HOTEL%' OR dsc_estabelecimento LIKE '%POUSADA%' OR dsc_estabelecimento LIKE '%HOSTEL%'"),
    Camada("cnefe_restaurantes", CNEFE, CNEFE_CAMPOS, "Restaurantes, bares e lanchonetes (IBGE CNEFE 2022)",
           onde="dsc_estabelecimento LIKE '%RESTAURANTE%' OR dsc_estabelecimento LIKE '%BAR %' "
                "OR dsc_estabelecimento LIKE 'BAR%' OR dsc_estabelecimento LIKE '%PIZZARIA%' OR dsc_estabelecimento LIKE '%BOTEQUIM%'"),
    Camada("cnefe_mercados", CNEFE, CNEFE_CAMPOS, "Supermercados e hortifrútis (IBGE CNEFE 2022)",
           onde="dsc_estabelecimento LIKE '%SUPERMERCADO%' OR dsc_estabelecimento LIKE '%HORTIFRUTI%' OR dsc_estabelecimento LIKE '%MERCADO%'"),
]


def _get(url: str, params: dict, tentativas: int = 3, pausa: float = 2.0) -> dict:
    q = urllib.parse.quote(url, safe=":/") + "?" + urllib.parse.urlencode(params)
    ultimo = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(q, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001 — registramos qualquer falha
            ultimo = e
            time.sleep(pausa * (i + 1))
    raise RuntimeError(f"falha após {tentativas} tentativas: {ultimo}")


def baixar(c: Camada, pagina: int = 1000) -> dict:
    """Baixa uma camada como GeoJSON (EPSG:4326), paginando."""
    feats: list = []
    offset = 0
    while True:
        p = {"where": c.onde, "outFields": c.campos, "outSR": 4326, "f": "geojson",
             "resultOffset": offset, "resultRecordCount": pagina}
        if c.usar_bbox:
            p.update({"geometry": ",".join(map(str, BBOX)), "geometryType": "esriGeometryEnvelope",
                      "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"})
        if c.simplificar:
            p["maxAllowableOffset"] = c.simplificar
        d = _get(f"{BASE}/{c.caminho}/query", p)
        if "error" in d:
            raise RuntimeError(d["error"])
        lote = d.get("features", [])
        feats.extend(lote)
        if len(lote) < pagina:
            break
        offset += pagina
        time.sleep(0.5)  # gentileza com o servidor público
    return {"type": "FeatureCollection", "features": feats}
