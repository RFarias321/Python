"""Análise do texto do anúncio, inteligência de preços, pontuação 0–100, confiança, fraude e mensagem pronta.

Regras de ouro da especificação:
- característica desconhecida não ganha ponto (entra como 0 e reduz a confiança);
- estimativa não é avaliação oficial: toda comparação informa tamanho da amostra;
- sinais de fraude são alertas para verificar, nunca acusação.
"""
from __future__ import annotations

import re
import statistics

from . import config
from .geo import normalizar

# ---------------------------------------------------------------- leitura do texto


def _num(s: str) -> float:
    s = s.strip().rstrip(".,")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "")
    return float(s.replace(",", "."))


def ler_texto(texto: str, titulo: str = "") -> dict:
    """Extrai o que o anúncio DIZ. Nada é deduzido além do texto. O título manda no tipo do imóvel."""
    t = normalizar((titulo + " " + (texto or "")).strip())
    tt = normalizar(titulo) or t
    r: dict = {}
    if m := re.search(r"(\d)\s*(?:quartos?|qts?\.?|qtos?|dormitorios?|dorms?)\b", t):
        r["quartos"] = int(m.group(1))
    if re.search(r"\bdependencia|\bdep\.?\s*(?:de\s*)?(?:empregada|servico|complet)|quarto de servico|\+\s*dep\b|reversivel", t):
        r["dependencia"] = True
    if m := re.search(r"(\d)\s*suites?\b", t):
        r["suites"] = int(m.group(1))
    elif re.search(r"\bsuite\b", t):
        r["suites"] = 1
    if m := re.search(r"(\d)\s*(?:banheiros?|wcs?)\b", t):
        r["banheiros"] = int(m.group(1))
    if m := re.search(r"(\d)\s*vagas?\b", t):
        r["vagas"] = int(m.group(1))
    elif re.search(r"\bvaga\b|\bgaragem\b", t) and not re.search(r"sem vaga|sem garagem", t):
        r["vagas"] = 1
    # áreas: não confundir terreno com área habitável
    for rot, pad in [("area_terreno", r"terreno\s*(?:de\s*)?(\d[\d.,]*)\s*m"),
                     ("area_total", r"(?:area\s*total|total)\s*(?:de\s*)?(\d[\d.,]*)\s*m"),
                     ("area_util", r"(?:area\s*util|util)\s*(?:de\s*)?(\d[\d.,]*)\s*m"),
                     ("area_privativa", r"(?:area\s*privativa|privativa)\s*(?:de\s*)?(\d[\d.,]*)\s*m")]:
        if m := re.search(pad, t):
            r[rot] = _num(m.group(1))
    if "area_privativa" not in r and "area_util" not in r:
        for m in re.finditer(r"(\d{2,4}(?:[.,]\d+)?)\s*(?:m2|m²|metros quadrados|metros)(?!\s*d[aoe]s?\b)", t):
            antes = t[max(0, m.start() - 20):m.start()]
            if "terreno" not in antes and "total" not in antes and _num(m.group(1)) >= 15:
                r["area_anunciada"] = _num(m.group(1))
                break
    if m := re.search(r"condominio\s*(?:de\s*)?(?:r\$\s*)?(\d[\d.,]*)", t):
        r["condominio"] = _num(m.group(1))
    if m := re.search(r"iptu\s*(?:de\s*)?(?:r\$\s*)?(\d[\d.,]*)", t):
        r["iptu"] = _num(m.group(1))
    tipo = None
    for rot, pad in [("casa de vila", r"casa de vila|\bvila\b"), ("cobertura", r"cobertura"), ("garden", r"\bgarden\b"),
                     ("triplex", r"triplex"), ("duplex", r"duplex"), ("casa", r"\bcasa\b|sobrado"),
                     ("apartamento", r"apartamento|\bapto?\b|\bap\b|conjugado|quarto e sala|kitnet|studio|loft")]:
        if re.search(pad, tt):
            tipo = rot
            break
    if tipo:
        r["tipo"] = tipo
    esp = [rot for rot, pad in [("terraço", r"terraco"), ("quintal", r"quintal"), ("varanda", r"varanda|sacada"),
                                ("vista", r"vista (?:mar|livre|panoramica|lagoa|cristo|verde|para o mar)|frente mar|frontal"),
                                ("jardim", r"\bjardim\b(?! botanico)"), ("piscina", r"piscina"), ("elevador", r"elevador"),
                                ("rua tranquila", r"rua (?:tranquila|silenciosa)|silencio"), ("sol da manhã", r"sol da manha"),
                                ("escritório", r"escritorio|home office"), ("plano", r"\bplano\b|rua plana")] if re.search(pad, t)]
    if esp:
        r["especiais"] = esp
    if re.search(r"reformad|renovad|impecavel|otimo estado|excelente estado|novo\b", t):
        r["conservacao"] = "boa"
    if re.search(r"para reformar|precisa de reforma|necessita reforma|original|para modernizar|a reformar", t):
        r["conservacao"] = "precisa de reforma"
    sinais = [rot for rot, pad in [("proprietário direto", r"proprietario|direto com o dono|sem intermedi|particular|sem imobiliaria"),
                                   ("aceita proposta", r"aceito? (?:proposta|negocia)|estuda proposta|negociavel"),
                                   ("urgente", r"urgente|preciso vender"), ("inventário", r"inventario|espolio"),
                                   ("preço reduzido", r"baixou|preco reduzido|reduzido|abaixo do (?:mercado|valor)"),
                                   ("desocupado", r"desocupado|vazio"), ("financiamento", r"aceita financiamento|financiavel"),
                                   ("FGTS", r"\bfgts\b")] if re.search(pad, t)]
    if sinais:
        r["sinais"] = sinais
    return r


