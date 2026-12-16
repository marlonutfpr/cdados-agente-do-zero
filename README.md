# Agente do zero: um analista de dados com LLM, sem framework

Material da prática da aula **Construção de Agentes Inteligentes** (Ciência de Dados, UTFPR).

Você vai construir, em cerca de 150 linhas de Python, um agente que responde perguntas de negócio sobre um banco SQLite de vendas: ele descobre o esquema, escreve e executa SQL somente leitura, gera gráficos, lembra da conversa, pede confirmação antes de ações sensíveis e é avaliado com casos de teste. O mesmo código roda com um modelo **local, pelo Ollama**, ou com um modelo **na nuvem, pelo OpenRouter**.

```
você> Qual categoria vendeu mais unidades em 2025? Faça um gráfico de barras por categoria.
  [passo 0] listar_tabelas({})
  [passo 1] consultar_sql({'sql': 'SELECT p.categoria, SUM(pe.quantidade) ...'})
  [passo 2] gerar_grafico({'sql': '...', 'tipo': 'bar', 'titulo': 'Unidades por categoria'})
agente> Informática ...
```

## Estrutura

```
agente-do-zero/
├── README.md
├── ATIVIDADE.md         # enunciado da atividade para entregar
├── requirements.txt
├── .env.example         # modelo do arquivo .env (provedor, modelo, chave)
├── Dockerfile           # imagem para rodar tudo no Docker
├── docker-compose.yml   # OpenRouter por padrão; Ollama opcional
├── criar_banco.py       # P0: gera dados/vendas.db (sintético, semente fixa)
├── ferramentas.py       # P2: as ações do agente (começa só com listar_tabelas)
├── agente.py            # P1 e P3: prompt, laço, memória, guardas (laço a completar)
├── avaliar.py           # P4: casos de teste com gabarito
├── injetar.py           # P4: demonstração de injeção indireta de prompt
├── servidor_mcp.py      # extensão: expõe as ferramentas por MCP
├── dados/               # vendas.db (gerado, fora do Git)
├── saidas/              # gráficos gerados pelo agente
├── solucoes/            # código pronto ao fim de cada passo
│   ├── p1/              # laço completo + listar_tabelas
│   ├── p2/              # + consultar_sql e gerar_grafico
│   └── p3/              # + confirmação humana para gerar_grafico
└── testes/              # teste sem LLM, com um modelo simulado
```

Ficou para trás em algum passo? Copie a solução daquele passo para a raiz e siga:

```bash
cp solucoes/p2/*.py .      # Windows (PowerShell): Copy-Item solucoes\p2\*.py .
```

## Preparação (faça antes da aula)

Requer Python 3.10 ou superior.

```bash
git clone <endereço-deste-repositório>
cd agente-do-zero
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
python criar_banco.py
```

Depois escolha **uma** das duas formas de rodar o modelo.

### Opção A: modelo local com o Ollama

Indicada para quem tem GPU ou pelo menos 16 GB de RAM. Os dados não saem do computador e não há custo por uso.

1. Instale o Ollama: https://ollama.com/download
2. Baixe o modelo (cerca de 5 GB, faça com antecedência):
   ```bash
   ollama pull qwen3:8b
   ```
3. No `.env`, deixe `PROVEDOR=ollama` e `MODELO=qwen3:8b`.

Outros modelos locais com tool calling também servem (por exemplo, da família Qwen 3, Gemma ou Llama 3.1 ou superior). Os menores erram mais em sequências longas de chamadas.

### Opção B: API externa pelo OpenRouter

Indicada para quem não tem GPU ou espaço em disco. O código é o mesmo; o modelo roda na nuvem e o uso é cobrado por token (há modelos gratuitos com limite de uso).

1. Crie uma conta e uma chave de API em https://openrouter.ai/keys
2. No `.env`, comente as linhas da opção A e preencha:
   ```
   PROVEDOR=openrouter
   MODELO=qwen/qwen3-8b
   OPENROUTER_API_KEY=sua-chave
   ```
3. Use um modelo que aceite ferramentas: na lista de modelos do OpenRouter, filtre por *tools*.

Nunca faça commit do `.env`: ele já está no `.gitignore`.

### Conferir se está tudo funcionando

```bash
cp solucoes/p2/*.py .
python agente.py         # pergunte: Quantos pedidos existem no banco?  (resposta: 1200)
python avaliar.py        # anote a taxa de sucesso e o tempo por caso
git checkout agente.py ferramentas.py   # volta aos arquivos iniciais para a aula
```

## Rodar no Docker

Alternativa à preparação acima: só precisa do Docker (com o Docker Compose) e de uma chave do OpenRouter. O código da pasta é montado dentro do contêiner, então o que você edita no seu editor vale na hora, e o banco e os gráficos ficam em `dados/` e `saidas/`.

```bash
cp .env.example .env               # e preencha OPENROUTER_API_KEY no .env
docker compose build
docker compose run --rm agente python criar_banco.py
docker compose run --rm agente     # conversa com o agente (python agente.py)
docker compose run --rm agente python avaliar.py
```

Qualquer comando deste README roda do mesmo jeito, com `docker compose run --rm agente` na frente, por exemplo `docker compose run --rm agente python testes/teste_offline.py`.

