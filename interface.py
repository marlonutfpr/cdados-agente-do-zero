"""Interface web do agente: um assistente de vendas como o de uma ferramenta interna da empresa.

No Docker:   docker compose up interface      e abra http://localhost:8501
Sem Docker:  streamlit run interface.py

A interface não muda o agente: só chama rodar() de agente.py e mostra o resultado.
"""
import functools
import os
import re
import sqlite3
import sys
from contextlib import closing

import pandas as pd
import streamlit as st

EMPRESA = os.getenv("NOME_EMPRESA", "Loja Exemplo")
ROTULOS = {"listar_tabelas": "Lendo a estrutura do banco",
           "consultar_sql": "Consultando o banco de dados",
           "gerar_grafico": "Gerando o gráfico"}
SUGESTOES = ["Unidades vendidas por categoria, em gráfico de barras",
             "Quais as 5 cidades com mais clientes?",
             "Faturamento mês a mês em 2025, em gráfico de linha",
             "Quais os 3 produtos que mais faturaram?"]

st.set_page_config(page_title=f"{EMPRESA} · Assistente de Vendas", page_icon="📊",
                   layout="wide")

try:
    import agente
    import ferramentas
except Exception as e:  # ex.: PROVEDOR=openrouter sem OPENROUTER_API_KEY no .env
    st.error(f"Não foi possível carregar o agente: {type(e).__name__}: {e}")
    st.stop()


def numero(x, casas=0):
    """Formata no padrão brasileiro: 1.234,56."""
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data(ttl=60)
def indicadores():
    with closing(ferramentas.conectar()) as con:
        return con.execute("""
            SELECT COUNT(*), SUM(pe.quantidade), SUM(pe.quantidade * pr.preco),
                   (SELECT COUNT(*) FROM clientes)
            FROM pedidos pe JOIN produtos pr ON pr.id = pe.produto_id""").fetchone()


def ferramentas_com_progresso(status):
    """Embrulha as ferramentas do agente para mostrar cada etapa na tela enquanto ele trabalha.

    functools.wraps preserva nome, docstring e tipos, então o modelo vê as mesmas ferramentas.
    """
    def embrulhar(f):
        @functools.wraps(f)
        def g(*args, **kwargs):
            status.update(label=f"{ROTULOS.get(f.__name__, f.__name__)}…")
            try:
                return f(*args, **kwargs)
            finally:  # o servidor fica no ar: não acumular figuras do matplotlib na memória
                if "matplotlib.pyplot" in sys.modules:
                    sys.modules["matplotlib.pyplot"].close("all")
        return g
    return [embrulhar(f) for f in agente.FERRAMENTAS]


def autorizar(pergunta):
    """Substitui o input() do terminal quando a ferramenta está em PRECISA_CONFIRMAR.

    Sem tela de confirmação no meio do laço, vale o que o usuário liberou na barra lateral.
    """
    liberadas = st.session_state.get("liberadas", set())
    return "s" if any(pergunta.startswith(f"Permitir {n}(") for n in liberadas) else "N"


agente.input = autorizar  # executar() procura input() primeiro no módulo do agente


def etapas(n):
    return f"{n} etapa" if n == 1 else f"{n} etapas"


def conteudo(msg):
    st.markdown(msg["texto"])
    for png in msg.get("graficos", []):
        st.image(png)
    passos = msg.get("passos")
    if passos:
        with st.expander(f"Como cheguei nessa resposta ({etapas(len(passos))})"):
            for i, t in enumerate(passos, 1):
                st.markdown(f"**{i}. {ROTULOS.get(t['ferramenta'], t['ferramenta'])}**")
                saida = t["saida"] if isinstance(t["saida"], dict) else {"valor": t["saida"]}
                if "sql" in t["args"]:
                    st.code(t["args"]["sql"], language="sql")
                if "erro" in saida:
                    st.warning(saida["erro"])
                elif "colunas" in saida:
                    st.dataframe(pd.DataFrame(saida["linhas"], columns=saida["colunas"]),
                                 hide_index=True)
                elif t["ferramenta"] == "listar_tabelas":
                    st.caption("Tabelas: " + ", ".join(saida))
                elif "arquivo" in saida:
                    st.caption(f"Arquivo: {saida['arquivo']}")


