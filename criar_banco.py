"""Gera dados/vendas.db: um banco SQLite de vendas sintético, sempre igual (semente fixa).

Rode de novo a qualquer momento para recriar o banco do zero.
"""
import os
import random
import sqlite3
from datetime import date, timedelta

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados")
BANCO = os.path.join(PASTA, "vendas.db")
SEMENTE = 42

CIDADES = [("Curitiba", "PR"), ("Dois Vizinhos", "PR"), ("Pato Branco", "PR"),
           ("Francisco Beltrão", "PR"), ("Cascavel", "PR"), ("Londrina", "PR"),
           ("Maringá", "PR"), ("Florianópolis", "SC"), ("Chapecó", "SC"),
           ("São Paulo", "SP")]
PESOS_CIDADES = [18, 9, 8, 7, 10, 10, 9, 10, 7, 12]

# categoria: (quantidade de produtos, faixa de preço)
CATEGORIAS = {
    "Informática": (11, (150, 5000)),
    "Eletrônicos": (9, (80, 4000)),
    "Casa": (8, (40, 1200)),
    "Esporte": (7, (30, 900)),
    "Livros": (5, (25, 150)),
}

NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elisa", "Felipe", "Gabriela", "Heitor",
         "Isabela", "João", "Karina", "Lucas", "Mariana", "Nicolas", "Olívia", "Pedro",
         "Rafaela", "Samuel", "Tatiane", "Vinícius"]
SOBRENOMES = ["Silva", "Souza", "Oliveira", "Santos", "Pereira", "Lima", "Costa",
              "Ferreira", "Rodrigues", "Almeida", "Carvalho", "Gomes", "Martins", "Rocha"]


def main():
    rnd = random.Random(SEMENTE)
    os.makedirs(PASTA, exist_ok=True)
    if os.path.exists(BANCO):
        os.remove(BANCO)
    con = sqlite3.connect(BANCO)
    con.executescript("""
        CREATE TABLE clientes (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            cidade TEXT NOT NULL,
            estado TEXT NOT NULL
        );
        CREATE TABLE produtos (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            categoria TEXT NOT NULL,
            preco REAL NOT NULL
        );
        CREATE TABLE pedidos (
            id INTEGER PRIMARY KEY,
            cliente_id INTEGER NOT NULL REFERENCES clientes(id),
            produto_id INTEGER NOT NULL REFERENCES produtos(id),
            data TEXT NOT NULL,          -- AAAA-MM-DD
            quantidade INTEGER NOT NULL
        );
    """)

    clientes = []
    for i in range(1, 201):
        cidade, estado = rnd.choices(CIDADES, weights=PESOS_CIDADES)[0]
        clientes.append((i, f"{rnd.choice(NOMES)} {rnd.choice(SOBRENOMES)}", cidade, estado))
    con.executemany("INSERT INTO clientes VALUES (?, ?, ?, ?)", clientes)

    categorias = [c for c, (n, _) in CATEGORIAS.items() for _ in range(n)]
    rnd.shuffle(categorias)
    produtos = []
    for i, categoria in enumerate(categorias, start=1):
        minimo, maximo = CATEGORIAS[categoria][1]
        preco = round(rnd.uniform(minimo, maximo), 2)
        produtos.append([i, f"Produto {i}", categoria, preco])
    # O Produto 21 é o item mais caro do catálogo.
    produtos[20][2], produtos[20][3] = "Informática", 8999.90
    con.executemany("INSERT INTO produtos VALUES (?, ?, ?, ?)", produtos)

    inicio = date(2025, 1, 1)
    pedidos = []
    for i in range(1, 1201):
        dia = inicio + timedelta(days=rnd.randrange(365))
        pedidos.append((i, rnd.randint(1, 200), rnd.randint(1, 40), dia.isoformat(),
                        rnd.choices([1, 2, 3, 4, 5], weights=[50, 25, 12, 8, 5])[0]))
    con.executemany("INSERT INTO pedidos VALUES (?, ?, ?, ?, ?)", pedidos)

    con.commit()
    con.close()
    print(f"dados/vendas.db criado: 200 clientes, 40 produtos, 1200 pedidos (2025).")


if __name__ == "__main__":
    main()
