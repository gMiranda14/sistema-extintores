import sqlite3
from pathlib import Path

CAMINHO = Path(__file__).parent / "dados.db"


def conectar():
    conn = sqlite3.connect(CAMINHO)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def criar_tabelas():
    with conectar() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS cliente (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            cpf_cnpj TEXT,
            endereco TEXT,
            telefone TEXT,
            email TEXT,
            forma_pagamento TEXT,
            ultimo_valor REAL
        );

        CREATE TABLE IF NOT EXISTS equipamento (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL REFERENCES cliente(id),
            tipo TEXT NOT NULL,
            descricao TEXT,
            capacidade TEXT,
            numero_serie TEXT,
            data_referencia TEXT
        );

        CREATE TABLE IF NOT EXISTS pagamento (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL REFERENCES cliente(id),
            forma TEXT,
            data_servico TEXT,
            data_vencimento TEXT,
            data_pagamento TEXT,
            numero_nf TEXT
        );

        CREATE TABLE IF NOT EXISTS item_pagamento (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pagamento_id INTEGER NOT NULL REFERENCES pagamento(id),
            equipamento_id INTEGER REFERENCES equipamento(id),
            tipo_servico TEXT NOT NULL,
            descricao TEXT,
            quantidade INTEGER DEFAULT 1,
            valor_unitario REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ordem_servico (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL REFERENCES cliente(id),
            data TEXT NOT NULL,
            observacao TEXT,
            criado_em TEXT
        );

        CREATE TABLE IF NOT EXISTS item_os (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            os_id INTEGER NOT NULL REFERENCES ordem_servico(id),
            equipamento_id INTEGER REFERENCES equipamento(id),
            tipo_servico TEXT NOT NULL,
            tipo TEXT NOT NULL,
            descricao TEXT,
            capacidade TEXT,
            numero_serie TEXT,
            data_ultima_manutencao TEXT,
            valor_unitario REAL NOT NULL,
            criou_equipamento INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS usuario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_usuario TEXT NOT NULL UNIQUE COLLATE NOCASE,
            senha_hash TEXT NOT NULL,
            codigo_recuperacao_hash TEXT,
            criado_em TEXT
        );
        """)

        # Cada extintor e cada mangueira tem um número de série único (em todos os clientes).
        # Se já houver repetidos no banco, o índice não é criado: a conferência dos
        # cadastros continua valendo e os repetidos podem ser corrigidos com calma.
        try:
            conn.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS ux_equipamento_serie
                   ON equipamento (tipo, numero_serie COLLATE NOCASE)
                   WHERE numero_serie IS NOT NULL AND numero_serie <> ''"""
            )
        except sqlite3.IntegrityError:
            pass

                # Bancos criados antes desta versão não têm algumas colunas de pagamento
        colunas = [linha[1] for linha in conn.execute("PRAGMA table_info(pagamento)")]
        if "data_servico" not in colunas:
            conn.execute("ALTER TABLE pagamento ADD COLUMN data_servico TEXT")
        if "os_id" not in colunas:
            conn.execute(
                "ALTER TABLE pagamento ADD COLUMN os_id INTEGER REFERENCES ordem_servico(id)"
            )

        # Marca os itens de OS que cadastraram o equipamento (para a OS poder desfazer o que fez).
        # Em bancos antigos, toda venda é tratada como a que cadastrou o equipamento.
        colunas_os = [linha[1] for linha in conn.execute("PRAGMA table_info(item_os)")]
        if "criou_equipamento" not in colunas_os:
            conn.execute(
                "ALTER TABLE item_os ADD COLUMN criou_equipamento INTEGER NOT NULL DEFAULT 0"
            )
            conn.execute(
                "UPDATE item_os SET criou_equipamento = 1 WHERE tipo_servico LIKE 'venda%'"
            )

        # Uma OS só pode ficar ligada a um pagamento
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS ux_pagamento_os
               ON pagamento (os_id) WHERE os_id IS NOT NULL"""
        )