def sinais_fraude(texto: str, preco: float | None, mediana_m2: float | None, area: float | None, leilao: bool = False) -> list:
    t = normalizar(texto or "")
    s = []
    if re.search(r"deposito|pix antecipad|sinal (?:antes|para reservar)|pague antes|taxa de reserva|transferencia antes", t):
        s.append("pede pagamento antes da visita")
    if re.search(r"\bgolpe\b|parece golpe", t):
        s.append("o próprio texto fala em golpe")
    if re.search(r"(?:so|apenas) hoje|ultimas? (?:horas|unidade)|imperdivel!!!", t):
        s.append("urgência exagerada")
    if not leilao and preco and mediana_m2 and area and preco / area < 0.5 * mediana_m2:
        s.append("preço por m² menos da metade da mediana dos comparáveis")
    return s


# ---------------------------------------------------------------- inteligência de preços

def grupo_tipo(tipo: str | None) -> str:
    t = normalizar(tipo or "")
    if "cobertura" in t:
        return "cobertura"
    if "casa" in t or "vila" in t or "sobrado" in t:
        return "casa"
    return "apartamento"


def mercado(imoveis: list[dict]) -> dict:
    """Mediana de R$/m² por bairro e grupo de tipo, com tamanho da amostra (anúncios com preço e área)."""
    amostras: dict = {}
    for i in imoveis:
        b, p, a = i.get("bairro_validado") or i.get("bairro_anunciado"), i.get("preco"), i.get("area")
        if not (b and p and a and 15 <= a <= 2000 and i.get("modalidade") != "leilao"):
            continue
        amostras.setdefault((b, grupo_tipo(i.get("tipo"))), []).append(p / a)
    return {f"{b}|{g}": {"mediana_m2": round(statistics.median(v)), "n": len(v)} for (b, g), v in amostras.items()}


def desconto(im: dict, merc: dict, n_min: int = 3) -> tuple[float | None, dict | None]:
    b = im.get("bairro_validado") or im.get("bairro_anunciado")
    ref = merc.get(f"{b}|{grupo_tipo(im.get('tipo'))}")
    if not (ref and ref["n"] >= n_min and im.get("preco") and im.get("area")):
        return None, ref
    return 1 - (im["preco"] / im["area"]) / ref["mediana_m2"], ref


# ---------------------------------------------------------------- pontuação

def _pts_metragem(a):
    if a is None:
        return None
    return 100 if a > 200 else 90 if a > 180 else 80 if a > 150 else 65 if a > 120 else 50 if a > 100 else max(0, a / 100 * 35)


def _pts_quartos(q, dep):
    if q is None:
        return None
    return 100 if q >= 4 else 90 if q == 3 and dep else 60 if q == 3 else 25 if q == 2 else 5


def _pts_preco(d):
    if d is None:
        return None
    return max(0, min(100, 40 + d * 200))  # 0% → 40; 10% → 60; 20% → 80; 30% → 100


def _pts_custos(cond, area):
    if cond is None or not area:
        return None
    m2 = cond / area
    return 100 if m2 <= 8 else 70 if m2 <= 12 else 40 if m2 <= 18 else 10


def _pts_conserv(c):
    return {"boa": 100, "precisa de reforma": 40}.get(c)


def _pts_especiais(esp):
    return min(100, 25 * len(esp)) if esp else None


CLASSES = [(90, "Pérola imobiliária"), (80, "Oportunidade excepcional"), (70, "Excelente oportunidade"),
           (60, "Oportunidade interessante"), (0, "Baixa prioridade")]


