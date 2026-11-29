from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _agora() -> datetime:
    return datetime.now(timezone.utc)


class Fornecedor(Base):
    __tablename__ = "fornecedores"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), unique=True)


class Analise(Base):
    """Uma rodada de cotação: o conjunto de tabelas recebidas em uma data."""

    __tablename__ = "analises"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    criada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_agora)

    precos: Mapped[list["Preco"]] = relationship(
        back_populates="analise", cascade="all, delete-orphan"
    )


class Preco(Base):
    __tablename__ = "precos"

    id: Mapped[int] = mapped_column(primary_key=True)
    analise_id: Mapped[int] = mapped_column(ForeignKey("analises.id", ondelete="CASCADE"), index=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("fornecedores.id"), index=True)
    produto: Mapped[str] = mapped_column(String(255))
    produto_chave: Mapped[str] = mapped_column(String(255), index=True)
    referencia: Mapped[str | None] = mapped_column(String(60))
    unidade: Mapped[str | None] = mapped_column(String(20))
    preco: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    coluna_preco: Mapped[str | None] = mapped_column(String(60))
    arquivo: Mapped[str | None] = mapped_column(String(255))

    analise: Mapped[Analise] = relationship(back_populates="precos")
    fornecedor: Mapped[Fornecedor] = relationship()
