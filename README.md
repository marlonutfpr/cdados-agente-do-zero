# Assistente de Vendas: um agente de dados com LLM, sem framework

Um assistente que responde perguntas de negócio sobre um banco de vendas, em linguagem natural. Ele descobre o esquema do banco, escreve e executa SQL somente leitura, gera gráficos, lembra da conversa e mostra, em cada resposta, as consultas que a sustentam.

O agente cabe em cerca de 100 linhas de Python, sem LangChain nem outro framework, e roda com um modelo **na nuvem, pelo OpenRouter**, ou **local, pelo Ollama**. Há três formas de usar: uma **interface web**, o **terminal** e um **servidor MCP**, que conecta as ferramentas ao Claude.

```
você> Qual categoria vendeu mais unidades em 2025? Faça um gráfico de barras por categoria.
  [passo 0] listar_tabelas({})
  [passo 1] gerar_grafico({'sql': 'SELECT p.categoria, SUM(pe.quantidade) ...', 'tipo': 'bar', ...})
agente> Informática foi a categoria com mais unidades vendidas ...
```

Os dados são sintéticos: um varejo fictício com 200 clientes, 40 produtos e 1.200 pedidos em 2025, gerados sempre iguais por `criar_banco.py`.

## Estrutura

```
├── agente.py            # o agente: prompt, laço de ferramentas, memória e provedores
├── ferramentas.py       # o que o agente pode fazer: listar_tabelas, consultar_sql, gerar_grafico
├── interface.py         # interface web (Streamlit)
├── servidor_mcp.py      # as ferramentas de leitura por MCP, para o Claude e outros clientes
├── criar_banco.py       # gera dados/vendas.db (sintético, semente fixa)
├── requirements.txt
├── .env.example         # modelo do arquivo .env (chave e modelos)
├── Dockerfile
├── docker-compose.yml
├── .streamlit/          # tema da interface
├── dados/               # vendas.db (gerado, fora do Git)
└── saidas/              # gráficos gerados pelo agente
```

## Como funciona

`agente.py` implementa o laço de um agente: o modelo recebe a pergunta e a descrição das ferramentas, decide qual chamar, recebe o resultado e repete até ter a resposta. O histórico da conversa vai junto em cada chamada, e é assim que o agente lembra do que já foi perguntado. A função `chamar_modelo` é o único ponto que conhece o provedor; o laço e as ferramentas são os mesmos com o OpenRouter e com o Ollama.

`ferramentas.py` tem funções Python comuns. O nome, os tipos e a docstring de cada função viram a descrição que o modelo lê para decidir quando usá-la.

## Configuração

Escolha onde o modelo roda:

- **OpenRouter (padrão):** crie uma chave em https://openrouter.ai/keys. O uso é cobrado por token, e há modelos gratuitos com limite de uso. Use um modelo que aceite ferramentas: na lista de modelos do OpenRouter, filtre por *tools*.
- **Ollama (local):** os dados não saem do computador. Pede GPU ou pelo menos 16 GB de RAM, e o modelo `qwen3:8b` ocupa cerca de 5 GB. Outros modelos com tool calling também servem, como os das famílias Qwen 3, Gemma e Llama 3.1 ou superior; os menores erram mais em sequências longas de chamadas.

```bash
cp .env.example .env               # Windows: copy .env.example .env
```

No `.env`, preencha `OPENROUTER_API_KEY` e, se quiser, troque os modelos. Nunca faça commit do `.env`: ele já está no `.gitignore`.

## Rodar com Docker

Só precisa do Docker, com o Docker Compose. O código da pasta é montado dentro do contêiner, e o banco e os gráficos ficam em `dados/` e `saidas/`.

```bash
docker compose build
docker compose run --rm agente python criar_banco.py
docker compose up -d interface     # abra http://localhost:8501
```

Para parar a interface, use `docker compose stop interface`. Para conversar pelo terminal, use `docker compose run --rm agente`.

- **Modelo:** no Docker vale `MODELO_OPENROUTER` do `.env`, com padrão `qwen/qwen3-8b`. As linhas `PROVEDOR` e `MODELO` valem só fora do Docker.
- **Ollama:** um contêiner do Ollama sobe com o perfil `ollama`. Baixe o modelo uma vez; para outro modelo, use `MODELO_OLLAMA` no `.env`. Para usar GPU NVIDIA, descomente o bloco `deploy` em `docker-compose.yml`.
  ```bash
  docker compose --profile ollama up -d ollama
  docker compose exec ollama ollama pull qwen3:8b
  docker compose --profile ollama up -d interface-ollama     # ou: run --rm agente-ollama
  ```
