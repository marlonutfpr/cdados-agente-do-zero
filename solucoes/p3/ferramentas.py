import sqlite3
from contextlib import closing

BANCO = "dados/vendas.db"


def _conectar():
    # mode=ro: o banco abre somente para leitura, mesmo que o SQL tente escrever
    return sqlite3.connect(f"file:{BANCO}?mode=ro", uri=True)


def listar_tabelas() -> dict:
    """Lista as tabelas do banco com suas colunas e tipos. Use antes de escrever SQL."""
    with closing(_conectar()) as con:
        linhas = con.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'table'").fetchall()
    return {nome: ddl for nome, ddl in linhas}


def consultar_sql(sql: str) -> dict:
    """Executa uma consulta SELECT no banco SQLite e retorna no máximo 20 linhas.

    Args:
        sql: consulta SQL somente leitura (SELECT), em dialeto SQLite.
    """
    if not sql.lstrip().lower().startswith(("select", "with")):
        return {"erro": "Apenas consultas SELECT são permitidas."}
    with closing(_conectar()) as con:
        cur = con.execute(sql)
        colunas = [c[0] for c in cur.description]
        linhas = cur.fetchmany(20)
    return {"colunas": colunas, "linhas": linhas, "truncado": len(linhas) == 20}


def gerar_grafico(sql: str, tipo: str, titulo: str) -> dict:
    """Gera um gráfico a partir de uma consulta SELECT e salva em PNG.

    Args:
        sql: consulta cuja primeira coluna é o eixo x e a segunda é o eixo y.
        tipo: "bar" para barras ou "line" para linha.
        titulo: título do gráfico.
    """
    import matplotlib
    matplotlib.use("Agg")
    import pandas as pd

    with closing(_conectar()) as con:
        df = pd.read_sql_query(sql, con)
    ax = df.plot(x=df.columns[0], y=df.columns[1], kind=tipo, title=titulo, legend=False)
    caminho = f"saidas/{titulo[:40].replace(' ', '_')}.png"
    ax.figure.savefig(caminho, bbox_inches="tight")
    return {"arquivo": caminho, "pontos": len(df)}


FERRAMENTAS = [listar_tabelas, consultar_sql, gerar_grafico]
