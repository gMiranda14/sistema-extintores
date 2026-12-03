from banco.conexao import conectar


def pagamentos_do_periodo(inicio_iso, fim_iso):
    """Pagamentos com data de serviço no período.

    Devolve (id, cliente, forma, vencimento, pago_em, total)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT p.id, c.nome, p.forma, p.data_vencimento, p.data_pagamento,
                      COALESCE(SUM(i.quantidade * i.valor_unitario), 0)
               FROM pagamento p
               JOIN cliente c ON c.id = p.cliente_id
               LEFT JOIN item_pagamento i ON i.pagamento_id = p.id
               WHERE p.data_servico BETWEEN ? AND ?
               GROUP BY p.id""",
            (inicio_iso, fim_iso),
        ).fetchall()


def recebido_por_forma(inicio_iso, fim_iso):
    """Pagamentos recebidos no período (pela data do pagamento).

    Devolve (forma, quantidade, total)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT COALESCE(p.forma, ''), COUNT(*), SUM(t.total)
               FROM pagamento p
               JOIN (SELECT pagamento_id, SUM(quantidade * valor_unitario) AS total
                     FROM item_pagamento GROUP BY pagamento_id) t
                    ON t.pagamento_id = p.id
               WHERE p.data_pagamento BETWEEN ? AND ?
               GROUP BY COALESCE(p.forma, '')
               ORDER BY SUM(t.total) DESC""",
            (inicio_iso, fim_iso),
        ).fetchall()


def faturado_por_servico(inicio_iso, fim_iso):
    """Itens cobrados no período (pela data do serviço).

    Devolve (tipo_servico, itens, total)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT i.tipo_servico, SUM(i.quantidade),
                      SUM(i.quantidade * i.valor_unitario)
               FROM item_pagamento i
               JOIN pagamento p ON p.id = i.pagamento_id
               WHERE p.data_servico BETWEEN ? AND ?
               GROUP BY i.tipo_servico
               ORDER BY SUM(i.quantidade * i.valor_unitario) DESC""",
            (inicio_iso, fim_iso),
        ).fetchall()


def os_do_periodo(inicio_iso, fim_iso):
    """OS com data no período.

    Devolve (os_id, cliente, data, quantidade de itens, total,
    pagamento_id, vencimento do pagamento, data em que foi pago)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT o.id, c.nome, o.data, COUNT(i.id),
                      COALESCE(SUM(i.valor_unitario), 0),
                      p.id, p.data_vencimento, p.data_pagamento
               FROM ordem_servico o
               JOIN cliente c ON c.id = o.cliente_id
               LEFT JOIN item_os i ON i.os_id = o.id
               LEFT JOIN pagamento p ON p.os_id = o.id
               WHERE o.data BETWEEN ? AND ?
               GROUP BY o.id
               ORDER BY o.data DESC, o.id DESC""",
            (inicio_iso, fim_iso),
        ).fetchall()


def clientes_atendidos(inicio_iso, fim_iso):
    """Clientes com pelo menos uma OS ou um pagamento no período.

    Devolve (nome, quantidade de OS, quantidade de pagamentos, total faturado)."""
    periodo = (inicio_iso, fim_iso) * 3
    with conectar() as conn:
        return conn.execute(
            """SELECT nome, qtd_os, qtd_pagamentos, total FROM (
                   SELECT c.nome AS nome,
                          (SELECT COUNT(*) FROM ordem_servico o
                           WHERE o.cliente_id = c.id AND o.data BETWEEN ? AND ?) AS qtd_os,
                          (SELECT COUNT(*) FROM pagamento p
                           WHERE p.cliente_id = c.id
                             AND p.data_servico BETWEEN ? AND ?) AS qtd_pagamentos,
                          (SELECT COALESCE(SUM(i.quantidade * i.valor_unitario), 0)
                           FROM item_pagamento i JOIN pagamento p ON p.id = i.pagamento_id
                           WHERE p.cliente_id = c.id
                             AND p.data_servico BETWEEN ? AND ?) AS total
                   FROM cliente c
               )
               WHERE qtd_os > 0 OR qtd_pagamentos > 0
               ORDER BY total DESC, nome""",
            periodo,
        ).fetchall()


def total_clientes():
    with conectar() as conn:
        return conn.execute("SELECT COUNT(*) FROM cliente").fetchone()[0]
