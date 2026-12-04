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
