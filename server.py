"""Servidor MCP de análise de vendas e estoque."""

from datetime import date, timedelta

from mcp.server.mcpserver import MCPServer

from db import SCHEMA_SQL, get_connection

mcp = MCPServer("vendas")


@mcp.tool()
def listar_produtos(categoria: str | None = None) -> list[dict]:
    """Lista produtos cadastrados, com preço e estoque atual.

    Args:
        categoria: filtra por categoria exata (ex: "Bebidas"). Se omitido, lista todos.
    """
    conn = get_connection()
    try:
        if categoria:
            rows = conn.execute(
                "SELECT * FROM produtos WHERE categoria = ? ORDER BY nome", (categoria,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM produtos ORDER BY nome").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


@mcp.tool()
def produtos_sem_estoque() -> list[dict]:
    """Lista produtos cujo estoque atual está no mínimo ou abaixo dele,
    ordenados do mais crítico (menor estoque relativo ao mínimo) para o menos crítico."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT *, (estoque_atual - estoque_minimo) AS diferenca
            FROM produtos
            WHERE estoque_atual <= estoque_minimo
            ORDER BY diferenca ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


@mcp.tool()
def produtos_mais_vendidos(dias: int = 30, limite: int = 10) -> list[dict]:
    """Ranking de produtos mais vendidos por quantidade e receita em um período.

    Args:
        dias: tamanho do período em dias, contados a partir de hoje.
        limite: número máximo de produtos no ranking.
    """
    data_inicio = (date.today() - timedelta(days=dias)).isoformat()
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT p.id, p.nome, p.categoria,
                   SUM(v.quantidade) AS quantidade_vendida,
                   ROUND(SUM(v.valor_total), 2) AS receita
            FROM vendas v
            JOIN produtos p ON p.id = v.produto_id
            WHERE v.data_venda >= ?
            GROUP BY p.id
            ORDER BY quantidade_vendida DESC
            LIMIT ?
            """,
            (data_inicio, limite),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


@mcp.tool()
def resumo_vendas(dias: int = 30) -> dict:
    """Resumo geral de vendas em um período: receita total, quantidade total e ticket médio.

    Args:
        dias: tamanho do período em dias, contados a partir de hoje.
    """
    data_inicio = (date.today() - timedelta(days=dias)).isoformat()
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS numero_vendas,
                COALESCE(SUM(quantidade), 0) AS quantidade_total,
                COALESCE(ROUND(SUM(valor_total), 2), 0) AS receita_total,
                COALESCE(ROUND(AVG(valor_total), 2), 0) AS ticket_medio
            FROM vendas
            WHERE data_venda >= ?
            """,
            (data_inicio,),
        ).fetchone()
        return {"periodo_dias": dias, **dict(row)}
    finally:
        conn.close()


@mcp.tool()
def sugerir_reposicao(dias: int = 30) -> list[dict]:
    """Sugere quais produtos comprar com base na velocidade de venda recente vs. estoque atual.

    Calcula a média de vendas por dia de cada produto no período informado, projeta
    quantos dias o estoque atual ainda dura, e sugere uma quantidade de compra para
    cobrir o mesmo período novamente. Ordenado por urgência (menos dias de estoque restante primeiro).

    Args:
        dias: janela em dias usada para calcular a velocidade média de venda.
    """
    data_inicio = (date.today() - timedelta(days=dias)).isoformat()
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT p.id, p.nome, p.categoria, p.estoque_atual, p.estoque_minimo,
                   COALESCE(SUM(v.quantidade), 0) AS vendido_periodo
            FROM produtos p
            LEFT JOIN vendas v ON v.produto_id = p.id AND v.data_venda >= ?
            GROUP BY p.id
            """,
            (data_inicio,),
        ).fetchall()

        sugestoes = []
        for row in rows:
            r = dict(row)
            velocidade_dia = r["vendido_periodo"] / dias
            if velocidade_dia <= 0:
                continue
            dias_restantes = round(r["estoque_atual"] / velocidade_dia, 1)
            if dias_restantes > dias:
                continue
            quantidade_sugerida = max(
                0, round(velocidade_dia * dias - r["estoque_atual"])
            )
            sugestoes.append(
                {
                    "id": r["id"],
                    "nome": r["nome"],
                    "categoria": r["categoria"],
                    "estoque_atual": r["estoque_atual"],
                    "velocidade_venda_dia": round(velocidade_dia, 2),
                    "dias_restantes_estimados": dias_restantes,
                    "quantidade_sugerida_compra": quantidade_sugerida,
                }
            )

        sugestoes.sort(key=lambda s: s["dias_restantes_estimados"])
        return sugestoes
    finally:
        conn.close()


@mcp.resource("schema://vendas-db")
def schema_vendas_db() -> str:
    """Schema SQL das tabelas produtos e vendas."""
    return SCHEMA_SQL


@mcp.prompt()
def analisar_vendas(dias: int = 30) -> str:
    """Guia uma análise completa de vendas e estoque, terminando em recomendações de compra."""
    return (
        f"Faça uma análise de vendas e estoque dos últimos {dias} dias. "
        "Use as ferramentas disponíveis nesta ordem: "
        "1) resumo_vendas para o panorama geral; "
        "2) produtos_mais_vendidos para identificar os destaques; "
        "3) produtos_sem_estoque para ver o que já está crítico; "
        "4) sugerir_reposicao para calcular o que comprar. "
        "Ao final, monte um relatório em português com: resumo executivo, "
        "top produtos vendidos, alertas de estoque, e uma lista priorizada "
        "de recomendações de compra (o que comprar e quanto)."
    )


if __name__ == "__main__":
    mcp.run()
