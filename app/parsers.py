"""Leitura das tabelas de preço enviadas pelos fornecedores.

Formatos aceitos: PDF (tabela em texto), XLSX e CSV.
Cada formato é convertido em uma lista de linhas (lista de células) e
depois interpretado da mesma forma por ``interpretar_linhas``.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

# Palavras que identificam cada tipo de coluna no cabeçalho
COLUNAS_PRODUTO = ("PRODUTO", "DESCRICAO", "DESCR", "ITEM", "MERCADORIA", "NOME")
COLUNAS_REFERENCIA = ("REF", "CODIGO", "COD", "SKU")
COLUNAS_UNIDADE = ("UNIDADE", "UND", "UN", "UNID")
COLUNAS_PRECO = ("PRECO", "VALOR", "ATACADO", "VAREJO", "R$", "CUSTO", "UNITARIO")

# Em um PDF, palavras da mesma célula ficam separadas só por um espaço.
# Um espaço maior que esta fração da altura da letra indica nova coluna.
FATOR_SEPARACAO_COLUNAS = 0.55
TOLERANCIA_ALINHAMENTO = 8  # pontos


class ArquivoInvalidoError(ValueError):
    """O arquivo não pôde ser lido ou não contém uma tabela de preços."""


@dataclass
class ItemLido:
    produto: str
    preco: Decimal
    referencia: str | None = None
    unidade: str | None = None
    coluna_preco: str | None = None


def normalizar_texto(texto: str) -> str:
    """Remove acentos, deixa maiúsculo e junta espaços repetidos."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento).strip().upper()


def converter_preco(valor) -> Decimal | None:
    """Converte '32', '1.234,56', 'R$ 12,50' ou '12.50' em Decimal."""
    if valor is None:
        return None
    if isinstance(valor, (int, float, Decimal)):
        return Decimal(str(valor)).quantize(Decimal("0.01"))

    texto = re.sub(r"[^\d,.\-]", "", str(valor))
    if not re.search(r"\d", texto):
        return None
    if "," in texto and "." in texto:
        # o separador que aparece por último é o decimal
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        return Decimal(texto).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _tipo_coluna(nome: str) -> str | None:
    nome = normalizar_texto(nome)
    palavras = re.findall(r"[A-Z$]+", nome)
    if any(p.startswith(COLUNAS_PRODUTO) for p in palavras):
        return "produto"
    if any(p in COLUNAS_PRECO or p.startswith("PRECO") for p in palavras):
        return "preco"
    if any(p in COLUNAS_UNIDADE for p in palavras):
        return "unidade"
    if any(p in COLUNAS_REFERENCIA for p in palavras):
        return "referencia"
    return None


def _encontrar_cabecalho(linhas: list[list[str]]) -> tuple[int, dict[str, list[int]]]:
    for indice, linha in enumerate(linhas):
        tipos: dict[str, list[int]] = {}
        for coluna, celula in enumerate(linha):
            tipo = _tipo_coluna(str(celula or ""))
            if tipo:
                tipos.setdefault(tipo, []).append(coluna)
        if "produto" in tipos and "preco" in tipos:
            return indice, tipos
    raise ArquivoInvalidoError(
        "Não encontrei o cabeçalho da tabela. É preciso ter uma coluna de "
        "produto/descrição e pelo menos uma coluna de preço."
    )


def _celula(linha: list, coluna: int | None):
    if coluna is None or coluna >= len(linha):
        return None
    return linha[coluna]


def interpretar_linhas(linhas: list[list]) -> list[ItemLido]:
    """Transforma as linhas de uma tabela em itens com produto e preço.

    Quando há mais de uma coluna de preço (ex.: ATACADO e VAREJO), usa a
    primeira coluna que tiver valor — normalmente o preço de compra.
    """
    inicio, tipos = _encontrar_cabecalho(linhas)
    cabecalho = linhas[inicio]
    col_produto = tipos["produto"][0]
    col_ref = tipos.get("referencia", [None])[0]
    col_unidade = tipos.get("unidade", [None])[0]

    itens: list[ItemLido] = []
    for linha in linhas[inicio + 1:]:
        produto = str(_celula(linha, col_produto) or "").strip()
        if not produto:
            continue
        for col_preco in tipos["preco"]:
            preco = converter_preco(_celula(linha, col_preco))
            if preco is not None:
                break
        if preco is None:
            continue
        ref = _celula(linha, col_ref)
        unidade = _celula(linha, col_unidade)
        itens.append(
            ItemLido(
                produto=re.sub(r"\s+", " ", produto),
                preco=preco,
                referencia=str(ref).strip() if ref not in (None, "") else None,
                unidade=str(unidade).strip().upper() if unidade not in (None, "") else None,
                coluna_preco=str(cabecalho[col_preco]).strip(),
            )
        )
    if not itens:
        raise ArquivoInvalidoError("A tabela foi encontrada, mas nenhum produto com preço foi lido.")
    return itens


