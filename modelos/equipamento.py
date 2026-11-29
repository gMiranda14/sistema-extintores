from banco.conexao import conectar


def inserir(dados):
    # dados = (cliente_id, tipo, descricao, capacidade, numero_serie, data_referencia)
    with conectar() as conn:
        conn.execute(
            """INSERT INTO equipamento
               (cliente_id, tipo, descricao, capacidade, numero_serie, data_referencia)
               VALUES (?, ?, ?, ?, ?, ?)""",
            dados,
        )


def atualizar(id_equipamento, dados):
    with conectar() as conn:
        conn.execute(
            """UPDATE equipamento
               SET cliente_id=?, tipo=?, descricao=?, capacidade=?,
                   numero_serie=?, data_referencia=?
               WHERE id=?""",
            dados + (id_equipamento,),
        )


def excluir(id_equipamento):
    with conectar() as conn:
        conn.execute("DELETE FROM equipamento WHERE id=?", (id_equipamento,))


def listar(busca=""):
    with conectar() as conn:
        cursor = conn.execute(
            """SELECT e.id, c.nome, e.tipo, e.descricao, e.capacidade,
                      e.numero_serie, e.data_referencia
               FROM equipamento e
               JOIN cliente c ON c.id = e.cliente_id
               WHERE c.nome LIKE ?
                  OR COALESCE(e.numero_serie, '') LIKE ?
               ORDER BY c.nome, e.tipo""",
            (f"%{busca}%", f"%{busca}%"),
        )
        return cursor.fetchall()


def buscar_por_id(id_equipamento):
    with conectar() as conn:
        cursor = conn.execute(
            """SELECT cliente_id, tipo, descricao, capacidade,
                      numero_serie, data_referencia
               FROM equipamento WHERE id=?""",
            (id_equipamento,),
        )
        return cursor.fetchone()

def listar_com_contato():
    with conectar() as conn:
        cursor = conn.execute(
            """SELECT e.id, c.nome, c.telefone, e.tipo, e.descricao,
                      e.capacidade, e.numero_serie, e.data_referencia
               FROM equipamento e
               JOIN cliente c ON c.id = e.cliente_id
               WHERE e.data_referencia IS NOT NULL"""
        )
        return cursor.fetchall()


def listar_do_cliente(cliente_id):
    with conectar() as conn:
        cursor = conn.execute(
            """SELECT id, tipo, descricao, capacidade, numero_serie
               FROM equipamento WHERE cliente_id=?
               ORDER BY tipo, descricao""",
            (cliente_id,),
        )
        return cursor.fetchall()


def buscar_por_serie(tipo, serie, ignorar_id=None):
    """Equipamento com este nº de série e este tipo, em qualquer cliente.

    Devolve (id, cliente_id, cliente, descricao, capacidade) ou None. Com 'ignorar_id',
    desconsidera esse equipamento (para a edição de um equipamento que já existe)."""
    consulta = """SELECT e.id, e.cliente_id, c.nome, e.descricao, e.capacidade
                  FROM equipamento e
                  JOIN cliente c ON c.id = e.cliente_id
                  WHERE e.tipo = ? AND e.numero_serie = ? COLLATE NOCASE"""
    parametros = [tipo, serie.strip()]
    if ignorar_id is not None:
        consulta += " AND e.id <> ?"
        parametros.append(ignorar_id)
    with conectar() as conn:
        return conn.execute(consulta + " LIMIT 1", parametros).fetchone()


def series_duplicadas():
    """Números de série repetidos no mesmo tipo: (tipo, numero_serie, quantidade)."""
    with conectar() as conn:
        return conn.execute(
            """SELECT tipo, numero_serie, COUNT(*)
               FROM equipamento
               WHERE numero_serie IS NOT NULL AND numero_serie <> ''
               GROUP BY tipo, LOWER(numero_serie)
               HAVING COUNT(*) > 1"""
        ).fetchall()