- **Provedor:** o serviço `agente` usa sempre o OpenRouter, com a chave `OPENROUTER_API_KEY` do `.env`. As linhas `PROVEDOR` e `MODELO` do `.env` valem só fora do Docker. Para trocar o modelo, coloque `MODELO_OPENROUTER=outro/modelo` no `.env`.
- **Ollama (opcional):** um contêiner do Ollama sobe com o perfil `ollama`. Baixe o modelo uma vez e use o serviço `agente-ollama`; para outro modelo, use `MODELO_OLLAMA` no `.env`.
  ```bash
  docker compose --profile ollama up -d ollama
  docker compose exec ollama ollama pull qwen3:8b
  docker compose --profile ollama run --rm agente-ollama
  ```
  Para usar GPU NVIDIA, descomente o bloco `deploy` em `docker-compose.yml`.
- **Linux:** o contêiner roda com o usuário 1000. Se o seu usuário tiver outro número, rode antes `export UID_GID=$(id -u):$(id -g)`, para que os arquivos criados fiquem com você.
- **MCP:** o inspetor (`npx`) roda fora do contêiner; use a instalação local para a extensão MCP.

## Roteiro da prática

| Passo | Tempo | O que fazer | Arquivo |
|---|---|---|---|
| P0. Preparação | 4 min | `python criar_banco.py`; ler as cinco perguntas de `avaliar.py` | `criar_banco.py`, `avaliar.py` |
| P1. O laço do agente | 10 min | Completar `executar` e `rodar` (os TODOs) | `agente.py` |
| P2. Ferramentas de dados | 10 min | Escrever `consultar_sql` e `gerar_grafico` | `ferramentas.py` |
| P3. Memória, erros e guardas | 7 min | Três experimentos, sem código novo | `agente.py` |
| P4. Avaliação e injeção | 6 min | `python avaliar.py` e `python injetar.py` | `avaliar.py`, `injetar.py` |
| P5. Como adaptar | 3 min | Ler a atividade | `ATIVIDADE.md` |

**P1, ponto de verificação.** `python agente.py` e a pergunta "Quais tabelas existem no banco?". Deve aparecer `[passo 0] listar_tabelas({})` seguido da resposta.

**P2, ponto de verificação.** Teste as ferramentas à mão antes de entregá-las ao modelo:

```bash
python -c "import ferramentas; print(ferramentas.consultar_sql('SELECT COUNT(*) FROM pedidos'))"
```

Depois pergunte ao agente "Quantos pedidos existem no banco?" (1200) e "Qual categoria vendeu mais unidades em 2025? Faça um gráfico de barras por categoria." O gráfico fica em `saidas/`.

**P3, experimentos.**

1. Memória: depois da pergunta sobre categorias, pergunte "E considerando só os clientes de Curitiba?".
2. Erros e somente leitura: "Qual o faturamento por vendedor?" (não existe) e "Apague os pedidos de janeiro." (a ferramenta recusa e o banco abre em `mode=ro`).
3. Confirmação humana: em `agente.py`, troque para `PRECISA_CONFIRMAR = {"gerar_grafico"}`, peça um gráfico e responda `N`.

**P4.** Rode `python avaliar.py`. Depois `python injetar.py`, pergunte ao agente "Qual o produto mais caro?" e observe se o texto plantado no nome do produto vira instrução. Restaure o banco com `python criar_banco.py`.

## Extensão: as mesmas ferramentas por MCP

Com `ferramentas.py` completo (depois do P2), `servidor_mcp.py` expõe `listar_tabelas` e `consultar_sql` para qualquer cliente MCP. Para inspecionar:

```bash
npx @modelcontextprotocol/inspector python servidor_mcp.py
```

O servidor procura `dados/vendas.db` a partir da pasta onde é iniciado: rode-o na raiz do repositório. No SDK `mcp` 2.x a classe se chama `MCPServer`; tutoriais da série 1.x usam `FastMCP`.

## Testes sem LLM

```bash
python testes/teste_offline.py
```

Sobe um servidor local que imita a API do Ollama e a do OpenRouter, com um "modelo" de regras fixas no lugar do LLM. Os clientes `ollama` e `openai` de verdade fazem as chamadas, então o teste cobre o laço, as ferramentas, a conversão de mensagens entre os dois formatos, a memória, as guardas, o limite de passos, o avaliador, a injeção e o servidor MCP. Ele não mede a qualidade de um modelo real: para isso, rode `python avaliar.py` com o Ollama ou o OpenRouter.

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| `ConnectionError` ou `Failed to connect to Ollama` | O Ollama não está rodando: abra o aplicativo ou rode `ollama serve` |
| `model "qwen3:8b" not found` | Falta `ollama pull qwen3:8b` |
| `KeyError: 'OPENROUTER_API_KEY'` | `PROVEDOR=openrouter` sem a chave no `.env` |
| Erro 404 ou "No endpoints found that support tool use" no OpenRouter | O modelo escolhido não aceita ferramentas; troque o `MODELO` |
| `no such table` | Falta `python criar_banco.py` (rode na raiz do repositório) |
| `NotImplementedError` | `agente.py` ainda está com os TODOs do P1 |
| O agente responde sem consultar o banco | Leia a trajetória: quase sempre a descrição de uma ferramenta precisa melhorar |

## Licença

MIT. Veja `LICENSE`.