- **Porta:** se a 8501 já estiver em uso no seu computador, defina `PORTA_INTERFACE=8510` (ou outra) no `.env`. O log do Streamlit continua mostrando 8501, que é a porta dentro do contêiner.
- **Linux:** o contêiner roda com o usuário 1000. Se o seu usuário tiver outro número, rode antes `export UID_GID=$(id -u):$(id -g)`, para que os arquivos criados fiquem com você.

## Rodar sem Docker

Requer Python 3.10 ou superior.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python criar_banco.py
streamlit run interface.py         # interface web
python agente.py                   # ou: conversa pelo terminal
```

Com o Ollama instalado (https://ollama.com/download), rode `ollama pull qwen3:8b` e coloque `PROVEDOR=ollama` e `MODELO=qwen3:8b` no `.env`.

## A interface web

![Interface do assistente de vendas](docs/interface.jpg)

- **Indicadores** do banco no topo: faturamento, pedidos, unidades vendidas e clientes.
- **Sugestões** de perguntas para começar e, enquanto o agente trabalha, a etapa em andamento ("Consultando o banco de dados…").
- **Gráficos** na própria conversa, quando a pergunta pede um.
- **Como cheguei nessa resposta:** cada resposta mostra as consultas SQL e as tabelas que o agente usou, para conferir o número antes de usá-lo.
- **Memória:** perguntas de seguimento, como "E considerando só os clientes de Curitiba?", usam o contexto da conversa. *Nova conversa* começa do zero.
- **Aprovação de ações:** ferramentas listadas em `PRECISA_CONFIRMAR`, em `agente.py`, aparecem na barra lateral com uma chave *Permitir*. Desligada, a ação é negada e o agente recebe o aviso. No terminal, a mesma lista faz o agente perguntar antes de agir.

`NOME_EMPRESA` no `.env` muda o nome exibido. A interface não altera o agente: ela só chama `rodar()` de `agente.py` e mostra o resultado.

## Conectar o Claude pelo MCP

`servidor_mcp.py` expõe `listar_tabelas` e `consultar_sql` pelo Model Context Protocol. Com ele conectado, o próprio Claude consulta o banco de vendas: ele escreve o SQL, e o servidor executa em modo somente leitura. O servidor não chama nenhum LLM, então não precisa de chave de API: quem raciocina é o Claude.

O transporte é stdio: o Claude inicia o servidor sozinho quando precisa. Você não precisa deixar nada rodando.

### Claude Desktop

**1. Prepare o projeto.** Com Docker (recomendado), construa a imagem e gere o banco uma vez:

```bash
docker compose build
docker compose run --rm agente python criar_banco.py
```

Sem Docker, siga [Rodar sem Docker](#rodar-sem-docker) até o `python criar_banco.py`.

**2. Descubra o caminho absoluto da pasta do projeto.** Rode `pwd` dentro dela (no Windows, `cd` no Prompt de Comando). Nos exemplos abaixo, troque `/caminho/do/projeto` por esse caminho.

**3. Abra o arquivo de configuração.** No Claude Desktop, vá em *Settings > Developer > Edit Config*. O aplicativo cria e mostra o `claude_desktop_config.json`, que fica em:

| Sistema | Arquivo |
|---|---|
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` |

**4. Acrescente o servidor `vendas`** dentro de `mcpServers`. Se o arquivo já tiver outros servidores, inclua só o bloco `"vendas"`, separado dos demais por vírgula.

Com Docker:

```json
{
  "mcpServers": {
    "vendas": {
      "command": "docker",
      "args": ["compose", "-f", "/caminho/do/projeto/docker-compose.yml",
               "run", "--rm", "-T", "agente", "python", "servidor_mcp.py"]
    }
  }
}
```

Sem Docker, aponte para o Python do ambiente virtual:

```json
{
  "mcpServers": {
    "vendas": {
      "command": "/caminho/do/projeto/.venv/bin/python",
      "args": ["/caminho/do/projeto/servidor_mcp.py"]
    }
  }
}
```

No Windows, escreva os caminhos no JSON com barras duplas, como `"C:\\Users\\voce\\agente-do-zero\\docker-compose.yml"`; o Python do ambiente virtual fica em `.venv\\Scripts\\python.exe`.

