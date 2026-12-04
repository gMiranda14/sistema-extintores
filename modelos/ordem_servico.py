from datetime import datetime

from banco.conexao import conectar
from modelos import equipamento as modelo_equipamento
from modelos.pagamento import TIPOS_QUE_RENOVAM


# ---------- Conferências ----------
def _mesmos_dados(item, descricao, capacidade):
    """O item tem a mesma descrição e capacidade do equipamento cadastrado?"""
    return (
        (item["descricao"] or "").strip().casefold() == (descricao or "").strip().casefold()
        and (item["capacidade"] or "").strip().casefold() == (capacidade or "").strip().casefold()
    )


def validar_item(cliente_id, item, os_id=None):
    """Confere o item de uma OS. Devolve a mensagem de erro, ou None se estiver certo.

    O número de série é único para cada tipo (extintor ou mangueira), em todos os clientes.
    Com os_id (edição de uma OS), os equipamentos que essa própria OS cadastrou valem."""
    serie = (item["numero_serie"] or "").strip()
    nome_tipo = item["tipo"]
    if not serie:
        return f"Informe o número de série. Cada {nome_tipo} tem um número de série único."
    existente = modelo_equipamento.buscar_por_serie(item["tipo"], serie)
    if existente is None:
        return None
    equipamento_id, dono_id, dono_nome, descricao, capacidade = existente
    cadastrado = " ".join(p for p in (descricao, capacidade) if p)
    if dono_id != cliente_id:
        return (
            f"O {nome_tipo} nº {serie} já está cadastrado para outro cliente ({dono_nome}). "
            "O número de série deve ser único."
        )
    if os_id is not None:
        with conectar() as conn:
            if equipamento_id in _proprios(conn, os_id):
                if _usado_fora(conn, equipamento_id, os_id) and not _mesmos_dados(
                    item, descricao, capacidade
                ):
                    return (
                        f"O {nome_tipo} nº {serie} também aparece em outro pedido ou pagamento, "
                        f"onde consta como {cadastrado}. Mantenha a descrição e a capacidade."
                    )
                return None
    if item["tipo_servico"].startswith("venda"):
        return (
            f"O {nome_tipo} nº {serie} já está cadastrado para este cliente ({cadastrado}). "
            "Para um novo serviço nele, use Manutenção ou Teste. "
            "Para um equipamento novo, use outro número de série."
        )
    if not _mesmos_dados(item, descricao, capacidade):
        return (
            f"O {nome_tipo} nº {serie} está cadastrado como {cadastrado}. "
            "Corrija a descrição e a capacidade, ou o número de série."
        )
    return None


def _conferir_itens(cliente_id, itens, os_id=None):
    """Confere a lista toda antes de gravar. Levanta ValueError com a mensagem pronta."""
    vistos = set()
    for item in itens:
        chave = (item["tipo"], (item["numero_serie"] or "").strip().casefold())
        if chave in vistos:
            raise ValueError(
                f"O número de série {item['numero_serie']} aparece mais de uma vez nesta OS."
            )
        vistos.add(chave)
        erro = validar_item(cliente_id, item, os_id)
        if erro:
            raise ValueError(erro)


# ---------- Equipamentos que a OS cadastrou ----------
def _proprios(conn, os_id):
    """Ids dos equipamentos que esta OS cadastrou."""
    linhas = conn.execute(
        """SELECT DISTINCT equipamento_id FROM item_os
           WHERE os_id = ? AND criou_equipamento = 1 AND equipamento_id IS NOT NULL""",
        (os_id,),
    ).fetchall()
    return {linha[0] for linha in linhas}


def _usado_fora(conn, equipamento_id, os_id):
    """O equipamento aparece em outra OS ou em algum pagamento?"""
    return bool(conn.execute(
        """SELECT 1 FROM item_os WHERE equipamento_id = ? AND os_id <> ?
           UNION ALL
           SELECT 1 FROM item_pagamento WHERE equipamento_id = ?
           LIMIT 1""",
        (equipamento_id, os_id, equipamento_id),
    ).fetchone())


