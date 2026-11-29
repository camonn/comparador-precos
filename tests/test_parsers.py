from decimal import Decimal
from pathlib import Path

import pytest

from app.parsers import ArquivoInvalidoError, converter_preco, interpretar_linhas, ler_arquivo, normalizar_texto

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("32", Decimal("32.00")),
        ("35,50", Decimal("35.50")),
        ("R$ 1.234,56", Decimal("1234.56")),
        ("1,234.56", Decimal("1234.56")),
        ("12.5", Decimal("12.50")),
        (78, Decimal("78.00")),
        (12.3, Decimal("12.30")),
        ("", None),
        ("abc", None),
        (None, None),
    ],
)
def test_converter_preco(entrada, esperado):
    assert converter_preco(entrada) == esperado


def test_normalizar_texto_remove_acentos_e_espacos():
    assert normalizar_texto("  Açúcar   de coco ") == "ACUCAR DE COCO"


def test_interpretar_linhas_com_duas_colunas_de_preco_usa_a_primeira():
    linhas = [
        ["Descrição", "ATACADO", "VAREJO"],
        ["ACUCAR DE COCO", "30", "33"],
        ["", "", ""],
        ["SEM PRECO", "", ""],
    ]
    itens = interpretar_linhas(linhas)
    assert len(itens) == 1
    assert itens[0].preco == Decimal("30.00")
    assert itens[0].coluna_preco == "ATACADO"


def test_interpretar_linhas_sem_cabecalho_gera_erro():
    with pytest.raises(ArquivoInvalidoError):
        interpretar_linhas([["a", "b"], ["c", "d"]])


def test_interpretar_linhas_sem_itens_gera_erro():
    with pytest.raises(ArquivoInvalidoError):
        interpretar_linhas([["Produto", "Preço"], ["", ""]])


def test_ler_pdf_fornecedor_1():
    caminho = EXEMPLOS / "rodada1_Fornecedor_1.pdf"
    itens = ler_arquivo(caminho.name, caminho.read_bytes())
    assert [(i.referencia, i.produto, i.unidade, i.preco) for i in itens] == [
        ("1076", "ACUCAR DE COCO", "KG", Decimal("32.00")),
        ("1077", "DOCANTE STEVIA COLOR ANDINA 40G", "UN", Decimal("78.00")),
    ]


def test_ler_pdf_fornecedor_2():
    caminho = EXEMPLOS / "rodada2_Fornecedor_2.pdf"
    itens = ler_arquivo(caminho.name, caminho.read_bytes())
    assert {i.produto: i.preco for i in itens} == {
        "ACUCAR DE COCO": Decimal("30.00"),
        "DOCANTE STEVIA COLOR ANDINA 40G": Decimal("74.90"),
        "FARINHA DE AMENDOAS": Decimal("92.00"),
    }


def test_ler_csv():
    conteudo = "Codigo;Produto;Unidade;Preço\nA1;Açúcar de Coco;KG;31,20\n".encode("latin-1")
    itens = ler_arquivo("tabela.csv", conteudo)
    assert itens[0].produto == "Açúcar de Coco"
    assert itens[0].preco == Decimal("31.20")


def test_ler_xlsx(tmp_path):
    from openpyxl import Workbook

    planilha = Workbook()
    aba = planilha.active
    aba.append(["Tabela de preços - Fornecedor X"])
    aba.append(["Produto", "Valor"])
    aba.append(["Farinha de Amêndoas", 88.5])
    arquivo = tmp_path / "tabela.xlsx"
    planilha.save(arquivo)

    itens = ler_arquivo("tabela.xlsx", arquivo.read_bytes())
    assert itens[0].preco == Decimal("88.50")


def test_formato_nao_suportado():
    with pytest.raises(ArquivoInvalidoError):
        ler_arquivo("foto.png", b"123")


def test_pdf_corrompido():
    with pytest.raises(ArquivoInvalidoError):
        ler_arquivo("quebrado.pdf", b"isso nao e um pdf")
