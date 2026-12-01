from banco.conexao import conectar

# Serviços que "renovam" o equipamento: a data do serviço vira a nova data de referência
TIPOS_QUE_RENOVAM = ("manutencao", "venda_extintor", "venda_mangueira", "teste_mangueira")


def _gravar_itens(conn, id_pagamento, itens):
    conn.executemany(
        """INSERT INTO item_pagamento
           (pagamento_id, equipamento_id, tipo_servico, descricao, quantidade, valor_unitario)
           VALUES (?, ?, ?, ?, ?, ?)""",
        [
            (id_pagamento, i["equipamento_id"], i["tipo_servico"], i["descricao"],
             i["quantidade"], i["valor_unitario"])
            for i in itens
        ],
    )


def _renovar_equipamentos(conn, itens, data_servico):
    for item in itens:
        if item["equipamento_id"] and item["tipo_servico"] in TIPOS_QUE_RENOVAM:
            conn.execute(
                """UPDATE equipamento SET data_referencia = ?
                   WHERE id = ? AND (data_referencia IS NULL OR data_referencia < ?)""",
                (data_servico, item["equipamento_id"], data_servico),
            )


def inserir(dados, itens, os_id=None):
    """dados = (cliente_id, forma, data_servico, data_vencimento, data_pagamento, numero_nf).

    Com os_id, o pagamento fica ligado a essa OS. Nesse caso as datas dos equipamentos não
    são mexidas aqui: quem atualiza é a própria OS. Levanta ValueError se a OS já foi paga."""
    with conectar() as conn:
        if os_id is not None and conn.execute(
            "SELECT 1 FROM pagamento WHERE os_id = ?", (os_id,)
        ).fetchone():
            raise ValueError("Esta OS já tem um pagamento registrado.")
        cursor = conn.execute(
            """INSERT INTO pagamento
               (cliente_id, forma, data_servico, data_vencimento, data_pagamento,
                numero_nf, os_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            dados + (os_id,),
        )
        id_pagamento = cursor.lastrowid
        _gravar_itens(conn, id_pagamento, itens)
        if os_id is None:
            _renovar_equipamentos(conn, itens, dados[2])
        return id_pagamento


def atualizar(id_pagamento, dados, itens):
    with conectar() as conn:
        conn.execute(
            """UPDATE pagamento
               SET cliente_id=?, forma=?, data_servico=?, data_vencimento=?,
                   data_pagamento=?, numero_nf=?
               WHERE id=?""",
            dados + (id_pagamento,),
        )
        conn.execute("DELETE FROM item_pagamento WHERE pagamento_id=?", (id_pagamento,))
        _gravar_itens(conn, id_pagamento, itens)
        os_id = conn.execute(
            "SELECT os_id FROM pagamento WHERE id=?", (id_pagamento,)
        ).fetchone()[0]
        if os_id is None:
            _renovar_equipamentos(conn, itens, dados[2])


def excluir(id_pagamento):
    """Apaga o pagamento e os itens. Se ele veio de uma OS, a OS volta a ficar sem pagamento."""
    with conectar() as conn:
        conn.execute("DELETE FROM item_pagamento WHERE pagamento_id=?", (id_pagamento,))
        conn.execute("DELETE FROM pagamento WHERE id=?", (id_pagamento,))


def marcar_pago(id_pagamento, data_iso):
    with conectar() as conn:
        conn.execute(
            "UPDATE pagamento SET data_pagamento=? WHERE id=?", (data_iso, id_pagamento)
        )


def listar():
    with conectar() as conn:
        cursor = conn.execute(
            """SELECT p.id, c.nome, p.forma, p.data_servico, p.data_vencimento,
                      p.data_pagamento, p.numero_nf,
                      COALESCE(SUM(i.quantidade * i.valor_unitario), 0)
               FROM pagamento p
               JOIN cliente c ON c.id = p.cliente_id
               LEFT JOIN item_pagamento i ON i.pagamento_id = p.id
               GROUP BY p.id"""
        )
        return cursor.fetchall()


def buscar(id_pagamento):
    with conectar() as conn:
        dados = conn.execute(
            """SELECT cliente_id, forma, data_servico, data_vencimento,
                      data_pagamento, numero_nf
               FROM pagamento WHERE id=?""",
            (id_pagamento,),
        ).fetchone()
        itens = conn.execute(
            """SELECT equipamento_id, tipo_servico, descricao, quantidade, valor_unitario
               FROM item_pagamento WHERE pagamento_id=? ORDER BY id""",
            (id_pagamento,),
        ).fetchall()
        return dados, itens


def os_do_pagamento(id_pagamento):
    """Número da OS de onde o pagamento veio, ou None."""
    with conectar() as conn:
        linha = conn.execute(
            "SELECT os_id FROM pagamento WHERE id=?", (id_pagamento,)
        ).fetchone()
        return linha[0] if linha else None


def ultima_forma_do_cliente(cliente_id):
    """Forma de pagamento do pagamento mais recente do cliente, ou None."""
    with conectar() as conn:
        linha = conn.execute(
            """SELECT forma FROM pagamento WHERE cliente_id=?
               ORDER BY COALESCE(data_servico, '') DESC, id DESC LIMIT 1""",
            (cliente_id,),
        ).fetchone()
        return linha[0] if linha else None


def ultimo_valor_do_equipamento(equipamento_id, tipo_servico):
    """Último valor unitário cobrado deste equipamento neste tipo de serviço, ou None."""
    with conectar() as conn:
        linha = conn.execute(
            """SELECT valor_unitario FROM item_pagamento
               WHERE equipamento_id=? AND tipo_servico=?
               ORDER BY id DESC LIMIT 1""",
            (equipamento_id, tipo_servico),
        ).fetchone()
        return linha[0] if linha else None