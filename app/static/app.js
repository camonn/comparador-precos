const estado = { analises: [], selecionada: null };

const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const percentual = (valor) => Math.abs(valor).toLocaleString("pt-BR", { maximumFractionDigits: 2 });
const $ = (id) => document.getElementById(id);

async function api(caminho, opcoes = {}) {
  const resposta = await fetch(caminho, opcoes);
  if (resposta.status === 204) return null;
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    const detalhe = Array.isArray(dados.detail) ? dados.detail.map((d) => d.msg).join("; ") : dados.detail;
    throw new Error(detalhe || "Erro inesperado");
  }
  return dados;
}

function escapar(texto) {
  const div = document.createElement("div");
  div.textContent = texto ?? "";
  return div.innerHTML;
}

function seloVariacao(item) {
  if (!item || !item.status) return "";
  const textos = {
    subiu: `▲ ${percentual(item.variacao_pct)}% (antes ${moeda.format(item.anterior)})`,
    baixou: `▼ ${percentual(item.variacao_pct)}% (antes ${moeda.format(item.anterior)})`,
    manteve: "= Manteve",
    novo: "Novo",
  };
  return `<span class="selo ${item.status}">${textos[item.status]}</span>`;
}

async function carregarAnalises() {
  estado.analises = await api("/api/analises");
  const lista = $("lista-analises");
  lista.innerHTML = estado.analises
    .map((a) => `
      <li data-id="${a.id}" class="${a.id === estado.selecionada ? "ativa" : ""}">
        <strong>${escapar(a.nome)}</strong>
        <small>${new Date(a.criada_em).toLocaleString("pt-BR")} · ${a.fornecedores.length} fornecedor(es)</small>
      </li>`)
    .join("");
  lista.querySelectorAll("li").forEach((li) =>
    li.addEventListener("click", () => selecionarAnalise(Number(li.dataset.id)))
  );
}

async function selecionarAnalise(id) {
  estado.selecionada = id;
  $("vazio").hidden = true;
  $("detalhe").hidden = false;
  $("mensagem").textContent = "";
  await Promise.all([carregarAnalises(), carregarResultado()]);
}

async function carregarResultado() {
  const dados = await api(`/api/analises/${estado.selecionada}/resultado`);
  $("titulo-analise").textContent = dados.analise.nome;
  $("info-anterior").textContent = dados.analise_anterior
    ? `Comparando com a análise anterior: "${dados.analise_anterior.nome}".`
    : "Esta é a primeira análise — ainda não há preços anteriores para comparar.";
  desenharResumo(dados);
  desenharTabela(dados);
}

function desenharResumo({ resumo, fornecedores }) {
  const lider = Object.entries(resumo.melhor_preco_por_fornecedor).sort((a, b) => b[1] - a[1])[0];
  const cartoes = [
    ["Produtos", resumo.total_produtos],
    ["Fornecedores", fornecedores.length],
    ["Preços que subiram", resumo.subiram],
    ["Preços que baixaram", resumo.baixaram],
    ["Preços mantidos", resumo.mantiveram],
    ["Mais vezes o mais barato", lider ? `${escapar(lider[0])} (${lider[1]})` : "—", "texto"],
  ];
  $("resumo").innerHTML = cartoes
    .map(([rotulo, valor, classe = ""]) =>
      `<div class="indicador ${classe}"><strong>${valor}</strong><span>${rotulo}</span></div>`)
    .join("");
}

function desenharTabela({ fornecedores, produtos }) {
  const tabela = $("tabela");
  if (!produtos.length) {
    tabela.innerHTML = `<thead><tr><th scope="col">Produto</th></tr></thead><tbody><tr><td class="vazio-celula">Nenhuma tabela enviada ainda nesta análise.</td></tr></tbody>`;
    return;
  }
  const cabecalho = `
    <tr>
      <th scope="col">Produto</th><th scope="col">Un.</th>
      ${fornecedores.map((f) => `<th scope="col" class="numero">${escapar(f)}</th>`).join("")}
      <th scope="col">Melhor opção</th>
      <th scope="col" class="numero">Economia</th>
    </tr>`;
  const linhas = produtos.map((p) => {
    const colunas = fornecedores.map((f) => {
      const item = p.precos[f];
      if (!item) return `<td class="numero vazio-celula">—</td>`;
      const ehMelhor = p.melhor.fornecedor === f || item.preco === p.melhor.preco;
      return `<td class="numero ${ehMelhor ? "melhor-celula" : ""}">
        <span class="valor">${moeda.format(item.preco)}</span>${seloVariacao(item)}</td>`;
    }).join("");
    return `
      <tr>
        <td>${escapar(p.produto)}</td>
        <td>${escapar(p.unidade || "")}</td>
        ${colunas}
        <td><strong>${escapar(p.melhor.fornecedor)}</strong><br>${moeda.format(p.melhor.preco)}
          ${p.melhor_anterior ? seloVariacao(p.comparacao_melhor) : ""}</td>
        <td class="numero">${moeda.format(p.economia)}</td>
      </tr>`;
  }).join("");
  tabela.innerHTML = `<thead>${cabecalho}</thead><tbody>${linhas}</tbody>`;
}

$("form-analise").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const nome = $("nome-analise").value.trim();
  if (!nome) return;
  const analise = await api("/api/analises", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome }),
  });
  $("nome-analise").value = "";
  await selecionarAnalise(analise.id);
});

$("form-arquivo").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const mensagem = $("mensagem");
  const formulario = new FormData();
  formulario.append("fornecedor", $("fornecedor").value.trim());
  formulario.append("arquivo", $("arquivo").files[0]);
  mensagem.className = "mensagem";
  mensagem.textContent = "Lendo arquivo...";
  try {
    const resultado = await api(`/api/analises/${estado.selecionada}/arquivos`, {
      method: "POST",
      body: formulario,
    });
    mensagem.className = "mensagem ok";
    mensagem.textContent = `${resultado.itens_importados} produto(s) importado(s) de ${resultado.fornecedor}.`;
    evento.target.reset();
    await Promise.all([carregarAnalises(), carregarResultado()]);
  } catch (erro) {
    mensagem.className = "mensagem erro";
    mensagem.textContent = erro.message;
  }
});

$("btn-excluir").addEventListener("click", async () => {
  if (!confirm("Excluir esta análise e todos os preços dela?")) return;
  await api(`/api/analises/${estado.selecionada}`, { method: "DELETE" });
  estado.selecionada = null;
  $("detalhe").hidden = true;
  $("vazio").hidden = false;
  await carregarAnalises();
});

carregarAnalises().catch((erro) => {
  $("lista-analises").innerHTML = `<li>Erro ao carregar análises: ${escapar(erro.message)}</li>`;
});
