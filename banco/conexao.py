import sqlite3
from datetime import date
from pathlib import Path

CAMINHO = Path(__file__).parent / "dados.db"
_mudancas = [0]  # quantas vezes algo foi gravado desde que o programa abriu


class _Conexao(sqlite3.Connection):
    """Conexão que avisa quando algo foi gravado, para as telas saberem que precisam recarregar."""

    def __exit__(self, tipo, valor, rastro):
        resultado = super().__exit__(tipo, valor, rastro)
        if tipo is None and self.total_changes:
            _mudancas[0] += 1
        return resultado


def conectar():
    conn = sqlite3.connect(CAMINHO, factory=_Conexao)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def assinatura():
    """Muda sempre que o banco muda (ou o dia vira). Se não mudou, as telas não precisam
    ler tudo de novo ao serem abertas."""
    try:
        estado = CAMINHO.stat()
        arquivo = (estado.st_mtime_ns, estado.st_size)
    except OSError:
        arquivo = None
    return (_mudancas[0], date.today().isoformat(), arquivo)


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

        # Índices: deixam as listas e os relatórios rápidos mesmo com muitos registros.
        # Ficam por último porque dependem das colunas acrescentadas acima.
        for comando in (
            "CREATE INDEX IF NOT EXISTS ix_equipamento_cliente ON equipamento (cliente_id)",
            "CREATE INDEX IF NOT EXISTS ix_pagamento_cliente_data ON pagamento (cliente_id, data_servico)",
            "CREATE INDEX IF NOT EXISTS ix_pagamento_data ON pagamento (data_servico)",
            "CREATE INDEX IF NOT EXISTS ix_item_pagamento_pagamento ON item_pagamento (pagamento_id)",
            "CREATE INDEX IF NOT EXISTS ix_item_pagamento_equipamento ON item_pagamento (equipamento_id)",
            "CREATE INDEX IF NOT EXISTS ix_os_cliente_data ON ordem_servico (cliente_id, data)",
            "CREATE INDEX IF NOT EXISTS ix_os_data ON ordem_servico (data)",
            "CREATE INDEX IF NOT EXISTS ix_item_os_os ON item_os (os_id)",
            "CREATE INDEX IF NOT EXISTS ix_item_os_equipamento ON item_os (equipamento_id)",
        ):
            conn.execute(comando)