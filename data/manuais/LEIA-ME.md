# Anúncios trazidos por você

Coloque aqui arquivos `.json` com anúncios encontrados no Facebook, no Instagram, em grupos ou em imobiliárias.
Cada arquivo é uma lista. Só preencha o que está no anúncio; nada é deduzido.

```json
[
  {"fonte": "Facebook Marketplace", "url": "https://www.facebook.com/marketplace/item/...",
   "titulo": "Apartamento 2 quartos Botafogo", "texto": "texto completo do anúncio",
   "preco": 750000, "area": 80, "quartos": 2,
   "logradouro": "Rua Voluntários da Pátria", "numero": 300, "bairro_anunciado": "Botafogo",
   "contato": {"anunciante": "nome como aparece", "telefone": null}}
]
```

Depois rode `python scripts/coletar_imoveis.py` e `python scripts/construir_app.py`.