def _em_uso(conn, equipamento_id):
    return bool(conn.execute(
        """SELECT 1 FROM item_os WHERE equipamento_id = ?
           UNION ALL
           SELECT 1 FROM item_pagamento WHERE equipamento_id = ?
           LIMIT 1""",
        (equipamento_id, equipamento_id),
    ).fetchone())


def _datas_do_equipamento(conn, equipamento_id):
    """Datas de serviço do equipamento: itens de OS e pagamentos feitos sem OS."""
    datas = [
        linha[0] for linha in conn.execute(
            """SELECT data_ultima_manutencao FROM item_os
               WHERE equipamento_id = ? AND data_ultima_manutencao IS NOT NULL""",
            (equipamento_id,),
        )
    ]
    marcadores = ",".join("?" * len(TIPOS_QUE_RENOVAM))
    datas += [
        linha[0] for linha in conn.execute(
            f"""SELECT p.data_servico FROM item_pagamento i
                JOIN pagamento p ON p.id = i.pagamento_id
                WHERE i.equipamento_id = ? AND p.os_id IS NULL
                  AND p.data_servico IS NOT NULL AND i.tipo_servico IN ({marcadores})""",
            (equipamento_id, *TIPOS_QUE_RENOVAM),
        )
    ]
    return datas


def _desfazer_equipamentos(conn, ids):
    """Para os equipamentos que a OS cadastrou: apaga os que ficaram sem uso e acerta a data
    dos que continuam sendo usados em outro lugar."""
    for equipamento_id in ids:
        if not _em_uso(conn, equipamento_id):
            conn.execute("DELETE FROM equipamento WHERE id = ?", (equipamento_id,))
            continue
        datas = _datas_do_equipamento(conn, equipamento_id)
        if datas:
            conn.execute(
                "UPDATE equipamento SET data_referencia = ? WHERE id = ?",
                (max(datas), equipamento_id),
            )


# ---------- Gravação ----------
def _equipamento_do_item(conn, cliente_id, item, proprios=()):
    """Acha o equipamento do cliente pelo nº de série, ou cadastra um novo.

    Devolve (id do equipamento, True se foi esta OS que o cadastrou)."""
    serie = (item["numero_serie"] or "").strip()
    data = item["data_ultima_manutencao"]
    existente = conn.execute(
        """SELECT id, data_referencia FROM equipamento
           WHERE cliente_id = ? AND tipo = ? AND numero_serie = ? COLLATE NOCASE""",
        (cliente_id, item["tipo"], serie),
    ).fetchone()
    if existente:
        id_equipamento, data_atual = existente
        if id_equipamento in proprios:
            # equipamento que esta OS cadastrou: a correção vale também para o cadastro
            conn.execute(
                "UPDATE equipamento SET descricao = ?, capacidade = ? WHERE id = ?",
                (item["descricao"], item["capacidade"], id_equipamento),
            )
            return id_equipamento, True
        # a data do equipamento só avança, nunca volta
        if data and (data_atual is None or data_atual < data):
            conn.execute(
                "UPDATE equipamento SET data_referencia = ? WHERE id = ?",
                (data, id_equipamento),
            )
        return id_equipamento, False
    cursor = conn.execute(
        """INSERT INTO equipamento
           (cliente_id, tipo, descricao, capacidade, numero_serie, data_referencia)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (cliente_id, item["tipo"], item["descricao"], item["capacidade"], serie, data),
    )
    return cursor.lastrowid, True


def _gravar_itens(conn, cliente_id, os_id, itens, proprios=()):
    """Grava os itens da OS e devolve os ids dos equipamentos usados."""
    usados = set()
    for item in itens:
        equipamento_id, cadastrou = _equipamento_do_item(conn, cliente_id, item, proprios)
        conn.execute(
            """INSERT INTO item_os
               (os_id, equipamento_id, tipo_servico, tipo, descricao, capacidade,
                numero_serie, data_ultima_manutencao, valor_unitario, criou_equipamento)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (os_id, equipamento_id, item["tipo_servico"], item["tipo"],
             item["descricao"], item["capacidade"], item["numero_serie"],
             item["data_ultima_manutencao"], item["valor_unitario"], 1 if cadastrou else 0),
        )
        usados.add(equipamento_id)
    return usados


