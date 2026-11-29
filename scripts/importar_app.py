"""Importa para o SQLite os anúncios e avaliações exportados pelo app ("Copiar meus dados").

Uso: python scripts/importar_app.py exportado.json [data/garimpo.sqlite]
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from garimpo.db import conectar, registrar  # noqa: E402
from garimpo.geo import bairro_oficial  # noqa: E402


def main(arq: str, banco: str = "data/garimpo.sqlite") -> None:
    dados = json.loads(pathlib.Path(arq).read_text())
    con = conectar(banco)
    for a in dados.get("meus", []):
        lon, lat = (a["c"] if a.get("c") else (None, None))
        r = registrar(con, {
            "url": a.get("link") or f"app:{a['id']}", "modalidade": a["mod"],
            "origem": "leilao" if a["mod"] == "leilao" else "importado_app",
            "titulo": a.get("titulo"), "endereco": a.get("titulo"), "bairro_anunciado": a.get("bairro"),
            "bairro_validado": bairro_oficial(lon, lat) if lon is not None else None, "lon": lon, "lat": lat,
            "area": a.get("area"), "quartos": a.get("quartos"), "preco": a["preco"],
            "condominio": a.get("cond"), "iptu": a.get("iptu"),
        }, a.get("criado"))
        print(a.get("titulo") or a.get("bairro"), r["eventos"])
    for cid, v in dados.get("votos", {}).items():
        con.execute("INSERT INTO avaliacao_usuario(anuncio_id,data,rotulo) VALUES(NULL,?,?)",
                    (str(v.get("t")), f"{v['v']}:{cid}"))
    con.commit()


if __name__ == "__main__":
    main(*sys.argv[1:])
