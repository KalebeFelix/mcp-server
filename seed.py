"""Popula vendas.db com produtos e vendas fake para testar o servidor MCP."""

import random
from datetime import date, timedelta

from db import SCHEMA_SQL, get_connection

random.seed(42)

DIAS_HISTORICO = 90

# (nome, categoria, preco, popularidade 1-10, estoque_atual, estoque_minimo)
PRODUTOS = [
    ("Arroz 5kg", "Mercearia", 24.90, 9, 40, 15),
    ("Feijão 1kg", "Mercearia", 8.50, 8, 30, 10),
    ("Açúcar 1kg", "Mercearia", 5.20, 6, 25, 10),
    ("Café 500g", "Mercearia", 15.90, 9, 3, 10),
    ("Óleo de Soja 900ml", "Mercearia", 7.80, 7, 0, 10),
    ("Macarrão 500g", "Mercearia", 4.50, 6, 50, 15),
    ("Farinha de Trigo 1kg", "Mercearia", 6.30, 5, 20, 10),
    ("Leite Integral 1L", "Laticínios", 5.90, 10, 8, 20),
    ("Queijo Mussarela 500g", "Laticínios", 22.00, 7, 12, 8),
    ("Manteiga 200g", "Laticínios", 9.90, 6, 15, 8),
    ("Iogurte Natural 170g", "Laticínios", 3.20, 5, 30, 10),
    ("Refrigerante Cola 2L", "Bebidas", 8.99, 8, 2, 15),
    ("Suco de Laranja 1L", "Bebidas", 6.50, 6, 18, 10),
    ("Água Mineral 1.5L", "Bebidas", 3.00, 7, 60, 20),
    ("Cerveja Pilsen 350ml", "Bebidas", 4.20, 9, 100, 30),
    ("Sabonete 90g", "Higiene", 2.50, 5, 40, 15),
    ("Shampoo 350ml", "Higiene", 14.90, 6, 5, 10),
    ("Pasta de Dente 90g", "Higiene", 5.50, 6, 22, 10),
    ("Papel Higiênico 4un", "Higiene", 9.90, 8, 35, 15),
    ("Detergente 500ml", "Limpeza", 2.80, 6, 28, 12),
    ("Sabão em Pó 1kg", "Limpeza", 12.50, 5, 1, 10),
    ("Desinfetante 1L", "Limpeza", 6.90, 4, 20, 10),
    ("Esponja de Aço", "Limpeza", 3.50, 3, 45, 15),
    ("Frango Congelado 1kg", "Congelados", 16.90, 8, 10, 12),
    ("Pizza Congelada", "Congelados", 18.90, 7, 6, 10),
    ("Sorvete 2L", "Congelados", 22.90, 6, 4, 8),
    ("Pão de Forma", "Padaria", 8.90, 8, 14, 12),
    ("Biscoito Recheado", "Doces", 4.50, 7, 33, 15),
    ("Chocolate ao Leite 90g", "Doces", 6.90, 8, 0, 12),
    ("Bala de Goma 400g", "Doces", 7.50, 4, 25, 10),
]


def gerar_vendas(conn, produtos_ids):
    hoje = date.today()
    linhas = []
    for produto_id, (nome, categoria, preco, popularidade, _, _) in zip(
        produtos_ids, PRODUTOS
    ):
        for dias_atras in range(DIAS_HISTORICO):
            data_venda = hoje - timedelta(days=dias_atras)
            # probabilidade de venda no dia proporcional à popularidade
            if random.random() > popularidade / 10:
                continue
            quantidade = random.randint(1, max(1, popularidade // 2)) + random.randint(0, 3)
            valor_total = round(quantidade * preco, 2)
            linhas.append(
                (produto_id, quantidade, data_venda.isoformat(), valor_total)
            )
    conn.executemany(
        "INSERT INTO vendas (produto_id, quantidade, data_venda, valor_total) "
        "VALUES (?, ?, ?, ?)",
        linhas,
    )
    return len(linhas)


def main():
    conn = get_connection()
    conn.executescript("DROP TABLE IF EXISTS vendas; DROP TABLE IF EXISTS produtos;")
    conn.executescript(SCHEMA_SQL)

    cursor = conn.executemany(
        "INSERT INTO produtos (nome, categoria, preco, estoque_atual, estoque_minimo) "
        "VALUES (?, ?, ?, ?, ?)",
        [
            (nome, categoria, preco, estoque_atual, estoque_minimo)
            for nome, categoria, preco, _, estoque_atual, estoque_minimo in PRODUTOS
        ],
    )
    produtos_ids = list(range(1, len(PRODUTOS) + 1))

    total_vendas = gerar_vendas(conn, produtos_ids)
    conn.commit()
    conn.close()

    print(f"{len(PRODUTOS)} produtos e {total_vendas} vendas inseridos em vendas.db")


if __name__ == "__main__":
    main()
