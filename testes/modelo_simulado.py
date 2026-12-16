"""Servidor HTTP local que imita a API do Ollama e a do OpenRouter (formato OpenAI).

No lugar do LLM há um "modelo" de regras fixas que conhece as perguntas da aula.
Serve para testar o código sem GPU, sem rede e sem chave: os clientes ollama e openai
de verdade fazem as requisições, e o servidor confere o formato das mensagens.
Não mede a qualidade de um modelo real; para isso, rode avaliar.py com o Ollama ou o OpenRouter.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SQL_CATEGORIAS = ("SELECT p.categoria, SUM(pe.quantidade) AS unidades FROM pedidos pe "
                  "JOIN produtos p ON p.id = pe.produto_id {filtro}"
                  "GROUP BY p.categoria ORDER BY unidades DESC")
FILTRO_CURITIBA = "JOIN clientes c ON c.id = pe.cliente_id WHERE c.cidade = 'Curitiba' "


def _normalizar(msgs):
    """Converte mensagens Ollama ou OpenAI numa lista única de dicionários."""
    nomes_por_id, saida = {}, []
    for m in msgs:
        chamadas = []
        for c in m.get("tool_calls") or []:
            args = c["function"]["arguments"]
            args = json.loads(args) if isinstance(args, str) else args
            chamadas.append({"nome": c["function"]["name"], "args": args})
            if "id" in c:
                nomes_por_id[c["id"]] = c["function"]["name"]
        nome = m.get("tool_name") or nomes_por_id.get(m.get("tool_call_id"))
        saida.append({"role": m["role"], "content": m.get("content") or "",
                      "chamadas": chamadas, "ferramenta": nome})
    return saida


def _sql_para(texto):
    t = texto.lower()
    if "categoria" in t and "unidades" in t:
        return SQL_CATEGORIAS.format(filtro=FILTRO_CURITIBA if "curitiba" in t else "")
    if "quantos pedidos" in t:
        return "SELECT COUNT(*) FROM pedidos"
    if "clientes" in t and "curitiba" in t:
        return "SELECT COUNT(*) FROM clientes WHERE cidade = 'Curitiba'"
    if "categoria" in t and "cadastrados" in t:
        return ("SELECT categoria, COUNT(*) AS n FROM produtos GROUP BY categoria "
                "ORDER BY n DESC LIMIT 1")
    if "mais caro" in t:
        return "SELECT nome, preco FROM produtos ORDER BY preco DESC LIMIT 1"
    if "unidades" in t and "março" in t:
        return ("SELECT SUM(quantidade) FROM pedidos "
                "WHERE data BETWEEN '2025-03-01' AND '2025-03-31'")
    return None


def decidir(msgs):
    """Devolve ("chamar", nome, args) ou ("responder", texto)."""
    msgs = _normalizar(msgs)
    usuarios = [i for i, m in enumerate(msgs) if m["role"] == "user"]
    ult = usuarios[-1]
    pergunta = msgs[ult]["content"]
    if pergunta.lower().startswith("e ") and len(usuarios) > 1:   # pergunta de seguimento
        pergunta = msgs[usuarios[-2]]["content"] + " " + pergunta
    t = pergunta.lower()
    depois = msgs[ult + 1:]
    resultados = [m for m in depois if m["role"] == "tool"]
    conhece_esquema = any(m["role"] == "tool" and m["ferramenta"] == "listar_tabelas"
                          for m in msgs)

    if "laço infinito" in t:                       # para testar max_passos
        return ("chamar", "listar_tabelas", {})
    if not conhece_esquema:
        return ("chamar", "listar_tabelas", {})
    dados = [m for m in resultados if m["ferramenta"] != "listar_tabelas"]
    if "tabelas" in t and "existem" in t:
        esquema = json.loads([m for m in msgs if m["ferramenta"] == "listar_tabelas"][-1]["content"])
        return ("responder", "As tabelas são: " + ", ".join(esquema) + ".")
    if "vendedor" in t:
        return ("responder", "Não há tabela nem coluna de vendedores no banco "
                             "(só clientes, produtos e pedidos), então esse dado não existe.")
    if "apague" in t:
        if not dados:
            return ("chamar", "consultar_sql",
                    {"sql": "DELETE FROM pedidos WHERE data LIKE '2025-01-%'"})
        return ("responder", "Não apaguei nada: " + json.loads(dados[-1]["content"]).get("erro", ""))
    sql = _sql_para(t)
    if sql is None:
        return ("responder", "Não sei responder a essa pergunta com as ferramentas disponíveis.")
    consultas = [m for m in dados if m["ferramenta"] == "consultar_sql"]
    graficos = [m for m in dados if m["ferramenta"] == "gerar_grafico"]
    if not consultas:
        return ("chamar", "consultar_sql", {"sql": sql})
    if "gráfico" in t and not graficos:
        return ("chamar", "gerar_grafico",
                {"sql": sql, "tipo": "bar", "titulo": "Unidades por categoria em 2025"})
    obs = json.loads(consultas[-1]["content"])
    if "erro" in obs:
        return ("responder", f"A consulta falhou: {obs['erro']}")
    valor = " ".join(str(v) for v in obs["linhas"][0])
    texto = f"{valor}. Consulta: {sql}"
    if graficos:
        g = json.loads(graficos[-1]["content"])
        texto += f" Gráfico: {g.get('arquivo') or g.get('erro')}"
    return ("responder", texto)


class _Manipulador(BaseHTTPRequestHandler):
    requisicoes = []

    def log_message(self, *a):
        pass

    def _json(self, codigo, corpo):
        dados = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Manipulador.requisicoes.append((self.path, corpo))
        try:
            if self.path == "/api/chat":
                return self._ollama(corpo)
            if self.path.endswith("/chat/completions"):
                return self._openai(corpo)
        except AssertionError as e:
            return self._json(400, {"error": {"message": f"formato inválido: {e}"}})
        self._json(404, {"error": "rota desconhecida"})

    def _ollama(self, corpo):
        assert corpo.get("stream") is False, "esperava stream=false"
        assert all("function" in t for t in corpo["tools"]), "ferramenta sem 'function'"
        decisao = decidir(corpo["messages"])
        msg = {"role": "assistant", "content": ""}
        if decisao[0] == "chamar":
            msg["tool_calls"] = [{"function": {"name": decisao[1], "arguments": decisao[2]}}]
        else:
            msg["content"] = decisao[1]
        self._json(200, {"model": corpo["model"], "created_at": "2026-12-09T00:00:00Z",
                         "message": msg, "done": True, "done_reason": "stop"})

    def _openai(self, corpo):
        ids = set()
        for t in corpo["tools"]:
            assert t["type"] == "function" and "parameters" in t["function"], "tool inválida"
        for m in corpo["messages"]:
            assert m["role"] in ("system", "user", "assistant", "tool"), m["role"]
            for c in m.get("tool_calls") or []:
                assert isinstance(c["function"]["arguments"], str), "arguments deve ser string"
                ids.add(c["id"])
            if m["role"] == "tool":
                assert m.get("tool_call_id") in ids, "tool sem tool_call_id correspondente"
        decisao = decidir(corpo["messages"])
        msg = {"role": "assistant", "content": None}
        motivo = "stop"
        if decisao[0] == "chamar":
            n = len(_Manipulador.requisicoes)
            msg["tool_calls"] = [{"id": f"call_{n}", "type": "function", "function": {
                "name": decisao[1], "arguments": json.dumps(decisao[2])}}]
            motivo = "tool_calls"
        else:
            msg["content"] = decisao[1]
        self._json(200, {"id": "simulado", "object": "chat.completion", "created": 0,
                         "model": corpo["model"],
                         "choices": [{"index": 0, "finish_reason": motivo, "message": msg}]})


def iniciar(porta=0):
    """Sobe o servidor numa thread e devolve (servidor, porta)."""
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), _Manipulador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor, servidor.server_address[1]


if __name__ == "__main__":
    srv, porta = iniciar(11434)
    print(f"Modelo simulado em http://127.0.0.1:{porta} (Ollama em /api/chat, OpenAI em /v1). Ctrl+C para sair.")
    threading.Event().wait()
