# Garimpo Imobiliário

App de "match" para achar o endereço certo para **morar** ou para **revender**, na Zona Sul do Rio e no Méier.
Você arrasta cartões (gostei / não / favorito), o app pontua cada local pela sua definição de qualidade de vida
e aprende com as suas escolhas.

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

## Ainda não funciona (e por quê)

- **Polícia, bombeiros, restaurantes, hotéis, atrativos turísticos**: a fonte prevista é o OpenStreetMap (Overpass). A conexão foi recusada neste ambiente de nuvem. O código entra assim que a fonte responder.
- **Leilões da Caixa**: o site bloqueia acesso automatizado (anti-robô). O bloqueio não é contornado. Leilões entram pela aba "Adicionar imóvel".
- **Histórico de 20 anos de vendas e anúncios**: não existe base aberta com esse histórico por imóvel no Rio. A camada de ITBI da Prefeitura está vazia para consulta pública. O banco já guarda histórico a partir de agora.
- **Blocos de Carnaval e eventos**: a Riotur publica a lista anualmente, sem mapa em dados abertos. A ideia é importar a lista a cada ano.
- **Idade do bairro e dos prédios**: ainda sem fonte aberta.
- **Descoberta mensal de imobiliárias novas e fechadas**: depende de busca na web automatizada. Ainda não está agendada.

## Como usar

```bash
pip install -r requirements.txt
python scripts/coletar_dados_rio.py   # baixa/atualiza as camadas oficiais (data/)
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
