"""Calculadora de compra para revenda (leilão, alienação, venda direta).

Estimativa, não avaliação oficial. Todas as premissas vêm de config.PREMISSAS_FLIP
e podem ser sobrescritas por chamada.
"""
from __future__ import annotations

from . import config


def simular(lance: float, venda_estimada: float, area_m2: float, reforma_m2: float = 0,
            dividas: float = 0, desocupacao: float = 0, custo_mensal: float = 0,
            **premissas) -> dict:
    p = {**config.PREMISSAS_FLIP, **premissas}
    aquisicao = lance * (1 + p["comissao_leiloeiro"] + p["itbi_rio"] + p["registro_escritura"])
    reforma = reforma_m2 * area_m2
    manutencao = custo_mensal * p["meses_ate_vender"]
    investido = aquisicao + reforma + dividas + desocupacao + manutencao
    corretagem = venda_estimada * p["corretagem_venda"]
    ganho = venda_estimada - corretagem - investido
    ir = max(0.0, ganho) * p["ir_ganho_capital"]
    lucro = ganho - ir
    return {
        "investido": round(investido, 2),
        "aquisicao": round(aquisicao, 2),
        "reforma": round(reforma, 2),
        "manutencao": round(manutencao, 2),
        "corretagem": round(corretagem, 2),
        "ir": round(ir, 2),
        "lucro_liquido": round(lucro, 2),
        "roi": round(lucro / investido, 4) if investido else None,
        "premissas": p,
    }


def lance_maximo(venda_estimada: float, area_m2: float, roi_alvo: float = 0.2, **kw) -> float:
    """Maior lance que ainda entrega o ROI alvo (busca binária)."""
    lo, hi = 0.0, venda_estimada
    for _ in range(60):
        mid = (lo + hi) / 2
        r = simular(mid, venda_estimada, area_m2, **kw)["roi"] or 0
        lo, hi = (mid, hi) if r >= roi_alvo else (lo, mid)
    return round(lo, -2)
