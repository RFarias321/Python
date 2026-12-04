# Garimpo Imobiliário

App de "match" para **garimpar imóveis para comprar** na Zona Sul do Rio e no Méier, para morar ou para investir.
Cada cartão é um imóvel à venda (leilão, venda da Prefeitura ou anúncio que você colou). O bairro e todos os
serviços (transporte, silêncio, segurança, patrimônio, temporada, fundos imobiliários) são calculados a partir
do ponto do imóvel. Você arrasta (visitar / não / favorito) e o app aprende com as suas escolhas.

Fontes, estado de cada uma e o que não é contornado: [docs/FONTES.md](docs/FONTES.md).

## O que já funciona (testado)

| Parte | Estado |
|---|---|
| Dados oficiais da Prefeitura do Rio (IPP/SIURB): bairros + Censo 2022, metrô, trem, VLT, BRT, ciclovias, vias principais, praças, saúde, escolas, cultura, inundação, comunidades, IDS 2022, área verde, imóveis municipais à venda (SMDE) | coletados em `data/`, com `manifesto.json` (data, contagem e URL de cada camada) |
| Validação de bairro pelo limite oficial (rejeita "Engenho de Dentro anunciado como Méier") | `garimpo/geo.py`, `garimpo/regras.py` |
| Limites financeiros (Zona Sul com flexibilização justificada; Méier sem flexibilização; aluguel = aluguel + condomínio + IPTU) | `garimpo/regras.py` |
| Pérola Premium (só dispara com todos os critérios conhecidos; dado ausente não conta a favor) | `garimpo/regras.py` |
| Banco SQLite com histórico de preço, agrupamento de duplicatas e eventos (redução de preço etc.) | `garimpo/db.py` |
| Calculadora de revenda de leilão (comissão, ITBI 3%, registro, reforma, dívidas, corretagem, IR) e lance máximo para um ROI alvo | `garimpo/flip.py` |
| App de swipe (celular e computador): modos Morar e Revender, botão flutuante com questionário de qualidade de vida, teste de endereço no mapa, inclusão de anúncios e leilões, matches, fontes e estudos | `app/index.html` + `app/dados.json` |
| 12 testes de aceitação da especificação | `pytest` |

| Imóveis à venda: Portal Zuk (robots.txt respeitado, pausas de 8–20 s), Prefeitura (SMDE), planilha da Caixa baixada por você, YouTube (falta chave) | `scripts/coletar_imoveis.py` → `data/imoveis.json` + SQLite |
| Geocodificação por endereço (IBGE CNEFE 2022) e bairro pelo limite oficial | `garimpo/geocode.py` |
| Segurança por área de delegacia (ISP-RJ, desde 2003), patrimônio (IPHAN/INEPAC/município, APAC), polícia, bombeiros, restaurantes, hotéis, mercados (CNEFE) | `scripts/coletar_dados_rio.py`, `scripts/coletar_contexto.py` |
| Investir: temporada a 1 km (Inside Airbnb), fundos imobiliários (CVM), IVG-R 20 anos (Banco Central), revenda com lance máximo para 20% | `garimpo/airbnb.py`, `garimpo/mercado.py` |

## Ainda não funciona (e por quê)

- **Caixa**: o site bloqueia acesso automatizado (anti-robô) e isso não é contornado. Baixe a planilha do RJ e coloque em `data/caixa/`.
- **Facebook, Instagram, OLX**: sem acesso automatizado permitido. Importação assistida pela aba "Adicionar imóvel".
- **Zuk**: só a primeira página da listagem; o "carregar mais" é proibido pelo robots.txt do site.
- **Histórico de 20 anos de vendas por imóvel**: o ITBI do Rio não é aberto (caminho: pedido pela Lei de Acesso à Informação). Há o IVG-R nacional e o banco do app acumula preços a partir de agora.
- **Blocos de Carnaval e eventos**: a Riotur publica a lista anualmente, sem mapa em dados abertos. A ideia é importar a lista a cada ano.
- **Idade do bairro e dos prédios**: ainda sem fonte aberta.
- **Descoberta mensal de imobiliárias novas e fechadas**: depende de busca na web automatizada. Ainda não está agendada.

## Como usar

```bash
pip install -r requirements.txt
python scripts/coletar_dados_rio.py   # camadas oficiais da Prefeitura e do CNEFE (data/)
python scripts/coletar_contexto.py    # ISP-RJ, Inside Airbnb, CVM (FII), Banco Central (IVG-R)
python scripts/coletar_imoveis.py     # imóveis à venda (Zuk, SMDE, data/caixa/*.csv, YouTube)
python scripts/construir_app.py       # gera app/dados.json
python -m pytest -q                   # testes de aceitação
cd app && python -m http.server       # abre o app em http://localhost:8000
python scripts/importar_app.py exportado.json   # leva para o SQLite o que você salvou no app
```

## Raio: 1 km ou 5 km?

Não existe um raio único. O app usa um raio por item, e você pode mudar cada um no questionário:
300 m para verde, 500 a 800 m para transporte, 1 km para cultura e comércio, 3 a 5 km para hospital,
polícia e bombeiros. Para incômodos (via principal, blocos), o que vale é uma distância **mínima**.
Os estudos citados estão na aba "Fontes e estudos" do app.

As notas de 0 a 100 comparam locais segundo os seus pesos. Não são avaliação imobiliária nem garantia de segurança.
A distância até limites de comunidades aparece só como informação e não entra na nota.
