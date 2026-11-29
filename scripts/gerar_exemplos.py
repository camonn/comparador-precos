"""Gera arquivos de exemplo parecidos com os PDFs enviados pelo professor.

Uso:  python scripts/gerar_exemplos.py
Cria a pasta ``exemplos/`` com duas rodadas de cotação, para testar a
comparação entre a análise anterior e a atual.
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

PASTA = Path(__file__).resolve().parent.parent / "exemplos"


def gerar_pdf(caminho: Path, colunas: list[tuple[str, int]], linhas: list[list[str]]) -> None:
    pdf = canvas.Canvas(str(caminho), pagesize=A4)
    pdf.setFont("Helvetica", 9)
    y = A4[1] - 60
    for linha in [[nome for nome, _ in colunas]] + linhas:
        for (_, x), texto in zip(colunas, linha):
            pdf.drawString(x, y, texto)
        y -= 14
    pdf.save()


def main() -> None:
    PASTA.mkdir(exist_ok=True)
    col_f1 = [("Ref. Interna", 40), ("Produto", 150), ("Unidade", 360), ("Preço KG", 405), ("Preço Fardo", 455)]
    col_f2 = [("Descrição", 40), ("ATACADO", 270), ("VAREJO", 370)]

    # Rodada 1 (igual aos PDFs de referência)
    gerar_pdf(PASTA / "rodada1_Fornecedor_1.pdf", col_f1, [
        ["1076", "ACUCAR DE COCO", "KG", "32", "32"],
        ["1077", "DOCANTE STEVIA COLOR ANDINA 40G", "UN", "78", "78"],
    ])
    gerar_pdf(PASTA / "rodada1_Fornecedor_2.pdf", col_f2, [
        ["ACUCAR DE COCO", "32", "32"],
        ["DOCANTE STEVIA COLOR ANDINA 40G", "78", "78"],
    ])

    # Rodada 2: preços mudaram para demonstrar subiu / baixou / manteve
    gerar_pdf(PASTA / "rodada2_Fornecedor_1.pdf", col_f1, [
        ["1076", "ACUCAR DE COCO", "KG", "35,50", "35,50"],
        ["1077", "DOCANTE STEVIA COLOR ANDINA 40G", "UN", "78", "78"],
        ["1080", "FARINHA DE AMENDOAS", "KG", "89,90", "89,90"],
    ])
    gerar_pdf(PASTA / "rodada2_Fornecedor_2.pdf", col_f2, [
        ["ACUCAR DE COCO", "30", "33"],
        ["DOCANTE STEVIA COLOR ANDINA 40G", "74,90", "80"],
        ["FARINHA DE AMENDOAS", "92", "95"],
    ])

    # Um CSV para mostrar que outros formatos também funcionam
    (PASTA / "rodada2_Fornecedor_3.csv").write_text(
        "Codigo;Produto;Unidade;Preço\n"
        "A1;Açúcar de Coco;KG;31,20\n"
        "A2;Farinha de Amêndoas;KG;87,00\n",
        encoding="utf-8",
    )
    print(f"Arquivos gerados em {PASTA}")


if __name__ == "__main__":
    main()
