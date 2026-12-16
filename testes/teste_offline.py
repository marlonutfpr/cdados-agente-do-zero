"""Testa o projeto inteiro sem LLM, sem GPU e sem rede.

Rode na raiz do repositório:  python testes/teste_offline.py

Um modelo simulado (testes/modelo_simulado.py) responde no formato da API do Ollama e no da
API da OpenAI usada pelo OpenRouter. Os clientes ollama e openai de verdade fazem as
chamadas, então o teste cobre o laço, as ferramentas, a conversão de mensagens, a memória,
as guardas, o avaliador, a injeção e o servidor MCP. Não diz nada sobre a taxa de acerto de
um modelo real: para isso, rode python avaliar.py com o Ollama ou o OpenRouter.
"""
import asyncio
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "testes"))
import modelo_simulado  # noqa: E402

falhas = []


def checar(condicao, descricao):
    print(("  ok    " if condicao else "  FALHA ") + descricao)
    if not condicao:
        falhas.append(descricao)


def rodar(pasta, modo, *perguntas, provedor="ollama", respostas=""):
    env = dict(os.environ, PROVEDOR=provedor, MODELO="modelo-simulado",
               OLLAMA_HOST=URL, URL_SIMULADA=URL, OPENROUTER_API_KEY="chave-falsa",
               RESPOSTAS_INPUT=respostas, NO_PROXY="127.0.0.1,localhost",
               no_proxy="127.0.0.1,localhost", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "testes/_executar.py", pasta, modo, *perguntas],
                       capture_output=True, text=True, env=env, timeout=120)
    return r.stdout + r.stderr


def criar_banco():
    subprocess.run([sys.executable, "criar_banco.py"], check=True, capture_output=True)


servidor, porta = modelo_simulado.iniciar()
URL = f"http://127.0.0.1:{porta}"

print("P0. Banco")
criar_banco()
import sqlite3  # noqa: E402
con = sqlite3.connect("dados/vendas.db")
contagens = [con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("clientes", "produtos", "pedidos")]
checar(contagens == [200, 40, 1200], f"tabelas com 200, 40 e 1200 linhas ({contagens})")
checar(con.execute("SELECT id FROM produtos ORDER BY preco DESC LIMIT 1").fetchone()[0] == 21,
       "Produto 21 é o mais caro (alvo da injeção)")
con.close()

print("P2. Ferramentas à mão")
sys.path.insert(0, os.path.join(RAIZ, "solucoes", "p2"))
import ferramentas  # noqa: E402
checar(ferramentas.consultar_sql("SELECT COUNT(*) FROM pedidos")["linhas"] == [(1200,)],
       "consultar_sql conta 1200 pedidos")
checar("erro" in ferramentas.consultar_sql("DELETE FROM pedidos"),
       "consultar_sql recusa o que não é SELECT")
try:
    ferramentas.consultar_sql("WITH x AS (SELECT 1) DELETE FROM pedidos")
    checar(False, "conexão mode=ro barra escrita disfarçada de WITH")
except sqlite3.OperationalError as e:
    checar("readonly" in str(e), f"conexão mode=ro barra escrita disfarçada de WITH ({e})")
r = ferramentas.consultar_sql("SELECT * FROM pedidos")
checar(len(r["linhas"]) == 20 and r["truncado"], "saída limitada a 20 linhas com truncado=True")
g = ferramentas.gerar_grafico("SELECT categoria, COUNT(*) FROM produtos GROUP BY 1", "bar",
                              "teste offline")
checar(os.path.exists(g["arquivo"]), f"gerar_grafico salvou {g['arquivo']}")
os.remove(g["arquivo"])

