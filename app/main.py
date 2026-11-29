"""API do Comparador de Preços de Fornecedores."""

from contextlib import asynccontextmanager
from datetime import timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analise import PrecoSimples, montar_comparativo
from app.database import Base, engine, obter_sessao
from app.models import Analise, Fornecedor, Preco
from app.parsers import ArquivoInvalidoError, ler_arquivo, normalizar_texto

PASTA_STATIC = Path(__file__).parent / "static"
TAMANHO_MAXIMO = 10 * 1024 * 1024  # 10 MB


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Comparador de Preços de Fornecedores", version="1.0.0", lifespan=ciclo_de_vida)
app.mount("/static", StaticFiles(directory=PASTA_STATIC), name="static")

SessaoDB = Annotated[Session, Depends(obter_sessao)]


class NovaAnalise(BaseModel):
    nome: str = Field(min_length=1, max_length=120)


def _buscar_analise(sessao: Session, analise_id: int) -> Analise:
    analise = sessao.get(Analise, analise_id)
    if analise is None:
        raise HTTPException(status_code=404, detail="Análise não encontrada")
    return analise


def _resumo_analise(sessao: Session, analise: Analise) -> dict:
    fornecedores = sessao.scalars(
        select(Fornecedor.nome)
        .join(Preco, Preco.fornecedor_id == Fornecedor.id)
        .where(Preco.analise_id == analise.id)
        .distinct()
        .order_by(Fornecedor.nome)
    ).all()
    total = sessao.scalar(select(func.count(Preco.id)).where(Preco.analise_id == analise.id))
    criada_em = analise.criada_em
    if criada_em.tzinfo is None:  # o SQLite não guarda o fuso horário
        criada_em = criada_em.replace(tzinfo=timezone.utc)
    return {
        "id": analise.id,
        "nome": analise.nome,
        "criada_em": criada_em.isoformat(),
        "fornecedores": list(fornecedores),
        "total_itens": total,
    }


def _precos_da_analise(sessao: Session, analise_id: int) -> list[PrecoSimples]:
    linhas = sessao.execute(
        select(Preco, Fornecedor.nome)
        .join(Fornecedor, Preco.fornecedor_id == Fornecedor.id)
        .where(Preco.analise_id == analise_id)
    ).all()
    return [
        PrecoSimples(
            fornecedor=nome,
            produto=preco.produto,
            produto_chave=preco.produto_chave,
            preco=preco.preco,
            unidade=preco.unidade,
        )
        for preco, nome in linhas
    ]


@app.get("/", include_in_schema=False)
def pagina_inicial():
    return FileResponse(PASTA_STATIC / "index.html")


@app.get("/api/health")
def saude():
    return {"status": "ok"}


@app.get("/api/analises")
def listar_analises(sessao: SessaoDB):
    analises = sessao.scalars(select(Analise).order_by(Analise.id.desc())).all()
    return [_resumo_analise(sessao, analise) for analise in analises]


@app.post("/api/analises", status_code=201)
def criar_analise(dados: NovaAnalise, sessao: SessaoDB):
    analise = Analise(nome=dados.nome.strip())
    sessao.add(analise)
    sessao.commit()
    return _resumo_analise(sessao, analise)


@app.delete("/api/analises/{analise_id}", status_code=204)
def excluir_analise(analise_id: int, sessao: SessaoDB):
    sessao.delete(_buscar_analise(sessao, analise_id))
    sessao.commit()


@app.post("/api/analises/{analise_id}/arquivos", status_code=201)
async def enviar_arquivo(
    analise_id: int,
    sessao: SessaoDB,
    fornecedor: Annotated[str, Form(min_length=1, max_length=120)],
    arquivo: Annotated[UploadFile, File()],
):
    """Recebe a tabela de um fornecedor e grava os preços na análise.

    Se o fornecedor já tinha enviado um arquivo nesta análise, os preços
    antigos dele são substituídos pelos novos.
    """
    analise = _buscar_analise(sessao, analise_id)
    conteudo = await arquivo.read()
    if len(conteudo) > TAMANHO_MAXIMO:
        raise HTTPException(status_code=413, detail="Arquivo maior que 10 MB")
    try:
        itens = ler_arquivo(arquivo.filename or "", conteudo)
    except ArquivoInvalidoError as erro:
        raise HTTPException(status_code=422, detail=str(erro)) from erro

    nome = " ".join(fornecedor.split())
    registro = sessao.scalar(select(Fornecedor).where(func.lower(Fornecedor.nome) == nome.lower()))
    if registro is None:
        registro = Fornecedor(nome=nome)
        sessao.add(registro)
        sessao.flush()

    for antigo in sessao.scalars(
        select(Preco).where(Preco.analise_id == analise.id, Preco.fornecedor_id == registro.id)
    ):
        sessao.delete(antigo)

    for item in itens:
        sessao.add(Preco(
            analise_id=analise.id,
            fornecedor_id=registro.id,
            produto=item.produto,
            produto_chave=normalizar_texto(item.produto),
            referencia=item.referencia,
            unidade=item.unidade,
            preco=item.preco,
            coluna_preco=item.coluna_preco,
            arquivo=arquivo.filename,
        ))
    sessao.commit()
    return {
        "fornecedor": registro.nome,
        "itens_importados": len(itens),
        "itens": [
            {"produto": i.produto, "preco": float(i.preco), "unidade": i.unidade, "coluna_preco": i.coluna_preco}
            for i in itens
        ],
    }


@app.get("/api/analises/{analise_id}/resultado")
def resultado_analise(analise_id: int, sessao: SessaoDB):
    """Comparativo entre fornecedores e com a análise imediatamente anterior."""
    analise = _buscar_analise(sessao, analise_id)
    anterior = sessao.scalar(
        select(Analise).where(Analise.id < analise.id).order_by(Analise.id.desc()).limit(1)
    )
    comparativo = montar_comparativo(
        _precos_da_analise(sessao, analise.id),
        _precos_da_analise(sessao, anterior.id) if anterior else [],
    )
    return {
        "analise": _resumo_analise(sessao, analise),
        "analise_anterior": _resumo_analise(sessao, anterior) if anterior else None,
        **comparativo,
    }
