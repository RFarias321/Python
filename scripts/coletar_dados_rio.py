"""Baixa as camadas oficiais para data/ e grava data/manifesto.json com datas e falhas."""
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from garimpo.fontes_rio import BASE, CAMADAS, baixar  # noqa: E402

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"


def main() -> int:
    DATA.mkdir(exist_ok=True)
    man = {"executado_em": dt.datetime.now(dt.timezone.utc).isoformat(), "camadas": {}}
    for c in CAMADAS:
        url = f"{BASE}/{c.caminho}"
        try:
            gj = baixar(c)
            (DATA / f"{c.chave}.geojson").write_text(json.dumps(gj, ensure_ascii=False, separators=(",", ":")))
            man["camadas"][c.chave] = {"ok": True, "n": len(gj["features"]), "fonte": url, "descricao": c.descricao}
            print(f"ok   {c.chave:14s} {len(gj['features']):5d}")
        except Exception as e:  # noqa: BLE001
            man["camadas"][c.chave] = {"ok": False, "erro": str(e)[:300], "fonte": url, "descricao": c.descricao}
            print(f"FALHA {c.chave:14s} {e}")
    (DATA / "manifesto.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
