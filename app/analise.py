"""Regras de negócio da comparação de preços.

As funções aqui não dependem do banco: recebem listas de preços simples,
o que facilita os testes automatizados.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

SUBIU = "subiu"
BAIXOU = "baixou"
MANTEVE = "manteve"
NOVO = "novo"


@dataclass(frozen=True)
class PrecoSimples:
    fornecedor: str
    produto: str
    produto_chave: str
    preco: Decimal
    unidade: str | None = None


def comparar_precos(atual: Decimal, anterior: Decimal | None) -> dict:
    """Diz se o preço subiu, baixou, manteve ou é novo, com a variação."""
    if anterior is None:
        return {"status": NOVO, "anterior": None, "variacao": None, "variacao_pct": None}
    diferenca = atual - anterior
    if diferenca > 0:
        status = SUBIU
    elif diferenca < 0:
        status = BAIXOU
    else:
        status = MANTEVE
    percentual = (diferenca / anterior * 100).quantize(Decimal("0.01")) if anterior else None
    return {
        "status": status,
        "anterior": float(anterior),
        "variacao": float(diferenca),
        "variacao_pct": float(percentual) if percentual is not None else None,
    }


def _menor_preco(precos: dict[str, Decimal]) -> tuple[str, Decimal] | None:
    if not precos:
        return None
    fornecedor = min(precos, key=lambda nome: (precos[nome], nome))
    return fornecedor, precos[fornecedor]


def montar_comparativo(atuais: list[PrecoSimples], anteriores: list[PrecoSimples]) -> dict:
    """Monta a tabela comparativa entre fornecedores e com a análise anterior."""
    anteriores_por_chave: dict[str, dict[str, Decimal]] = {}
    for item in anteriores:
        anteriores_por_chave.setdefault(item.produto_chave, {})[item.fornecedor] = item.preco

    agrupados: dict[str, dict] = {}
    for item in atuais:
        grupo = agrupados.setdefault(
            item.produto_chave,
            {"produto": item.produto, "chave": item.produto_chave, "unidade": item.unidade, "precos": {}},
        )
        grupo["unidade"] = grupo["unidade"] or item.unidade
        grupo["precos"][item.fornecedor] = item.preco

    fornecedores = sorted({item.fornecedor for item in atuais})
    resumo = {SUBIU: 0, BAIXOU: 0, MANTEVE: 0, NOVO: 0}
    vitorias = dict.fromkeys(fornecedores, 0)
    produtos = []

    for chave in sorted(agrupados, key=lambda c: agrupados[c]["produto"].upper()):
        grupo = agrupados[chave]
        precos_anteriores = anteriores_por_chave.get(chave, {})

        por_fornecedor = {}
        for fornecedor, preco in grupo["precos"].items():
            comparacao = comparar_precos(preco, precos_anteriores.get(fornecedor))
            resumo[comparacao["status"]] += 1
            por_fornecedor[fornecedor] = {"preco": float(preco), **comparacao}

        melhor_fornecedor, melhor_preco = _menor_preco(grupo["precos"])
        vitorias[melhor_fornecedor] += 1
        maior_preco = max(grupo["precos"].values())
        anterior = _menor_preco(precos_anteriores)

        produtos.append({
            "produto": grupo["produto"],
            "chave": chave,
            "unidade": grupo["unidade"],
            "precos": por_fornecedor,
            "melhor": {"fornecedor": melhor_fornecedor, "preco": float(melhor_preco)},
            "economia": float(maior_preco - melhor_preco),
            "melhor_anterior": (
                {"fornecedor": anterior[0], "preco": float(anterior[1])} if anterior else None
            ),
            "comparacao_melhor": comparar_precos(melhor_preco, anterior[1] if anterior else None),
        })

    return {
        "fornecedores": fornecedores,
        "produtos": produtos,
        "resumo": {
            "total_produtos": len(produtos),
            "subiram": resumo[SUBIU],
            "baixaram": resumo[BAIXOU],
            "mantiveram": resumo[MANTEVE],
            "novos": resumo[NOVO],
            "melhor_preco_por_fornecedor": vitorias,
        },
    }