# Estado da conversa: mensagens para a tela e histórico no formato do agente (memória).
st.session_state.setdefault("mensagens", [])
st.session_state.setdefault("historico", None)

with st.sidebar:
    st.title(EMPRESA)
    st.caption("Assistente de dados de vendas")
    if st.button("Nova conversa", icon="➕", use_container_width=True):
        st.session_state.mensagens, st.session_state.historico = [], None
        st.rerun()
    if agente.PRECISA_CONFIRMAR:
        st.subheader("Ações que pedem aprovação")
        st.session_state.liberadas = {
            n for n in sorted(agente.PRECISA_CONFIRMAR)
            if st.toggle(f"Permitir: {ROTULOS.get(n, n).lower()}", key=f"liberar_{n}")}
    st.divider()
    st.caption(f"Modelo: {agente.PROVEDOR} · `{agente.MODELO}`")
    st.caption("O assistente só lê o banco (somente leitura). Confira a consulta de cada "
               "resposta em *Como cheguei nessa resposta*.")

st.title("Assistente de Vendas")
st.caption("Pergunte em linguagem natural sobre clientes, produtos e pedidos.")

try:
    pedidos, unidades, faturamento, clientes = indicadores()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Faturamento 2025", f"R$ {numero(faturamento / 1e6, 1)} mi")
    c2.metric("Pedidos", numero(pedidos))
    c3.metric("Unidades vendidas", numero(unidades))
    c4.metric("Clientes", numero(clientes))
except sqlite3.Error:
    st.warning("Banco de vendas não encontrado. Rode `python criar_banco.py` "
               "(no Docker: `docker compose run --rm agente python criar_banco.py`).")
    st.stop()

for msg in st.session_state.mensagens:
    with st.chat_message(msg["papel"]):
        conteudo(msg)

pergunta = st.chat_input("Ex.: Qual cidade comprou mais em dezembro?")
area_sugestoes = st.empty()
if not st.session_state.mensagens and not pergunta:
    with area_sugestoes.container():
        st.markdown("**Sugestões para começar**")
        colunas = st.columns(2)
        for i, s in enumerate(SUGESTOES):
            if colunas[i % 2].button(s, key=f"sugestao_{i}", use_container_width=True):
                pergunta = s

if pergunta:
    area_sugestoes.empty()
    st.session_state.mensagens.append({"papel": "user", "texto": pergunta})
    with st.chat_message("user"):
        st.markdown(pergunta)
    with st.chat_message("assistant"):
        # Cópia do histórico: se der erro no meio, a memória não fica com a conversa pela metade.
        historico = list(st.session_state.historico or []) or None
        try:
            with st.status("Analisando…") as status:
                texto, trajetoria, historico = agente.rodar(
                    pergunta, ferramentas=ferramentas_com_progresso(status),
                    historico=historico)
                status.update(label=f"Análise concluída ({etapas(len(trajetoria))})",
                              state="complete")
        except Exception as e:
            st.error(f"Não consegui responder agora ({type(e).__name__}: {e}).")
            st.session_state.mensagens.pop()
            st.stop()
        graficos = []
        for t in trajetoria:  # lê o PNG já: outro gráfico com o mesmo título sobrescreve o arquivo
            arquivo = t["saida"].get("arquivo") if isinstance(t["saida"], dict) else None
            if arquivo:  # caminho relativo à pasta do projeto, como gerar_grafico devolve
                arquivo = os.path.join(ferramentas.PASTA, arquivo)
            if t["ferramenta"] == "gerar_grafico" and arquivo and os.path.exists(arquivo):
                with open(arquivo, "rb") as f:
                    graficos.append(f.read())
        # O modelo às vezes cita o PNG como link; aqui o gráfico já aparece abaixo, então
        # o link (que não abre no navegador) vira texto simples.
        texto = re.sub(r"\[([^\]]+)\]\([^)]*saidas/[^)]*\)", r"\1", texto or "")
        msg = {"papel": "assistant", "texto": texto or "_(sem resposta)_",
               "passos": trajetoria, "graficos": graficos}
        conteudo(msg)
    st.session_state.mensagens.append(msg)
    st.session_state.historico = historico
