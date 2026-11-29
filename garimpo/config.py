"""Configuração declarativa: bairros autorizados e limites financeiros.

Os limites e bairros NÃO são alterados automaticamente pelo aprendizado.
"""

ZONA_SUL = [
    "Flamengo", "Glória", "Catete", "Botafogo", "Laranjeiras", "Humaitá", "Lagoa",
    "Leblon", "Ipanema", "Urca", "Jardim Botânico", "Gávea", "Copacabana", "Leme",
]
MEIER = ["Méier"]
AUTORIZADOS = ZONA_SUL + MEIER

# Vizinhos do Méier explicitamente proibidos (frequentemente anunciados como "Méier")
EXCLUIDOS_EXPLICITOS = [
    "Engenho de Dentro", "Engenho Novo", "Todos os Santos", "Cachambi",
    "Lins de Vasconcelos", "Encantado", "Piedade", "Abolição", "Água Santa",
]

LIMITES = {
    # (regiao, modalidade): (ideal, flex10, flex15)
    ("zona_sul", "compra"): (800_000, 880_000, 920_000),
    ("zona_sul", "aluguel"): (4_900, 5_390, 5_635),
    ("meier", "compra"): (800_000, 800_000, 800_000),
    ("meier", "aluguel"): (4_900, 4_900, 4_900),
}

# Pesos da pontuação 0–100 (configuráveis)
PESOS = {
    "preco_mercado": 25,
    "localizacao": 25,
    "metragem": 20,
    "quartos": 10,
    "conservacao": 10,
    "custos": 5,
    "especiais": 5,
}

# Premissas da calculadora de revenda (leilão / flip). Todas editáveis.
PREMISSAS_FLIP = {
    "comissao_leiloeiro": 0.05,     # usual em leilões; confirmar no edital
    "itbi_rio": 0.03,               # alíquota do ITBI no município do Rio
    "registro_escritura": 0.015,    # estimativa de cartório/registro; varia por valor
    "corretagem_venda": 0.05,
    "ir_ganho_capital": 0.15,       # pessoa física, faixa inicial; isenções podem se aplicar
    "meses_ate_vender": 12,
}
