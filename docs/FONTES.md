# Fontes de imóveis e de contexto

Regra geral: só fontes abertas ou permitidas. Bloqueio anti-robô, CAPTCHA, login e limites de acesso **não são contornados**.
Onde o `robots.txt` permite, o coletor anda no "tempo humano": uma página por vez, pausa aleatória de 8 a 20 s.

## Imóveis à venda (o baralho)

| Fonte | Como entra | Estado |
|---|---|---|
| Portal Zuk (leilões de bancos e judiciais) | `garimpo/coletores/zuk.py`, respeita robots.txt, pausas de 8–20 s | Funciona. Só a 1ª página da listagem: o "carregar mais" usa `/ajax-lote`, proibido no robots.txt |
| Prefeitura do Rio, SMDE (venda de imóveis municipais) | camada `SMDE_Alienação_de_Imóveis_NOVO` (pgeo3) | Funciona. Sem preço: valor no edital |
| Caixa (venda direta e leilões) | planilha "Lista de imóveis" do RJ baixada por você em `data/caixa/` → `caixa_csv.py` | O site devolve 403 a robôs; não é contornado |
| YouTube (corretores anunciando) | API oficial YouTube Data v3, `coletores/youtube.py` | Pronto; falta a chave da API |
| Facebook Marketplace, Instagram, OLX, grupos | importação assistida: você cola o anúncio em "Adicionar imóvel" | Meta não tem API pública de Marketplace; raspagem viola os termos |
| Imobiliárias pequenas, corretores | "Adicionar imóvel" (link, contato como está no anúncio) | Manual |
| TJRJ, lista de leiloeiros públicos | portaltj.tjrj.jus.br | Referência para descobrir novos sites de leilão |

## Avaliação e mercado

| Fonte | O que dá | Arquivo |
|---|---|---|
| CVM, informe trimestral de FII | imóveis dos fundos com endereço, área e vacância; compras e vendas recentes; unidades "para venda" | `garimpo/mercado.py` → `data/fii.json` |
| Banco Central, IVG-R (SGS 21340) | índice de valores de avaliação desde 2001 (Brasil) | `data/ivgr.json` |
| Inside Airbnb (Rio) | diária e ocupação estimada perto do imóvel | `garimpo/airbnb.py` |
| FipeZAP (downloads.fipe.org.br) | R$/m² de anúncios por cidade, mensal, PDF | ainda não importado |
| ITBI do Rio | preço real das vendas | **não é aberto**; caminho: pedido via Lei de Acesso à Informação (1746) |

## Contexto do local (sub-serviços a partir do ponto do imóvel)

| Fonte | O que dá |
|---|---|
| IBGE CNEFE 2022 (servido pela Prefeitura) | geocodificação de endereço; polícia, bombeiros, hotéis, restaurantes e bares, mercados |
| ISP-RJ | áreas de delegacia (CISP) e registros mensais desde 2003 |
| Patrimônio Cultural Carioca (Prefeitura) | bens tombados (IPHAN, INEPAC, município), imóveis preservados, APAC, Patrimônio Mundial |
| Prefeitura (IPP/SIURB) | bairros e Censo 2022, transporte, ciclovias, vias, praças, saúde, escolas, cultura, inundação (CPRM), IDS, área verde |

Fontes testadas e fora do ar neste ambiente: Overpass/OpenStreetMap, Geofabrik, dados.iphan.gov.br (o mesmo conteúdo do IPHAN no Rio vem pela camada de patrimônio da Prefeitura).
