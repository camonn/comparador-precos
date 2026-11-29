from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


@pytest.fixture()
def cliente():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as cliente_teste:
        yield cliente_teste
    Base.metadata.drop_all(bind=engine)


def enviar(cliente, analise_id, fornecedor, arquivo):
    caminho = EXEMPLOS / arquivo
    with caminho.open("rb") as conteudo:
        return cliente.post(
            f"/api/analises/{analise_id}/arquivos",
            data={"fornecedor": fornecedor},
            files={"arquivo": (caminho.name, conteudo)},
        )


def test_health_e_pagina_inicial(cliente):
    assert cliente.get("/api/health").json() == {"status": "ok"}
    assert "Comparador" in cliente.get("/").text


def test_fluxo_completo_com_duas_rodadas(cliente):
    rodada1 = cliente.post("/api/analises", json={"nome": "Cotação novembro"}).json()
    assert enviar(cliente, rodada1["id"], "Fornecedor 1", "rodada1_Fornecedor_1.pdf").status_code == 201
    assert enviar(cliente, rodada1["id"], "Fornecedor 2", "rodada1_Fornecedor_2.pdf").status_code == 201

    rodada2 = cliente.post("/api/analises", json={"nome": "Cotação dezembro"}).json()
    enviar(cliente, rodada2["id"], "Fornecedor 1", "rodada2_Fornecedor_1.pdf")
    enviar(cliente, rodada2["id"], "Fornecedor 2", "rodada2_Fornecedor_2.pdf")
    resposta = enviar(cliente, rodada2["id"], "Fornecedor 3", "rodada2_Fornecedor_3.csv")
    assert resposta.json()["itens_importados"] == 2

    resultado = cliente.get(f"/api/analises/{rodada2['id']}/resultado").json()
    assert resultado["analise_anterior"]["nome"] == "Cotação novembro"
    assert resultado["fornecedores"] == ["Fornecedor 1", "Fornecedor 2", "Fornecedor 3"]

    acucar = next(p for p in resultado["produtos"] if p["chave"] == "ACUCAR DE COCO")
    assert acucar["melhor"] == {"fornecedor": "Fornecedor 2", "preco": 30.0}
    assert acucar["precos"]["Fornecedor 1"]["status"] == "subiu"
    assert acucar["precos"]["Fornecedor 3"]["status"] == "novo"

    lista = cliente.get("/api/analises").json()
    assert [a["nome"] for a in lista] == ["Cotação dezembro", "Cotação novembro"]


def test_reenviar_fornecedor_substitui_precos(cliente):
    analise = cliente.post("/api/analises", json={"nome": "Teste"}).json()
    enviar(cliente, analise["id"], "Fornecedor 1", "rodada1_Fornecedor_1.pdf")
    enviar(cliente, analise["id"], "fornecedor 1", "rodada2_Fornecedor_1.pdf")
    resultado = cliente.get(f"/api/analises/{analise['id']}/resultado").json()
    assert resultado["fornecedores"] == ["Fornecedor 1"]
    assert resultado["resumo"]["total_produtos"] == 3


def test_arquivo_invalido_retorna_422(cliente):
    analise = cliente.post("/api/analises", json={"nome": "Teste"}).json()
    resposta = cliente.post(
        f"/api/analises/{analise['id']}/arquivos",
        data={"fornecedor": "X"},
        files={"arquivo": ("foto.png", b"123")},
    )
    assert resposta.status_code == 422


def test_analise_inexistente_e_exclusao(cliente):
    assert cliente.get("/api/analises/999/resultado").status_code == 404
    analise = cliente.post("/api/analises", json={"nome": "Apagar"}).json()
    assert cliente.delete(f"/api/analises/{analise['id']}").status_code == 204
    assert cliente.get("/api/analises").json() == []