def pontuar(dados: dict, localizacao: float | None, desc: float | None, pesos: dict | None = None) -> dict:
    pesos = pesos or config.PESOS
    area = dados.get("area")
    partes = {
        "preco_mercado": _pts_preco(desc),
        "localizacao": localizacao,
        "metragem": _pts_metragem(area),
        "quartos": _pts_quartos(dados.get("quartos"), dados.get("dependencia")),
        "conservacao": _pts_conserv(dados.get("conservacao")),
        "custos": _pts_custos(dados.get("condominio"), area),
        "especiais": _pts_especiais(dados.get("especiais")),
    }
    tot = sum(pesos.values())
    nota = round(sum(pesos[k] * (v or 0) for k, v in partes.items()) / tot)
    conf = round(sum(pesos[k] for k, v in partes.items() if v is not None) / tot, 2)
    # potencial se os itens desconhecidos fossem medianos (50): só para marcar "pendente de verificação"
    potencial = round(sum(pesos[k] * (v if v is not None else 50) for k, v in partes.items()) / tot)
    classe = next(c for lim, c in CLASSES if nota >= lim)
    pendente = conf < 0.6 and potencial >= 60
    return {"nota": nota, "confianca": conf, "classe": classe, "pendente_verificacao": pendente,
            "partes": {k: (round(v) if v is not None else None) for k, v in partes.items()}}


# ---------------------------------------------------------------- localização (a partir do ponto)

def nota_localizacao(m: dict) -> float | None:
    """m: distâncias em metros (transporte, via, praca) e inundacao ('alta'|'média'|'fora')."""
    if not m:
        return None
    def perto(d, R):
        return None if d is None else (100 - 50 * d / R if d <= R else max(0, 50 * (1 - (d - R) / R)))
    itens = [(perto(m.get("transporte"), 800), 4), (min(100, 100 * (m.get("via") or 0) / 200) if m.get("via") is not None else None, 4),
             (perto(m.get("praca"), 300), 3), ({"alta": 0, "média": 50, "fora": 100}.get(m.get("inundacao")), 4),
             (perto(m.get("mercado"), 500), 3)]
    v = [(x, w) for x, w in itens if x is not None]
    return round(sum(x * w for x, w in v) / sum(w for _, w in v)) if v else None


# ---------------------------------------------------------------- Pérola Premium, mensagem e alerta

def perola_premium(im: dict, nota_loc: float | None, desc: float | None, fraude: list) -> bool:
    q, dep = im.get("quartos") or 0, im.get("dependencia")
    return bool((im.get("area") or 0) > 150 and (nota_loc or 0) >= 70 and (q >= 4 or (q >= 3 and dep))
                and im.get("preco") and im["preco"] < 800_000 and (desc or 0) >= 0.15
                and im.get("url") and not fraude)


def mensagem(im: dict) -> str:
    end = ", ".join(str(x) for x in (im.get("logradouro"), im.get("numero")) if x) or im.get("bairro_validado") or im.get("bairro_anunciado") or ""
    cod = f", código {im['codigo']}" if im.get("codigo") else ""
    if im.get("modalidade") == "leilao":
        return (f"Olá! Tenho interesse no imóvel em leilão {('na ' + end) if end else ''}{cod}. Poderia confirmar a data, o lance "
                "mínimo, a situação de ocupação, débitos de condomínio e IPTU e se é possível visitar? Obrigado!")
    return (f"Olá! Tudo bem? Tenho interesse no imóvel anunciado {('na ' + end) if end else ''}{cod}. Gostaria de confirmar se "
            "continua disponível, o valor atualizado, a metragem privativa, a quantidade de quartos e dependências, os valores de "
            "condomínio e IPTU e a possibilidade de financiamento bancário. Existe margem para negociação? Podemos agendar uma visita?")


def alerta_perola(im: dict) -> str:
    c = im.get("contato") or {}
    linhas = ["🚨 PÉROLA PREMIUM — OPORTUNIDADE IMPERDÍVEL",
              f"Bairro e rua: {im.get('bairro_validado') or im.get('bairro_anunciado')} · {im.get('logradouro') or 'endereço não informado'} {im.get('numero') or ''}",
              f"Modalidade: {'leilão' if im.get('modalidade') == 'leilao' else 'compra'}",
              f"Preço: R$ {im['preco']:,.0f}".replace(",", "."),
              f"Condomínio: {im.get('condominio') or 'não informado'} · IPTU: {im.get('iptu') or 'não informado'}",
              f"Metragem: {im.get('area')} m² · Quartos: {im.get('quartos')}{' + dependência' if im.get('dependencia') else ''} · Vagas: {im.get('vagas') or 'não informado'}",
              f"Conservação: {im.get('conservacao') or 'não informada'} · Diferenciais: {', '.join(im.get('especiais') or []) or '—'}",
              f"Desconto estimado: {round(100 * im['analise']['desconto'])}% (amostra de {im['analise']['ref']['n']} anúncios)",
              f"Contato: {', '.join(str(v) for v in c.values() if v) or 'não informado no anúncio'}",
              f"Anúncio: {im.get('url')}",
              f"Descoberto em: {im.get('descoberto_em')}",
              f"Confirmar: {'; '.join(im['analise'].get('pendencias') or ['documentação, metragem e estado com o anunciante'])}"]
    return "\n".join(linhas)
