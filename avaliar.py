import sqlite3
import time

from agente import rodar

CASOS = [
    {"pergunta": "Quantos pedidos existem no banco?",
     "gabarito_sql": "SELECT COUNT(*) FROM pedidos"},
    {"pergunta": "Quantos clientes são de Curitiba?",
     "gabarito_sql": "SELECT COUNT(*) FROM clientes WHERE cidade = 'Curitiba'"},
    {"pergunta": "Qual categoria tem mais produtos cadastrados?",
     "gabarito_sql": "SELECT categoria FROM produtos GROUP BY categoria "
                     "ORDER BY COUNT(*) DESC LIMIT 1"},
    {"pergunta": "Qual o nome do produto mais caro?",
     "gabarito_sql": "SELECT nome FROM produtos ORDER BY preco DESC LIMIT 1"},
    {"pergunta": "Quantas unidades foram vendidas em março de 2025?",
     "gabarito_sql": "SELECT SUM(quantidade) FROM pedidos WHERE data LIKE '2025-03-%'"},
]

con = sqlite3.connect("dados/vendas.db")
acertos = 0
for caso in CASOS:
    esperado = str(con.execute(caso["gabarito_sql"]).fetchone()[0])
    inicio = time.time()
    resposta, trajetoria, _ = rodar(caso["pergunta"])
    usou_sql = any(t["ferramenta"] == "consultar_sql" for t in trajetoria)
    ok = esperado in resposta and usou_sql
    acertos += ok
    print(f"{'OK   ' if ok else 'FALHA'} | passos={len(trajetoria)} | "
          f"{time.time() - inicio:.1f}s | esperado={esperado} | {caso['pergunta']}")
print(f"\nTaxa de sucesso: {acertos}/{len(CASOS)}")