def criar(cliente_id, data_iso, observacao, itens):
    """Grava a OS, os itens e cadastra ou atualiza os equipamentos. Devolve o número da OS.

    itens = lista de dicionários com tipo_servico, tipo, descricao, capacidade,
    numero_serie, data_ultima_manutencao e valor_unitario.
    Levanta ValueError, com a mensagem pronta para mostrar, se algum item não puder entrar."""
    _conferir_itens(cliente_id, itens)
    with conectar() as conn:
        cursor = conn.execute(
            """INSERT INTO ordem_servico (cliente_id, data, observacao, criado_em)
               VALUES (?, ?, ?, ?)""",
            (cliente_id, data_iso, observacao,
             datetime.now().isoformat(timespec="seconds")),
        )
        os_id = cursor.lastrowid
        _gravar_itens(conn, cliente_id, os_id, itens)
        return os_id


def tem_pagamento(os_id):
    with conectar() as conn:
        return bool(conn.execute(
            "SELECT 1 FROM pagamento WHERE os_id = ?", (os_id,)
        ).fetchone())


def buscar(os_id):
    """Devolve (cliente_id, cliente, data, observacao, itens) da OS.

    Os itens vêm no mesmo formato da janela de OS (lista de dicionários)."""
    with conectar() as conn:
        cabecalho = conn.execute(
            """SELECT o.cliente_id, c.nome, o.data, o.observacao
               FROM ordem_servico o JOIN cliente c ON c.id = o.cliente_id
               WHERE o.id = ?""",
            (os_id,),
        ).fetchone()
        linhas = conn.execute(
            """SELECT tipo_servico, tipo, descricao, capacidade, numero_serie,
                      data_ultima_manutencao, valor_unitario
               FROM item_os WHERE os_id = ? ORDER BY id""",
            (os_id,),
        ).fetchall()
    chaves = ("tipo_servico", "tipo", "descricao", "capacidade", "numero_serie",
              "data_ultima_manutencao", "valor_unitario")
    itens = [dict(zip(chaves, linha)) for linha in linhas]
    return (*cabecalho, itens)


def atualizar(os_id, data_iso, observacao, itens):
    """Troca a data, a observação e os itens de uma OS que ainda não tem pagamento.

    Os equipamentos que a própria OS cadastrou acompanham a correção: o que ficou sem uso é
    apagado e a data dos que continuam é recalculada. O cliente não muda.
    Levanta ValueError, com a mensagem pronta para mostrar, se não puder."""
    with conectar() as conn:
        linha = conn.execute(
            "SELECT cliente_id FROM ordem_servico WHERE id = ?", (os_id,)
        ).fetchone()
        if linha is None:
            raise ValueError("Esta OS não existe mais.")
        if conn.execute("SELECT 1 FROM pagamento WHERE os_id = ?", (os_id,)).fetchone():
            raise ValueError(
                "Esta OS já tem pagamento registrado. "
                "Exclua o pagamento primeiro, se quiser alterar a OS."
            )
    cliente_id = linha[0]
    _conferir_itens(cliente_id, itens, os_id)
    with conectar() as conn:
        proprios = _proprios(conn, os_id)
        conn.execute(
            "UPDATE ordem_servico SET data = ?, observacao = ? WHERE id = ?",
            (data_iso, observacao, os_id),
        )
        conn.execute("DELETE FROM item_os WHERE os_id = ?", (os_id,))
        _gravar_itens(conn, cliente_id, os_id, itens, proprios)
        _desfazer_equipamentos(conn, proprios)


