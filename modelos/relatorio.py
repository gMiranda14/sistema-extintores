from banco.conexao import conectar


def pagamentos_do_periodo(inicio_iso, fim_iso):
    """Pagamentos com data de serviço no período.

    Devolve (id, cliente, forma, data_servico, vencimento, pago_em, total)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT p.id, c.nome, p.forma, p.data_servico, p.data_vencimento,
                      p.data_pagamento, COALESCE(SUM(i.quantidade * i.valor_unitario), 0)
               FROM pagamento p
               JOIN cliente c ON c.id = p.cliente_id
               LEFT JOIN item_pagamento i ON i.pagamento_id = p.id
               WHERE p.data_servico BETWEEN ? AND ?
               GROUP BY p.id
               ORDER BY p.data_servico, p.id""",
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


def os_sem_pagamento(inicio_iso, fim_iso):
    """Pedidos (OS) do período que ainda não têm pagamento: (quantidade, total)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT COUNT(*), COALESCE(SUM(t.total), 0)
               FROM ordem_servico o
               JOIN (SELECT os_id, SUM(valor_unitario) AS total
                     FROM item_os GROUP BY os_id) t ON t.os_id = o.id
               WHERE o.data BETWEEN ? AND ?
                 AND NOT EXISTS (SELECT 1 FROM pagamento p WHERE p.os_id = o.id)""",
            (inicio_iso, fim_iso),
        ).fetchone()


def clientes_atendidos(inicio_iso, fim_iso):
    """Clientes com pelo menos uma OS ou um pagamento no período.

    Devolve (id, nome, quantidade de OS, quantidade de pagamentos, total faturado,
    quantidade de equipamentos cadastrados)."""
    periodo = (inicio_iso, fim_iso) * 3
    with conectar() as conn:
        return conn.execute(
            """SELECT id, nome, qtd_os, qtd_pagamentos, total, qtd_equipamentos FROM (
                   SELECT c.id AS id, c.nome AS nome,
                          (SELECT COUNT(*) FROM ordem_servico o
                           WHERE o.cliente_id = c.id AND o.data BETWEEN ? AND ?) AS qtd_os,
                          (SELECT COUNT(*) FROM pagamento p
                           WHERE p.cliente_id = c.id
                             AND p.data_servico BETWEEN ? AND ?) AS qtd_pagamentos,
                          (SELECT COALESCE(SUM(i.quantidade * i.valor_unitario), 0)
                           FROM item_pagamento i JOIN pagamento p ON p.id = i.pagamento_id
                           WHERE p.cliente_id = c.id
                             AND p.data_servico BETWEEN ? AND ?) AS total,
                          (SELECT COUNT(*) FROM equipamento e
                           WHERE e.cliente_id = c.id) AS qtd_equipamentos
                   FROM cliente c
               )
               WHERE qtd_os > 0 OR qtd_pagamentos > 0
               ORDER BY total DESC, nome""",
            periodo,
        ).fetchall()


def total_clientes():
    with conectar() as conn:
        return conn.execute("SELECT COUNT(*) FROM cliente").fetchone()[0]


def dados_do_cliente(cliente_id):
    """Dados cadastrais do cliente e quantos extintores e mangueiras ele tem, em um dicionário."""
    with conectar() as conn:
        linha = conn.execute(
            "SELECT nome, cpf_cnpj, telefone, endereco, email FROM cliente WHERE id = ?",
            (cliente_id,),
        ).fetchone()
        contagem = dict(conn.execute(
            "SELECT tipo, COUNT(*) FROM equipamento WHERE cliente_id = ? GROUP BY tipo",
            (cliente_id,),
        ).fetchall())
    nome, cpf_cnpj, telefone, endereco, email = linha
    return {"nome": nome, "cpf_cnpj": cpf_cnpj, "telefone": telefone,
            "endereco": endereco, "email": email,
            "extintores": contagem.get("extintor", 0),
            "mangueiras": contagem.get("mangueira", 0)}