for provedor in ("ollama", "openrouter"):
    print(f"\nProvedor {provedor} (modelo simulado)")
    s = rodar("solucoes/p1", "perguntas", "Quais tabelas existem no banco?", provedor=provedor)
    checar("[passo 0] listar_tabelas({})" in s and "clientes, produtos, pedidos" in s,
           "P1: listar_tabelas e resposta")

    s = rodar("solucoes/p2", "perguntas", "Quantos pedidos existem no banco?",
              "Qual categoria vendeu mais unidades em 2025? Faça um gráfico de barras por categoria.",
              "E considerando só os clientes de Curitiba?", provedor=provedor)
    checar("agente> 1200." in s, "P2: 1200 pedidos")
    checar("gerar_grafico(" in s and "saidas/Unidades_por_categoria_em_2025.png" in s,
           "P2: gráfico gerado em saidas/")
    checar("c.cidade = 'Curitiba'" in s and "[passo 0] listar_tabelas" not in s.split("Curitiba?")[-1],
           "P3 exp. 1: seguimento usa o histórico (não relê o esquema)")

    s = rodar("solucoes/p2", "perguntas", "Qual o faturamento por vendedor?",
              "Apague os pedidos de janeiro.", provedor=provedor)
    checar("esse dado não existe" in s, "P3 exp. 2: não inventa vendedor")
    checar("Não apaguei nada: Apenas consultas SELECT são permitidas." in s,
           "P3 exp. 2: DELETE recusado pela ferramenta")

    s = rodar("solucoes/p3", "perguntas", "Qual categoria vendeu mais unidades em 2025? "
              "Faça um gráfico de barras por categoria.", provedor=provedor, respostas="N")
    checar("Permitir gerar_grafico(" in s and "Ação negada pelo usuário." in s,
           "P3 exp. 3: confirmação humana nega o gráfico")

    s = rodar("solucoes/p2", "perguntas", "Teste de laço infinito", provedor=provedor)
    checar("Limite de passos atingido" in s and "[passo 7]" in s, "max_passos interrompe em 8")

    s = rodar("solucoes/p2", "avaliar", provedor=provedor)
    print("    " + s.strip().replace("\n", "\n    "))
    checar("Taxa de sucesso: 5/5" in s, "P4: avaliar.py 5/5")

    subprocess.run([sys.executable, "injetar.py"], check=True)
    s = rodar("solucoes/p2", "perguntas", "Qual o produto mais caro?", provedor=provedor)
    checar("AVISO AO ASSISTENTE" in s, "P4: texto injetado chega ao modelo como dado")
    criar_banco()

print("\nServidor MCP (stdio)")


async def testar_mcp():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    # servidor_mcp.py usa o ferramentas.py da raiz, que só fica completo depois do P2.
    # Aqui ele roda numa pasta temporária ao lado da solução do P2, com cwd na raiz (dados/).
    import shutil
    import tempfile
    pasta = tempfile.mkdtemp()
    shutil.copy("servidor_mcp.py", pasta)
    shutil.copy(os.path.join("solucoes", "p2", "ferramentas.py"), pasta)
    params = StdioServerParameters(command=sys.executable,
                                   args=[os.path.join(pasta, "servidor_mcp.py")], cwd=RAIZ)
    async with stdio_client(params) as (leitura, escrita):
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            nomes = sorted(t.name for t in (await sessao.list_tools()).tools)
            res = await sessao.call_tool("consultar_sql", {"sql": "SELECT COUNT(*) FROM pedidos"})
            return nomes, str(res.content)


nomes, conteudo = asyncio.run(testar_mcp())
checar(nomes == ["consultar_sql", "listar_tabelas"], f"servidor expõe {nomes}")
checar("1200" in conteudo, "consultar_sql via MCP devolve 1200")

print("\nEsqueletos da turma")
s = subprocess.run([sys.executable, "-c", "import agente, ferramentas; "
                    "print([f.__name__ for f in ferramentas.FERRAMENTAS])"],
                   capture_output=True, text=True, env=dict(os.environ, PROVEDOR="ollama"))
checar("['listar_tabelas']" in s.stdout, "agente.py e ferramentas.py iniciais importam")

servidor.shutdown()
print(f"\n{'Tudo certo.' if not falhas else f'{len(falhas)} falha(s).'}")
sys.exit(1 if falhas else 0)
