"""Regras de elegibilidade: bairro validado, limites financeiros e Pérola Premium."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from .geo import bairro_oficial, normalizar


@dataclass
class Anuncio:
    modalidade: str                      # "compra" | "aluguel"
    bairro_anunciado: str
    preco: float                         # venda ou aluguel mensal
    condominio: float | None = None
    iptu_mensal: float | None = None
    lon: float | None = None
    lat: float | None = None
    area_privativa: float | None = None
    quartos: int | None = None
    dependencia: bool | None = None
    desconto_mercado: float | None = None   # 0.2 = 20% abaixo dos comparáveis
    localizacao_premium: bool | None = None
    verificavel: bool | None = None
    sinais_fraude: list = field(default_factory=list)
    justificativas: list = field(default_factory=list)  # ex.: ["vista", "terraço"]
    contato: dict = field(default_factory=dict)


@dataclass
class Resultado:
    aceito: bool
    faixa: str            # ideal | flex10 | flex15 | acima | rejeitado
    motivos: list
    bairro_validado: str | None
    custo_mensal_total: float | None = None
    pendencias: list = field(default_factory=list)
    perola_premium: bool = False


def regiao_de(bairro: str) -> str | None:
    n = normalizar(bairro)
    if n in {normalizar(b) for b in config.ZONA_SUL}:
        return "zona_sul"
    if n in {normalizar(b) for b in config.MEIER}:
        return "meier"
    return None


def custo_mensal(a: Anuncio) -> tuple[float, list]:
    pend = []
    if a.condominio is None:
        pend.append("condomínio não informado")
    if a.iptu_mensal is None:
        pend.append("IPTU não informado")
    return a.preco + (a.condominio or 0) + (a.iptu_mensal or 0), pend


def avaliar(a: Anuncio) -> Resultado:
    motivos: list = []
    pend: list = []

    # 1) Bairro: validar pelas coordenadas quando houver; nunca confiar só no anúncio
    if a.lon is not None and a.lat is not None:
        validado = bairro_oficial(a.lon, a.lat)
        if validado and normalizar(validado) != normalizar(a.bairro_anunciado):
            motivos.append(f"anunciado como {a.bairro_anunciado}, mas o ponto fica em {validado} (limite oficial)")
    else:
        validado = None
        pend.append("sem coordenadas: bairro não validado pelo limite oficial")
    bairro = validado or a.bairro_anunciado
    if normalizar(bairro) in {normalizar(b) for b in config.EXCLUIDOS_EXPLICITOS}:
        return Resultado(False, "rejeitado", motivos + [f"{bairro} é bairro excluído"], validado)
    regiao = regiao_de(bairro)
    if regiao is None:
        return Resultado(False, "rejeitado", motivos + [f"{bairro} fora das regiões autorizadas"], validado)

    # 2) Valor que conta para o limite
    custo = None
    if a.modalidade == "aluguel":
        custo, p = custo_mensal(a)
        pend += p
        valor = custo
    else:
        valor = a.preco

    ideal, f10, f15 = config.LIMITES[(regiao, a.modalidade)]
    if valor <= ideal:
        faixa = "ideal"
    elif valor <= f10:
        faixa = "flex10"
    elif valor <= f15:
        faixa = "flex15"
    else:
        rot = "custo mensal total" if a.modalidade == "aluguel" else "preço"
        return Resultado(False, "acima", motivos + [f"{rot} R$ {valor:,.0f} acima do limite máximo R$ {f15:,.0f}"],
                         validado, custo, pend)

    if faixa != "ideal":
        if not a.justificativas:
            return Resultado(False, faixa, motivos + [
                "acima do orçamento ideal sem justificativa concreta (vista, terraço, metragem, preço abaixo do mercado…)"],
                validado, custo, pend)
        motivos.append(f"flexibilização {faixa} justificada por: {', '.join(a.justificativas)}")

    perola = _perola_premium(a, valor)
    return Resultado(True, faixa, motivos, validado, custo, pend, perola)


def _perola_premium(a: Anuncio, valor: float) -> bool:
    limite = 800_000 if a.modalidade == "compra" else 4_900
    return bool(
        (a.area_privativa or 0) > 150
        and a.localizacao_premium
        and ((a.quartos or 0) >= 4 or ((a.quartos or 0) >= 3 and a.dependencia))
        and valor < limite
        and (a.desconto_mercado or 0) >= 0.15
        and a.verificavel
        and not a.sinais_fraude
    )


def contato_para_exibir(contato: dict) -> dict:
    """Nunca inventa: campos ausentes aparecem explicitamente como ausentes."""
    campos = ["imobiliaria", "corretor", "telefone", "whatsapp", "email", "creci", "link"]
    return {c: contato.get(c) or "não informado no anúncio" for c in campos}
