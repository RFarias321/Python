from garimpo.mercado import _bairro, _log_num


def test_bairro_fii_palavra_inteira():
    # "Leme" não pode casar com "Sem Complemento"
    assert _bairro("Avenida Dom Helder Camara, 5474, Sem Complemento, Cachambi, Rio De Janeiro/RJ") is None
    assert _bairro("Rua Gustavo Sampaio, 10 - Leme, Rio de Janeiro") == "Leme"
    assert _bairro("Rua Jardim Botânico, nº 568, Jardim Botânico, Rio de Janeiro/RJ") == "Jardim Botânico"


def test_endereco_fii():
    assert _log_num("Rua Nascimento Silva, nº 387, Ipanema") == ("Rua Nascimento Silva", 387)
    assert _log_num("Praia do Flamengo nº 154, Flamengo") == ("Praia do Flamengo", 154)
    assert _log_num("R. do Catete, 194 - Glória") == ("R. do Catete", 194)


def test_triagem_youtube():
    from garimpo.coletores.youtube import _preco, triagem
    aut = ["Botafogo", "Méier", "Copacabana"]
    todos = aut + ["Tijuca", "Cachambi", "Engenho de Dentro"]
    assert triagem("OPORTUNIDADE NA TIJUCA! APARTAMENTO 3 QUARTOS POR R$ 480 MIL", "à venda", aut, todos) is None
    assert triagem("À Venda | Apartamento | Engenho de Dentro", "perto do Méier", aut, todos) is None
    assert triagem("Bandidos quebraram parede no Méier", "furto", aut, todos) is None  # não é anúncio
    r = triagem("Apartamento à venda em Botafogo", "Rua Voluntários da Pátria, 300. R$ 790 mil", aut, todos)
    assert r == {"bairro": "Botafogo", "logradouro": "Rua Voluntários da Pátria", "numero": 300}
    assert _preco("R$ 480 MIL") == 480000 and _preco("R$1.700.000") == 1700000 and _preco("R$ 1,7 milhão") == 1700000


def test_triagem_youtube_outras_cidades_e_aluguel():
    from garimpo.coletores.youtube import _preco, triagem
    aut, todos = ["Flamengo", "Ipanema", "Gávea"], ["Flamengo", "Ipanema", "Gávea", "Barra da Tijuca", "Itanhangá"]
    assert triagem("Casa com 3 quartos à venda no Flamengo, Maricá/RJ", "", aut, todos) is None
    assert triagem("Barra da Tijuca | Casa à venda no Condomínio Nova Ipanema", "", aut, todos) is None
    assert triagem("Apartamento para alugar na Gávea", "venda não", aut, todos) is None
    assert _preco("R$ 12 mil") is None and _preco("GÁVEA - R$ 1.300.00062 m²") is None


def test_leitura_e_pontuacao():
    from garimpo.analise import ler_texto, pontuar, sinais_fraude
    r = ler_texto("Vendo cobertura 3 quartos + dependência, 2 suítes, 180m², terraço com vista mar, condomínio R$ 1.500, aceito proposta")
    assert r["quartos"] == 3 and r["dependencia"] and r["tipo"] == "cobertura" and r["area_anunciada"] == 180
    assert "terraço" in r["especiais"] and "vista" in r["especiais"] and r["condominio"] == 1500
    assert "aceita proposta" in r["sinais"]
    assert ler_texto("casa com terreno de 500 m2").get("area_terreno") == 500
    assert "area_anunciada" not in ler_texto("casa com terreno de 500 m2")
    # desconhecido não pontua: só a área conhecida
    s = pontuar({"area": 210}, None, None)
    assert s["nota"] == 20 and s["confianca"] == 0.2
    assert "pede pagamento antes da visita" in sinais_fraude("faça um pix antecipado para reservar", None, None, None)
