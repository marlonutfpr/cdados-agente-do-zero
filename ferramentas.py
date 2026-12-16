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


# P2: escreva aqui consultar_sql(sql) e gerar_grafico(sql, tipo, titulo),
# seguindo as cinco regras de projeto de ferramentas, e acrescente-as à lista abaixo.

FERRAMENTAS = [listar_tabelas]
