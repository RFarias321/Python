"""Atualiza data/imobiliarias.json com o CNPJ aberto da Receita e registra quem abriu/fechou."""
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from garimpo import imobiliarias  # noqa: E402

DATA = RAIZ / "data"
arq = DATA / "imobiliarias.json"
anterior = json.loads(arq.read_text()) if arq.exists() else None
mes = imobiliarias.ultimo_mes()
if anterior and anterior["mes_base"] == mes:
    print(f"Já está no mês-base {mes}; nada a fazer.")
    sys.exit(0)
atual = imobiliarias.coletar(arq, mes, log=lambda m: print(m, flush=True))
if anterior:
    dif = imobiliarias.comparar(anterior, atual)
    (DATA / f"imobiliarias_mudancas_{mes}.json").write_text(json.dumps(dif, ensure_ascii=False, indent=1))
    print(f"novas={len(dif['novas'])} sumiram={len(dif['sumiram'])} mudaram={len(dif['mudaram_situacao'])}")
ativos = [r for r in atual["registros"] if r["situacao"] == "ativa"]
print(f"mês {mes}: {len(atual['registros'])} registros, {len(ativos)} ativos")
