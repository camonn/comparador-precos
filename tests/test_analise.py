from decimal import Decimal

from app.analise import PrecoSimples, comparar_precos, montar_comparativo


def preco(fornecedor, produto, valor):
    return PrecoSimples(fornecedor, produto, produto.upper(), Decimal(valor), "KG")


def test_comparar_precos_subiu():
    resultado = comparar_precos(Decimal("35.50"), Decimal("32"))
    assert resultado["status"] == "subiu"
    assert resultado["variacao"] == 3.5
    assert resultado["variacao_pct"] == 10.94


def test_comparar_precos_baixou_manteve_novo():
    assert comparar_precos(Decimal("30"), Decimal("32"))["status"] == "baixou"
    assert comparar_precos(Decimal("32"), Decimal("32"))["status"] == "manteve"
    assert comparar_precos(Decimal("32"), None)["status"] == "novo"


def test_comparar_com_preco_anterior_zero_nao_quebra():
    assert comparar_precos(Decimal("5"), Decimal("0"))["variacao_pct"] is None


def test_montar_comparativo_escolhe_menor_preco_e_compara_com_anterior():
    anteriores = [preco("F1", "Acucar de coco", "32"), preco("F2", "Acucar de coco", "32")]
    atuais = [
        preco("F1", "Acucar de coco", "35.50"),
        preco("F2", "Acucar de coco", "30"),
        preco("F2", "Farinha", "92"),
    ]

    resultado = montar_comparativo(atuais, anteriores)

    assert resultado["fornecedores"] == ["F1", "F2"]
    acucar = resultado["produtos"][0]
    assert acucar["melhor"] == {"fornecedor": "F2", "preco": 30.0}
    assert acucar["economia"] == 5.5
    assert acucar["precos"]["F1"]["status"] == "subiu"
    assert acucar["precos"]["F2"]["status"] == "baixou"
    assert acucar["comparacao_melhor"]["status"] == "baixou"

    farinha = resultado["produtos"][1]
    assert farinha["melhor_anterior"] is None
    assert farinha["comparacao_melhor"]["status"] == "novo"

    assert resultado["resumo"] == {
        "total_produtos": 2,
        "subiram": 1,
        "baixaram": 1,
        "mantiveram": 0,
        "novos": 1,
        "melhor_preco_por_fornecedor": {"F1": 0, "F2": 2},
    }


def test_montar_comparativo_vazio():
    resultado = montar_comparativo([], [])
    assert resultado["produtos"] == []
    assert resultado["resumo"]["total_produtos"] == 0