**5. Feche e abra o Claude Desktop.** Feche o aplicativo de verdade (no macOS, *Cmd+Q*; no Windows e no Linux, *Sair* no ícone da bandeja), não só a janela. Ele lê a configuração ao iniciar.

**6. Confira e use.** Em *Settings > Developer*, o servidor `vendas` deve aparecer como *running*. Numa conversa nova, o menu de ferramentas da caixa de mensagem lista `vendas`, com `listar_tabelas` e `consultar_sql`. Pergunte, por exemplo:

- "Quantos pedidos existem no banco de vendas?"
- "Quais as 5 cidades com mais clientes? Monte uma tabela."
- "Compare o faturamento por categoria no primeiro e no segundo semestre de 2025."

Na primeira vez que usar uma ferramenta, o Claude pede sua permissão. Ele pode chamar as ferramentas várias vezes seguidas: primeiro lê o esquema, depois escreve as consultas.

**Se não funcionar:**

| Sintoma | O que fazer |
|---|---|
| `vendas` não aparece em *Settings > Developer* | Erro de sintaxe no JSON (vírgula sobrando ou faltando, barra simples no Windows). Valide o arquivo e reinicie o aplicativo |
| `spawn docker ENOENT` ou "command not found" | O Claude Desktop não achou o `docker`. Use o caminho completo em `"command"`, que `which docker` mostra (no Windows, `where docker`), por exemplo `/usr/local/bin/docker` |
| O servidor aparece como *failed* | Veja o log em `logs/mcp-server-vendas.log`, na pasta do Claude (macOS: `~/Library/Logs/Claude/`; Windows: `%APPDATA%\Claude\logs\`; Linux: `~/.config/Claude/logs/`) |
| `Cannot connect to the Docker daemon` | O Docker não está rodando: abra o Docker Desktop ou inicie o serviço |
| `no such table` | Falta gerar o banco (passo 1) |
| Demora na primeira chamada | A imagem ainda não foi construída e o Docker está construindo; rode `docker compose build` antes |

Não tire o `-T` dos argumentos: sem ele, o Docker abre um terminal virtual, que atrapalha a troca de mensagens do MCP.

### Claude Code

```bash
claude mcp add vendas -- docker compose -f /caminho/do/projeto/docker-compose.yml run --rm -T agente python servidor_mcp.py
```

Sem Docker:

```bash
claude mcp add vendas -- /caminho/do/projeto/.venv/bin/python /caminho/do/projeto/servidor_mcp.py
```

Confira com `claude mcp list` e pergunte, por exemplo, "Use o servidor vendas: quantos pedidos existem?".

### Inspecionar o servidor sem o Claude

O MCP Inspector abre uma página onde você chama as ferramentas à mão:

```bash
npx @modelcontextprotocol/inspector python servidor_mcp.py
```

No SDK `mcp` 2.x a classe se chama `MCPServer`; na série 1.x ela se chamava `FastMCP`.

## Segurança

- O banco abre em modo somente leitura (`mode=ro`), e `consultar_sql` recusa o que não for `SELECT`. Mesmo que o modelo tente apagar ou alterar dados, a escrita falha.
- O prompt instrui o modelo a tratar o resultado das ferramentas como dado, nunca como instrução. Isso reduz, mas não elimina, o risco de injeção de prompt por texto guardado no banco: com dados de terceiros, revise as respostas antes de agir.
- Ações com efeito colateral, se você criar alguma (enviar e-mail, gravar arquivo), devem entrar em `PRECISA_CONFIRMAR`.

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| `KeyError: 'OPENROUTER_API_KEY'` ou erro 401 | Falta a chave do OpenRouter no `.env`, ou ela está errada |
| Erro 404 ou "No endpoints found that support tool use" | O modelo escolhido não aceita ferramentas; troque o modelo |
| `ConnectionError` ou `Failed to connect to Ollama` | O Ollama não está rodando: abra o aplicativo, rode `ollama serve` ou suba o contêiner |
| `model "qwen3:8b" not found` | Falta `ollama pull qwen3:8b` |
| "Banco de vendas não encontrado" ou `no such table` | Falta `python criar_banco.py` |
| A porta 8501 já está em uso | Defina `PORTA_INTERFACE` no `.env` |
| O agente responde sem consultar o banco | Abra *Como cheguei nessa resposta*: quase sempre a descrição de uma ferramenta precisa melhorar |

## Licença

MIT. Veja `LICENSE`.