# ---------------------------------------------------------------- PDF
def _agrupar_em_celulas(palavras: list[dict]) -> list[dict]:
    """Junta palavras próximas na mesma linha em uma única célula."""
    celulas: list[dict] = []
    for palavra in sorted(palavras, key=lambda p: p["x0"]):
        limite = max(4.0, (palavra["bottom"] - palavra["top"]) * FATOR_SEPARACAO_COLUNAS)
        if celulas and palavra["x0"] - celulas[-1]["x1"] < limite:
            celulas[-1]["texto"] += " " + palavra["text"]
            celulas[-1]["x1"] = palavra["x1"]
        else:
            celulas.append({"texto": palavra["text"], "x0": palavra["x0"], "x1": palavra["x1"]})
    return celulas


def _linhas_do_pdf(conteudo: bytes) -> list[list[str]]:
    import pdfplumber

    linhas_texto: list[list[dict]] = []
    try:
        with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
            for pagina in pdf.pages:
                palavras = pagina.extract_words(keep_blank_chars=False, use_text_flow=False)
                linha_atual: list[dict] = []
                for palavra in sorted(palavras, key=lambda p: (p["top"], p["x0"])):
                    if linha_atual and abs(palavra["top"] - linha_atual[0]["top"]) > 3:
                        linhas_texto.append(_agrupar_em_celulas(linha_atual))
                        linha_atual = []
                    linha_atual.append(palavra)
                if linha_atual:
                    linhas_texto.append(_agrupar_em_celulas(linha_atual))
    except Exception as erro:  # pdfplumber lança vários tipos de erro
        raise ArquivoInvalidoError(f"Não foi possível ler o PDF: {erro}") from erro

    # Descobre a linha de cabeçalho para usar a posição das colunas
    textos = [[c["texto"] for c in linha] for linha in linhas_texto]
    inicio, _ = _encontrar_cabecalho(textos)
    colunas = linhas_texto[inicio]

    tabela = [textos[inicio]]
    for linha in linhas_texto[inicio + 1:]:
        nova = [""] * len(colunas)
        for celula in linha:
            # coloca a célula na coluna do cabeçalho mais próxima à esquerda
            posicao = max(
                (i for i, col in enumerate(colunas) if col["x0"] <= celula["x0"] + TOLERANCIA_ALINHAMENTO),
                default=0,
            )
            nova[posicao] = (nova[posicao] + " " + celula["texto"]).strip()
        tabela.append(nova)
    return tabela


# ---------------------------------------------------------------- XLSX / CSV
def _linhas_do_xlsx(conteudo: bytes) -> list[list]:
    from openpyxl import load_workbook

    try:
        planilha = load_workbook(io.BytesIO(conteudo), data_only=True, read_only=True).active
        return [list(linha) for linha in planilha.iter_rows(values_only=True)]
    except Exception as erro:
        raise ArquivoInvalidoError(f"Não foi possível ler a planilha: {erro}") from erro


def _linhas_do_csv(conteudo: bytes) -> list[list[str]]:
    for codificacao in ("utf-8-sig", "latin-1"):
        try:
            texto = conteudo.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialeto = csv.Sniffer().sniff(texto.splitlines()[0], delimiters=";,\t|")
    except (csv.Error, IndexError):
        dialeto = csv.excel
        dialeto.delimiter = ";"
    return [linha for linha in csv.reader(io.StringIO(texto), dialeto)]


def ler_arquivo(nome_arquivo: str, conteudo: bytes) -> list[ItemLido]:
    """Lê o arquivo do fornecedor e devolve os itens encontrados."""
    extensao = nome_arquivo.lower().rsplit(".", 1)[-1] if "." in nome_arquivo else ""
    if extensao == "pdf":
        linhas = _linhas_do_pdf(conteudo)
    elif extensao in ("xlsx", "xlsm"):
        linhas = _linhas_do_xlsx(conteudo)
    elif extensao in ("csv", "txt"):
        linhas = _linhas_do_csv(conteudo)
    else:
        raise ArquivoInvalidoError("Formato não suportado. Envie PDF, XLSX ou CSV.")
    return interpretar_linhas(linhas)