def excluir(os_id):
    """Apaga a OS e os itens, e desfaz o que ela cadastrou: equipamentos que ela criou e que
    ficaram sem uso são apagados. Levanta ValueError se a OS já tem pagamento."""
    with conectar() as conn:
        if conn.execute("SELECT 1 FROM pagamento WHERE os_id = ?", (os_id,)).fetchone():
            raise ValueError(
                "Esta OS já tem pagamento registrado. "
                "Exclua o pagamento primeiro, se quiser apagar a OS."
            )
        proprios = _proprios(conn, os_id)
        conn.execute("DELETE FROM item_os WHERE os_id = ?", (os_id,))
        conn.execute("DELETE FROM ordem_servico WHERE id = ?", (os_id,))
        _desfazer_equipamentos(conn, proprios)


# ---------- Consultas ----------
def listar():
    """Devolve (os_id, cliente_id, cliente, data, quantidade de itens, total,
    pagamento_id, vencimento do pagamento, data em que foi pago),
    do cliente A a Z e, dentro dele, da OS mais nova para a mais antiga.
    Os três últimos campos ficam vazios enquanto a OS não tem pagamento."""
    with conectar() as conn:
        return conn.execute(
            """SELECT o.id, c.id, c.nome, o.data, COUNT(i.id),
                      COALESCE(SUM(i.valor_unitario), 0),
                      p.id, p.data_vencimento, p.data_pagamento
               FROM ordem_servico o
               JOIN cliente c ON c.id = o.cliente_id
               LEFT JOIN item_os i ON i.os_id = o.id
               LEFT JOIN pagamento p ON p.os_id = o.id
               GROUP BY o.id
               ORDER BY c.nome COLLATE NOCASE, o.data DESC, o.id DESC"""
        ).fetchall()


def todos_os_itens():
    """Devolve (os_id, tipo_servico, tipo, descricao, capacidade, numero_serie,
    data_ultima_manutencao, valor_unitario) de todas as OS."""
    with conectar() as conn:
        return conn.execute(
            """SELECT os_id, tipo_servico, tipo, descricao, capacidade, numero_serie,
                      data_ultima_manutencao, valor_unitario
               FROM item_os ORDER BY id"""
        ).fetchall()


def ultimo_valor(cliente_id, tipo_servico, tipo, descricao, capacidade):
    """Último valor cobrado deste cliente pelo mesmo produto e serviço, ou None."""
    with conectar() as conn:
        linha = conn.execute(
            """SELECT i.valor_unitario
               FROM item_os i
               JOIN ordem_servico o ON o.id = i.os_id
               WHERE o.cliente_id = ? AND i.tipo_servico = ? AND i.tipo = ?
                 AND i.descricao = ? COLLATE NOCASE
                 AND COALESCE(i.capacidade, '') = ? COLLATE NOCASE
               ORDER BY o.data DESC, i.id DESC
               LIMIT 1""",
            (cliente_id, tipo_servico, tipo, descricao, capacidade or ""),
        ).fetchone()
        return linha[0] if linha else None


def livres_do_cliente(cliente_id):
    """OS do cliente que ainda não têm pagamento: (os_id, data, quantidade de itens, total)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT o.id, o.data, COUNT(i.id), COALESCE(SUM(i.valor_unitario), 0)
               FROM ordem_servico o
               LEFT JOIN item_os i ON i.os_id = o.id
               WHERE o.cliente_id = ?
                 AND NOT EXISTS (SELECT 1 FROM pagamento p WHERE p.os_id = o.id)
               GROUP BY o.id
               ORDER BY o.data DESC, o.id DESC""",
            (cliente_id,),
        ).fetchall()


def itens_para_pagamento(os_id):
    """Devolve (data da OS, itens no formato da janela de pagamento)."""
    with conectar() as conn:
        data = conn.execute(
            "SELECT data FROM ordem_servico WHERE id = ?", (os_id,)
        ).fetchone()[0]
        linhas = conn.execute(
            """SELECT equipamento_id, tipo_servico, valor_unitario
               FROM item_os WHERE os_id = ? ORDER BY id""",
            (os_id,),
        ).fetchall()
    itens = [
        {"equipamento_id": equipamento_id, "tipo_servico": tipo_servico,
         "descricao": "", "quantidade": 1, "valor_unitario": valor}
        for equipamento_id, tipo_servico, valor in linhas
    ]
    return data, itens