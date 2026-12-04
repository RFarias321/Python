"""Segurança pública: ISP-RJ (Instituto de Segurança Pública do Estado do RJ).

- Áreas de delegacia (CISP) em shapefile WGS84.
- Registros de ocorrência mensais por CISP desde 2003 (dados oficiais da Polícia Civil
  consolidados pelo ISP). Contagens de registros, não "risco" de um endereço.
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import shutil
import subprocess
import tempfile
import urllib.request

URL_SHP = "https://www.ispdados.rj.gov.br/Arquivos/CISPshp.rar"
URL_MENSAL = "https://www.ispdados.rj.gov.br/Arquivos/BaseDPEvolucaoMensalCisp.csv"
INDICADORES = {
    "letalidade_violenta": "Letalidade violenta",
    "roubo_rua": "Roubos de rua",
    "roubo_residencia": "Roubos a residência",
    "total_furtos": "Furtos",
    "roubo_veiculo": "Roubos de veículo",
}
UA = {"User-Agent": "GarimpoImobiliario/0.1 (dados abertos)"}


def _baixar(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        return r.read()


def areas_cisp(bbox, destino: pathlib.Path) -> dict:
    import shapefile  # pyshp

    if not shutil.which("bsdtar"):
        raise RuntimeError("bsdtar ausente (apt-get install libarchive-tools) para abrir o .rar do ISP")
    with tempfile.TemporaryDirectory() as tmp:
        rar = pathlib.Path(tmp) / "cisp.rar"
        rar.write_bytes(_baixar(URL_SHP))
        subprocess.run(["bsdtar", "-xf", str(rar), "-C", tmp], check=True)
        shp = next(pathlib.Path(tmp).rglob("*.shp"))
        r = shapefile.Reader(str(shp))
        feats = []
        for sr in r.iterShapeRecords():
            x0, y0, x1, y1 = sr.shape.bbox
            if x1 < bbox[0] or x0 > bbox[2] or y1 < bbox[1] or y0 > bbox[3]:
                continue
            rec = sr.record.as_dict()
            feats.append({"type": "Feature", "geometry": sr.shape.__geo_interface__,
                          "properties": {"cisp": int(rec["CISP"]), "aisp": int(rec["AISP"]), "km2": rec["areakm2"]}})
    gj = {"type": "FeatureCollection", "features": feats}
    destino.write_text(json.dumps(gj, separators=(",", ":")))
    return gj


def indicadores(destino: pathlib.Path) -> dict:
    texto = _baixar(URL_MENSAL).decode("latin1")
    linhas = [l for l in csv.DictReader(io.StringIO(texto), delimiter=";") if l["munic"] == "Rio de Janeiro"]
    fim = max((int(l["ano"]), int(l["mes"])) for l in linhas)
    idx = lambda a, m: a * 12 + m  # noqa: E731
    f = idx(*fim)
    out: dict = {"ate": f"{fim[1]:02d}/{fim[0]}", "indicadores": INDICADORES, "cisp": {}}
    for l in linhas:
        c = out["cisp"].setdefault(l["cisp"], {"ult12": {k: 0 for k in INDICADORES},
                                               "ant12": {k: 0 for k in INDICADORES}, "anual": {}})
        i = idx(int(l["ano"]), int(l["mes"]))
        v = {k: int(float(l[k] or 0)) for k in INDICADORES}
        alvo = "ult12" if f - i < 12 else ("ant12" if f - i < 24 else None)
        if alvo:
            for k in INDICADORES:
                c[alvo][k] += v[k]
        a = c["anual"].setdefault(l["ano"], {k: 0 for k in INDICADORES})
        for k in INDICADORES:
            a[k] += v[k]
    # posição relativa entre as delegacias da capital (0 = menos registros, 100 = mais)
    for k in INDICADORES:
        ordem = sorted(out["cisp"], key=lambda c: out["cisp"][c]["ult12"][k])
        for pos, c in enumerate(ordem):
            out["cisp"][c].setdefault("pct", {})[k] = round(100 * pos / max(1, len(ordem) - 1))
    destino.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    return out
