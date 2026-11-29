from datetime import datetime

from banco.conexao import conectar
from modelos import equipamento as modelo_equipamento


def validar_item(cliente_id, item):
    """Confere o item de uma OS. Devolve a mensagem de erro, ou None se estiver certo.

    O número de série é único para cada tipo (extintor ou mangueira), em todos os clientes."""
    serie = (item["numero_serie"] or "").strip()
    nome_tipo = item["tipo"]
    if not serie:
        return (
            f"Informe o número de série. Cada {nome_tipo} tem um número de série único."
        )
    existente = modelo_equipamento.buscar_por_serie(item["tipo"], serie)
    if existente is None:
        return None
    _, dono_id, dono_nome, descricao, capacidade = existente
    cadastrado = " ".join(p for p in (descricao, capacidade) if p)
    if dono_id != cliente_id:
        return (
            f"O {nome_tipo} nº {serie} já está cadastrado para outro cliente ({dono_nome}). "
            "O número de série deve ser único."
        )
    if item["tipo_servico"].startswith("venda"):
        return (
            f"O {nome_tipo} nº {serie} já está cadastrado para este cliente ({cadastrado}). "
            "Para um novo serviço nele, use Manutenção ou Teste. "
            "Para um equipamento novo, use outro número de série."
        )
    igual = (
        (item["descricao"] or "").strip().casefold() == (descricao or "").strip().casefold()
        and (item["capacidade"] or "").strip().casefold() == (capacidade or "").strip().casefold()
    )
    if not igual:
        return (
            f"O {nome_tipo} nº {serie} está cadastrado como {cadastrado}. "
            "Corrija a descrição e a capacidade, ou o número de série."
        )
    return None


def _equipamento_do_item(conn, cliente_id, item):
    """Acha o equipamento do cliente pelo nº de série, ou cadastra um novo."""
    serie = (item["numero_serie"] or "").strip()
    data = item["data_ultima_manutencao"]
    existente = conn.execute(
        """SELECT id, data_referencia FROM equipamento
           WHERE cliente_id = ? AND tipo = ? AND numero_serie = ? COLLATE NOCASE""",
        (cliente_id, item["tipo"], serie),
    ).fetchone()
    if existente:
        id_equipamento, data_atual = existente
        # a data do equipamento só avança, nunca volta
        if data and (data_atual is None or data_atual < data):
            conn.execute(
                "UPDATE equipamento SET data_referencia = ? WHERE id = ?",
                (data, id_equipamento),
            )
        return id_equipamento
    cursor = conn.execute(
        """INSERT INTO equipamento
           (cliente_id, tipo, descricao, capacidade, numero_serie, data_referencia)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (cliente_id, item["tipo"], item["descricao"], item["capacidade"], serie, data),
    )
    return cursor.lastrowid


def criar(cliente_id, data_iso, observacao, itens):
    """Grava a OS, os itens e cadastra ou atualiza os equipamentos. Devolve o número da OS.

    itens = lista de dicionários com tipo_servico, tipo, descricao, capacidade,
    numero_serie, data_ultima_manutencao e valor_unitario.
    Levanta ValueError, com a mensagem pronta para mostrar, se algum item não puder entrar."""
    vistos = set()
    for item in itens:
        chave = (item["tipo"], (item["numero_serie"] or "").strip().casefold())
        if chave in vistos:
            raise ValueError(
                f"O número de série {item['numero_serie']} aparece mais de uma vez nesta OS."
            )
        vistos.add(chave)
        erro = validar_item(cliente_id, item)
        if erro:
            raise ValueError(erro)
    with conectar() as conn:
        cursor = conn.execute(
            """INSERT INTO ordem_servico (cliente_id, data, observacao, criado_em)
               VALUES (?, ?, ?, ?)""",
            (cliente_id, data_iso, observacao,
             datetime.now().isoformat(timespec="seconds")),
        )
        os_id = cursor.lastrowid
        for item in itens:
            equipamento_id = _equipamento_do_item(conn, cliente_id, item)
            conn.execute(
                """INSERT INTO item_os
                   (os_id, equipamento_id, tipo_servico, tipo, descricao, capacidade,
                    numero_serie, data_ultima_manutencao, valor_unitario)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (os_id, equipamento_id, item["tipo_servico"], item["tipo"],
                 item["descricao"], item["capacidade"], item["numero_serie"],
                 item["data_ultima_manutencao"], item["valor_unitario"]),
            )
        return os_id


def excluir(os_id):
    """Apaga a OS e os itens. Os equipamentos já cadastrados continuam."""
    with conectar() as conn:
        conn.execute("DELETE FROM item_os WHERE os_id = ?", (os_id,))
        conn.execute("DELETE FROM ordem_servico WHERE id = ?", (os_id,))


def listar():
    """Devolve (os_id, cliente_id, cliente, data, quantidade de itens, total),
    do cliente A a Z e, dentro dele, da OS mais nova para a mais antiga."""
    with conectar() as conn:
        return conn.execute(
            """SELECT o.id, c.id, c.nome, o.data, COUNT(i.id),
                      COALESCE(SUM(i.valor_unitario), 0)
               FROM ordem_servico o
               JOIN cliente c ON c.id = o.cliente_id
               LEFT JOIN item_os i ON i.os_id = o.id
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