def ordens_do_cliente(cliente_id, inicio_iso, fim_iso):
    """OS do cliente no período, da mais antiga para a mais nova, cada uma com seus itens.

    Cada item = (tipo_servico, tipo, descricao, capacidade, numero_serie,
    data_ultima_manutencao, valor_unitario)."""
    with conectar() as conn:
        ordens = conn.execute(
            """SELECT o.id, o.data, o.observacao, p.id, p.data_vencimento, p.data_pagamento
               FROM ordem_servico o
               LEFT JOIN pagamento p ON p.os_id = o.id
               WHERE o.cliente_id = ? AND o.data BETWEEN ? AND ?
               ORDER BY o.data, o.id""",
            (cliente_id, inicio_iso, fim_iso),
        ).fetchall()
        resultado = []
        for os_id, data, observacao, pagamento_id, vencimento, pago in ordens:
            itens = conn.execute(
                """SELECT tipo_servico, tipo, descricao, capacidade, numero_serie,
                          data_ultima_manutencao, valor_unitario
                   FROM item_os WHERE os_id = ? ORDER BY id""",
                (os_id,),
            ).fetchall()
            resultado.append({
                "id": os_id, "data": data, "observacao": observacao,
                "pagamento_id": pagamento_id, "vencimento": vencimento, "pago": pago,
                "itens": itens,
            })
        return resultado


def equipamentos():
    """Todos os equipamentos: (id, cliente_id, cliente, telefone, tipo, descricao,
    capacidade, numero_serie, data_referencia)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT e.id, e.cliente_id, c.nome, c.telefone, e.tipo, e.descricao,
                      e.capacidade, e.numero_serie, e.data_referencia
               FROM equipamento e
               JOIN cliente c ON c.id = e.cliente_id
               ORDER BY c.nome COLLATE NOCASE, e.tipo, e.numero_serie"""
        ).fetchall()


def dados_do_equipamento(equipamento_id):
    with conectar() as conn:
        linha = conn.execute(
            """SELECT cliente_id, tipo, descricao, capacidade, numero_serie, data_referencia
               FROM equipamento WHERE id = ?""",
            (equipamento_id,),
        ).fetchone()
    cliente_id, tipo, descricao, capacidade, numero_serie, referencia = linha
    return {"cliente_id": cliente_id, "tipo": tipo, "descricao": descricao,
            "capacidade": capacidade, "numero_serie": numero_serie, "referencia_iso": referencia}


def historico_do_equipamento(equipamento_id):
    """Serviços já feitos no equipamento, do mais antigo para o mais novo.

    Junta os itens das OS e os itens de pagamentos feitos sem OS (as OS pagas não contam
    duas vezes). Devolve (data, origem, tipo_servico, valor, pagamento_id, vencimento, pago_em)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT * FROM (
                   SELECT o.data AS data, 'OS nº ' || printf('%04d', o.id) AS origem,
                          i.tipo_servico AS tipo_servico, i.valor_unitario AS valor,
                          p.id AS pagamento_id, p.data_vencimento AS vencimento,
                          p.data_pagamento AS pago
                   FROM item_os i
                   JOIN ordem_servico o ON o.id = i.os_id
                   LEFT JOIN pagamento p ON p.os_id = o.id
                   WHERE i.equipamento_id = ?
                   UNION ALL
                   SELECT p.data_servico, 'Pagamento nº ' || printf('%04d', p.id),
                          ip.tipo_servico, ip.quantidade * ip.valor_unitario,
                          p.id, p.data_vencimento, p.data_pagamento
                   FROM item_pagamento ip
                   JOIN pagamento p ON p.id = ip.pagamento_id
                   WHERE ip.equipamento_id = ? AND p.os_id IS NULL
               ) ORDER BY data, origem""",
            (equipamento_id, equipamento_id),
        ).fetchall()
