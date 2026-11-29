# Comparador de Preços de Fornecedores

Sistema web que recebe as tabelas de preço de cada fornecedor (PDF, XLSX ou CSV),
mostra qual fornecedor tem o **menor preço de cada produto** e compara com a
**análise anterior**, indicando se o preço **subiu, baixou, manteve** ou é **novo**.

Projeto da disciplina de DevOps: aplicação conteinerizada com Docker / Docker Compose,
pipeline de CI no GitHub Actions e análise de qualidade com SonarQube Cloud.

## Como funciona

1. Crie uma **análise** (uma rodada de cotação, ex.: "Cotação dezembro").
2. Envie o arquivo de cada fornecedor informando o nome dele.
3. O sistema lê a tabela, encontra as colunas de produto e preço e monta o comparativo:
   - menor preço de cada produto (destacado em verde) e quanto se economiza em relação ao mais caro;
   - para cada fornecedor, se o preço subiu, baixou ou manteve em relação à análise anterior;
   - resumo: quantos preços subiram/baixaram e qual fornecedor foi mais vezes o mais barato.

Produtos de fornecedores diferentes são casados pelo nome (sem acentos e sem diferença
entre maiúsculas e minúsculas). Quando o arquivo tem mais de uma coluna de preço
(ex.: ATACADO e VAREJO, ou Preço KG e Preço Fardo), é usada a primeira.

A pasta `exemplos/` tem duas rodadas de arquivos de teste, no mesmo formato dos PDFs
de referência do professor (gerados por `scripts/gerar_exemplos.py`).

## Arquitetura

| Parte | Tecnologia |
|---|---|
| Backend / API | Python 3.12 + FastAPI |
| Leitura de arquivos | pdfplumber (PDF), openpyxl (XLSX), csv |
| Banco de dados | PostgreSQL 16 (no Docker Compose) / SQLite (testes) |
| Frontend | HTML + CSS + JavaScript, servido pela própria API |
| Contêineres | Dockerfile + docker-compose.yml (serviços `app` e `db`) |
| CI | GitHub Actions (`.github/workflows/ci.yml`) |
| Qualidade | SonarQube Cloud + relatório de cobertura dos testes |

```
app/
  main.py        rotas da API
  parsers.py     leitura de PDF / XLSX / CSV
  analise.py     regras de comparação (menor preço, subiu/baixou)
  models.py      tabelas do banco
  database.py    conexão com o banco
  static/        telas (index.html, app.js, style.css)
tests/           testes automatizados (pytest)
exemplos/        arquivos de fornecedores para testar
```

## Rodando com Docker (o que o professor vai avaliar)

Pré-requisito: Docker Desktop instalado e aberto.

```bash
cp .env.example .env      # só na primeira vez (troque a senha no .env)
docker compose up --build
```

A senha do banco fica no `.env`, que não vai para o GitHub.

Acesse <http://localhost:8000>. Para parar: `Ctrl+C` e depois `docker compose down`.
Para apagar também os dados do banco: `docker compose down -v`.

Só a imagem, sem o Compose (usa SQLite dentro do container):

```bash
docker build -t comparador-precos .
docker run -p 8000:8000 comparador-precos
```

Documentação automática da API: <http://localhost:8000/docs>

## Rodando sem Docker (desenvolvimento)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    |    Linux/Mac: source .venv/bin/activate
pip install --require-hashes --only-binary :all: -r requirements-dev.lock
uvicorn app.main:app --reload
```

Testes: `pytest --cov=app`

## Dependências

`requirements.txt` e `requirements-dev.txt` listam as bibliotecas usadas. Os arquivos
`.lock` têm as versões exatas com hash (gerados com
`uv pip compile requirements.txt --python-version 3.12 --generate-hashes -o requirements.lock`),
então o Docker e a pipeline instalam sempre os mesmos pacotes, verificados.

## Pipeline de CI

O arquivo `.github/workflows/ci.yml` roda a cada `push` e `pull_request` na branch `main`:

1. **Checkout** do código-fonte
2. **Configuração do ambiente** (Python 3.12 e dependências)
3. **Testes** automatizados com relatório de cobertura
4. **Build** da imagem Docker
5. **Smoke test**: sobe o container e verifica `/api/health`
6. **Análise do código no SonarQube Cloud** (com a cobertura dos testes)

## Configurando o SonarQube Cloud

1. Entre em <https://sonarcloud.io> com sua conta do GitHub.
2. **+ → Analyze new project**, escolha a organização e o repositório.
3. Em **Administration → Analysis Method**, **desligue a "Automatic Analysis"**
   (senão ela briga com a análise feita pela pipeline).
4. Escolha **With GitHub Actions**: o site mostra um `SONAR_TOKEN`.
   No GitHub: **Settings → Secrets and variables → Actions → New repository secret**,
   nome `SONAR_TOKEN`, cole o valor.
5. Em **Information** do projeto no Sonar, copie a *Organization Key* e a *Project Key*
   e coloque em `sonar-project.properties`.
6. Faça um commit e push: a pipeline roda e o resultado aparece no SonarQube Cloud.
