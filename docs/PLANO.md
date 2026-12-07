# Plano de ações — Garimpo Imobiliário

Ordem tirada da especificação (seções 1–33) e dos pedidos seguintes: **compra**, app de match,
leilões, contexto a partir do ponto do imóvel, fontes diversas. Aluguel continua nas regras
(testes de aceitação) mas não é coletado, porque o objetivo declarado é comprar.

Legenda: ✅ feito e testado · 🔄 em andamento · ⏳ próximo · ⛔ bloqueado (motivo)

## Etapa 1 — Fundação
1. ✅ Repositório, configuração declarativa (`garimpo/config.py`), SQLite com histórico (`garimpo/db.py`).
2. ✅ Regras: bairro pelo limite oficial, limites financeiros, flexibilização com justificativa, exclusão de vizinhos do Méier.
3. ✅ Testes de aceitação da seção 30 (`pytest`).

## Etapa 2 — Pequenas imobiliárias (prioridade nº 1 da especificação)
4. 🔄 Cadastro a partir do CNPJ aberto da Receita: corretoras e administradoras ativas nos 15 bairros, com razão social,
   endereço, telefone e e-mail do cadastro, data de abertura e situação (`garimpo/imobiliarias.py`).
5. ⏳ Comparação mês a mês: quem abriu, quem fechou (a Receita publica todo mês).
6. ⏳ Descobrir o site de cada uma (domínio do e-mail comercial, quando não é Gmail/Hotmail), conferir robots.txt e sitemap.
7. ⏳ Coletor declarativo para sites de imobiliárias (uma configuração por site, sem código novo), ritmo humano.
8. ⏳ Ranking de produtividade por imobiliária (anúncios, oportunidades, quem publica primeiro).

## Etapa 3 — Fontes de anúncios
9. ✅ Leilões: Portal Zuk (robots.txt respeitado), Caixa por planilha baixada.
10. ✅ Prefeitura (SMDE). ✅ YouTube (API oficial, triagem de bairro, cidade, aluguel e preço).
11. ✅ Importação assistida: Facebook, Instagram, grupos, imobiliárias (`data/manuais/`, aba Adicionar imóvel).
12. ⛔ Facebook/Instagram automáticos: sem API pública para anúncios; feito no navegador do usuário com Claude in Chrome.
13. ⛔ ZAP, Viva Real, OLX, QuintoAndar: bloqueiam robôs; servem como referência manual.

## Etapa 4 — Inteligência
14. ✅ Leitura do texto inteiro: quartos, dependência, suítes, vagas, áreas (privativa ≠ terreno), condomínio, IPTU, tipo
    (cobertura, casa de vila, garden, duplex), diferenciais, sinais (proprietário direto, aceita proposta, inventário…).
15. ✅ Preços: mediana de R$/m² por bairro e tipo com tamanho da amostra; desconto só com 3+ comparáveis.
16. ✅ Pontuação 0–100 com os pesos da especificação; confiança dos dados; "pendente de verificação".
17. ✅ Pérola Premium (todos os critérios, sem fraude) e alerta no formato da especificação, sem repetir.
18. ✅ Sinais de fraude (pagamento antecipado, preço < metade da mediana, urgência exagerada) como alerta, não acusação.
19. ✅ Mensagem pronta para negociação (não revela orçamento, não é enviada automaticamente).
20. ✅ Entorno a partir do ponto: transporte, ruído, verde, mercado, inundação, segurança (ISP), patrimônio, polícia, bombeiros.
21. ✅ Investir: temporada (Inside Airbnb), fundos imobiliários (CVM), IVG-R 20 anos, revenda com preço máximo.
22. ✅ Duplicatas e histórico de preço no SQLite.

## Etapa 5 — Operação contínua
23. ✅ App tipo Tinder: perfil em etapas (tipo, lugar, tamanho, valores), cartões direita=sim/esquerda=não, toque = ficha,
    Selecionados com status e exportação CSV/JSON, aprendizado com 5+ votos de cada lado. Imobiliárias aguardam a base da Receita.
24. ⏳ Persistência entre execuções: dados e banco versionados no branch do projeto.
25. ⏳ Agendamento: coleta e boletins às 08h, 12h e 21h (America/Sao_Paulo); Pérola Premium no boletim seguinte,
    com notificação no celular. A rapidez do alerta depende do intervalo (a cada execução, não em tempo real).
26. ⏳ Relatório semanal (bairros, ruas, imobiliárias mais produtivas, reduções, limitações).
27. ⏳ Blocos de Carnaval (lista anual da Riotur).

## Limites assumidos
- Nada é inventado: campo ausente aparece como ausente.
- Bloqueio, CAPTCHA e login não são contornados; nenhuma mensagem é enviada a terceiros; nenhum pagamento.
- Bairros autorizados e limites financeiros só mudam por decisão do usuário.
