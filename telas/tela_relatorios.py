from datetime import date
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from modelos import equipamento, relatorio
from regras import financeiro, relatorios, validadores, vencimentos

# Cores dos números (versão para fundo escuro; o estilo troca por um par claro/escuro)
COR_NEUTRA = "#6fb1ff"
COR_PAGO = "#6bcb77"
COR_BREVE = "#ffb347"
COR_VENCIDO = "#ff6b6b"
COR_TEXTO = ("#1a1a1a", "#ffffff")  # (modo claro, modo escuro)

NOMES_SERVICO = {
    "manutencao": "Manutenção",
    "teste_mangueira": "Teste de mangueira",
    "venda_extintor": "Venda de extintor",
    "venda_mangueira": "Venda de mangueira",
}
NOMES_TIPO = {"extintor": "Extintor", "mangueira": "Mangueira"}
PERIODOS = ["Este mês", "Mês anterior", "Este ano", "Personalizado"]
ABAS = ("Faturamento", "Clientes ativos", "Pedidos (OS)", "Vencimentos")


def _ligar_mascara_data(entrada):
    def mascarar(evento=None):
        texto = entrada.get()
        novo = validadores.mascarar_data(texto)
        if novo != texto:
            entrada.delete(0, "end")
            entrada.insert(0, novo)
            entrada.icursor("end")

    entrada.bind("<KeyRelease>", mascarar)


def _texto_equipamento(tipo, descricao, capacidade):
    partes = [p for p in (descricao, capacidade) if p]
    texto = NOMES_TIPO.get(tipo, tipo)
    if partes:
        texto += " - " + " ".join(partes)
    return texto


class TelaRelatorios(ctk.CTkFrame):
    """Relatórios do período: faturamento, clientes ativos, pedidos (OS) e vencimentos."""

    def __init__(self, master):
        super().__init__(master)
        self.blocos = {}
        self.periodo = None
        self._montar_cabecalho()
        self._montar_abas()
        self._escolher_periodo("Este mês")

    def atualizar(self):
        """Chamada pelo menu sempre que a tela é aberta: refaz o relatório do período."""
        self._gerar(silencioso=True)

    # ---------- Cabeçalho e período ----------
    def _montar_cabecalho(self):
        ctk.CTkLabel(self, text="Relatórios", font=("Arial", 20, "bold")).pack(
            anchor="w", padx=15, pady=(15, 5)
        )
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=15, pady=(0, 5))

        self.seletor = ctk.CTkSegmentedButton(
            barra, values=PERIODOS, command=self._escolher_periodo
        )
        self.seletor.pack(side="left")

        ctk.CTkLabel(barra, text="De").pack(side="left", padx=(15, 4))
        self.campo_de = ctk.CTkEntry(barra, width=105, placeholder_text="dd/mm/aaaa")
        self.campo_de.pack(side="left")
        _ligar_mascara_data(self.campo_de)
        ctk.CTkLabel(barra, text="até").pack(side="left", padx=(10, 4))
        self.campo_ate = ctk.CTkEntry(barra, width=105, placeholder_text="dd/mm/aaaa")
        self.campo_ate.pack(side="left")
        _ligar_mascara_data(self.campo_ate)

        ctk.CTkButton(barra, text="Gerar", width=80, command=self._gerar).pack(
            side="left", padx=(10, 0)
        )
        ctk.CTkButton(
            barra, text="Exportar CSV", width=120, fg_color="gray", command=self._exportar
        ).pack(side="right")

    def _escolher_periodo(self, nome):
        self.seletor.set(nome)
        if nome == "Personalizado":
            return  # você digita as datas e clica em Gerar
        if nome == "Este mês":
            inicio, fim = relatorios.periodo_este_mes()
        elif nome == "Mês anterior":
            inicio, fim = relatorios.periodo_mes_anterior()
        else:
            inicio, fim = relatorios.periodo_este_ano()
        for campo, data in ((self.campo_de, inicio), (self.campo_ate, fim)):
            campo.delete(0, "end")
            campo.insert(0, data.strftime("%d/%m/%Y"))
        self._gerar()

    def _ler_periodo(self, silencioso=False):
        inicio = vencimentos.br_para_iso(self.campo_de.get().strip())
        fim = vencimentos.br_para_iso(self.campo_ate.get().strip())
        if inicio is None or fim is None:
            if not silencioso:
                messagebox.showwarning(
                    "Atenção", "Informe as duas datas do período no formato dd/mm/aaaa."
                )
            return None
        if fim < inicio:
            if not silencioso:
                messagebox.showwarning(
                    "Atenção", "A data final não pode ser anterior à data inicial."
                )
            return None
        return inicio, fim

    # ---------- Montagem das abas ----------
    def _montar_abas(self):
        self.abas = ctk.CTkTabview(self)
        self.abas.pack(fill="both", expand=True, padx=15, pady=(5, 15))
        for nome in ABAS:
            self.abas.add(nome)

        # Faturamento
        aba = self.abas.tab("Faturamento")
        self.cartoes_fat = self._cartoes(aba, [
            ("Faturado no período", COR_NEUTRA),
            ("Recebido no período", COR_PAGO),
            ("Em aberto", COR_BREVE),
            ("Pedidos (OS) sem pagamento", COR_TEXTO),
        ])
        lado_a_lado = ctk.CTkFrame(aba, fg_color="transparent")
        lado_a_lado.pack(fill="both", expand=True, pady=(10, 0))
        lado_a_lado.columnconfigure((0, 1), weight=1, uniform="metade")
        lado_a_lado.rowconfigure(1, weight=1)
        ctk.CTkLabel(lado_a_lado, text="Recebido por forma de pagamento",
                     font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ctk.CTkLabel(lado_a_lado, text="Faturado por serviço",
                     font=("Arial", 14, "bold")).grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.tabela_forma = self._tabela(lado_a_lado, {
            "forma": ("Forma", 150, "w"), "qtd": ("Qtd", 60, "center"), "total": ("Total", 110, "e"),
        }, linha=1, coluna=0, margem=(0, 8))
        self.tabela_servico = self._tabela(lado_a_lado, {
            "servico": ("Serviço", 170, "w"), "itens": ("Itens", 60, "center"), "total": ("Total", 110, "e"),
        }, linha=1, coluna=1, margem=(8, 0))

        # Clientes ativos
        aba = self.abas.tab("Clientes ativos")
        self.cartoes_cli = self._cartoes(aba, [
            ("Clientes ativos no período", COR_NEUTRA),
            ("Clientes cadastrados", COR_TEXTO),
        ])
        self.tabela_clientes = self._tabela(aba, {
            "cliente": ("Cliente", 340, "w"), "os": ("Pedidos (OS)", 110, "center"),
            "pagamentos": ("Pagamentos", 110, "center"), "total": ("Total faturado", 140, "e"),
        })

        # Pedidos (OS)
        aba = self.abas.tab("Pedidos (OS)")
        self.cartoes_os = self._cartoes(aba, [
            ("Pedidos (OS) no período", COR_NEUTRA),
            ("Sem pagamento", COR_BREVE),
            ("Com pagamento", COR_PAGO),
        ])
        self.tabela_os = self._tabela(aba, {
            "os": ("OS", 80, "center"), "cliente": ("Cliente", 280, "w"),
            "data": ("Data", 100, "center"), "itens": ("Itens", 60, "center"),
            "total": ("Total", 120, "e"), "pagamento": ("Pagamento", 130, "center"),
        })

        # Vencimentos
        aba = self.abas.tab("Vencimentos")
        self.cartoes_venc = self._cartoes(aba, [
            ("Vencem no período", COR_NEUTRA),
            ("Já vencidos", COR_VENCIDO),
        ])
        self.tabela_venc = self._tabela(aba, {
            "cliente": ("Cliente", 230, "w"), "telefone": ("Telefone", 130, "w"),
            "equipamento": ("Equipamento", 250, "w"), "serie": ("Nº de série", 110, "w"),
            "vencimento": ("Vencimento", 100, "center"), "situacao": ("Situação", 120, "center"),
        })

    def _cartoes(self, pai, definicoes):
        """Uma fileira de cartões. Devolve [(rótulo do valor, rótulo do detalhe), ...]."""
        fileira = ctk.CTkFrame(pai, fg_color="transparent")
        fileira.pack(fill="x", pady=(5, 0))
        rotulos = []
        for coluna, (titulo, cor) in enumerate(definicoes):
            fileira.columnconfigure(coluna, weight=1, uniform="cartao")
            cartao = ctk.CTkFrame(fileira)
            cartao.grid(row=0, column=coluna, sticky="ew", padx=5)
            valor = ctk.CTkLabel(cartao, text="-", font=("Arial", 24, "bold"), text_color=cor)
            valor.pack(pady=(10, 0))
            ctk.CTkLabel(cartao, text=titulo).pack()
            detalhe = ctk.CTkLabel(cartao, text="", text_color="gray")
            detalhe.pack(pady=(0, 10))
            rotulos.append((valor, detalhe))
        return rotulos

    def _tabela(self, pai, colunas, linha=None, coluna=0, margem=(0, 0)):
        quadro = ctk.CTkFrame(pai)
        if linha is None:
            quadro.pack(fill="both", expand=True, pady=(10, 0))
        else:
            quadro.grid(row=linha, column=coluna, sticky="nsew", padx=margem, pady=(5, 0))
        tabela = ttk.Treeview(quadro, columns=list(colunas), show="headings", selectmode="browse")
        for chave, (texto, largura, ancora) in colunas.items():
            tabela.heading(chave, text=texto)
            tabela.column(chave, width=largura, minwidth=40, anchor=ancora)
        barra = ttk.Scrollbar(quadro, orient="vertical", command=tabela.yview)
        tabela.configure(yscrollcommand=barra.set)
        tabela.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        return tabela

    @staticmethod
    def _preencher_tabela(tabela, linhas, etiquetas=None):
        for no in tabela.get_children():
            tabela.delete(no)
        for posicao, linha in enumerate(linhas):
            tags = (etiquetas[posicao],) if etiquetas and etiquetas[posicao] else ()
            tabela.insert("", "end", values=linha, tags=tags)

    # ---------- Geração ----------
    def _gerar(self, silencioso=False):
        periodo = self._ler_periodo(silencioso)
        if periodo is None:
            return
        self.periodo = periodo
        inicio, fim = periodo
        moeda = financeiro.formatar_moeda
        cabecalho_periodo = (
            "Período", ["De", "Até"],
            [[vencimentos.iso_para_br(inicio), vencimentos.iso_para_br(fim)]],
        )
        self._faturamento(inicio, fim, moeda, cabecalho_periodo)
        self._clientes(inicio, fim, moeda, cabecalho_periodo)
        self._pedidos(inicio, fim, moeda, cabecalho_periodo)
        self._vencimentos(inicio, fim, cabecalho_periodo)

    def _faturamento(self, inicio, fim, moeda, cabecalho_periodo):
        pagamentos = relatorio.pagamentos_do_periodo(inicio, fim)
        faturado, em_aberto, em_atraso, atrasados = relatorios.resumir_faturamento(pagamentos)
        por_forma = relatorio.recebido_por_forma(inicio, fim)
        recebido = round(sum(linha[2] for linha in por_forma), 2)
        recebimentos = sum(linha[1] for linha in por_forma)
        por_servico = relatorio.faturado_por_servico(inicio, fim)
        sem_pagamento = [o for o in relatorio.os_do_periodo(inicio, fim) if not o[5]]
        total_sem_pagamento = round(sum(o[4] for o in sem_pagamento), 2)

        (v1, d1), (v2, d2), (v3, d3), (v4, d4) = self.cartoes_fat
        v1.configure(text=moeda(faturado))
        d1.configure(text=f"{len(pagamentos)} pagamento(s) com serviço no período")
        v2.configure(text=moeda(recebido))
        d2.configure(text=f"{recebimentos} pagamento(s) recebido(s) no período")
        v3.configure(text=moeda(em_aberto))
        d3.configure(text=f"{atrasados} em atraso: {moeda(em_atraso)}")
        v4.configure(text=moeda(total_sem_pagamento))
        d4.configure(text=f"{len(sem_pagamento)} OS, veja a aba Pedidos (OS)")

        linhas_forma = [(forma or "Sem forma", qtd, moeda(total)) for forma, qtd, total in por_forma]
        linhas_servico = [
            (NOMES_SERVICO.get(tipo, tipo), itens, moeda(total))
            for tipo, itens, total in por_servico
        ]
        self._preencher_tabela(self.tabela_forma, linhas_forma)
        self._preencher_tabela(self.tabela_servico, linhas_servico)
        self.blocos["Faturamento"] = [
            cabecalho_periodo,
            ("Resumo", ["Indicador", "Valor"], [
                ["Faturado no período", relatorios.valor_csv(faturado)],
                ["Recebido no período", relatorios.valor_csv(recebido)],
                ["Em aberto", relatorios.valor_csv(em_aberto)],
                ["Em atraso", relatorios.valor_csv(em_atraso)],
                ["Pedidos (OS) sem pagamento", relatorios.valor_csv(total_sem_pagamento)],
            ]),
            ("Recebido por forma de pagamento", ["Forma", "Pagamentos", "Total"],
             [[forma or "Sem forma", qtd, relatorios.valor_csv(total)] for forma, qtd, total in por_forma]),
            ("Faturado por serviço", ["Serviço", "Itens", "Total"],
             [[NOMES_SERVICO.get(tipo, tipo), itens, relatorios.valor_csv(total)]
              for tipo, itens, total in por_servico]),
        ]

    def _clientes(self, inicio, fim, moeda, cabecalho_periodo):
        ativos = relatorio.clientes_atendidos(inicio, fim)
        (v1, d1), (v2, d2) = self.cartoes_cli
        v1.configure(text=str(len(ativos)))
        d1.configure(text="com pedido (OS) ou pagamento no período")
        v2.configure(text=str(relatorio.total_clientes()))
        d2.configure(text="no cadastro")
        self._preencher_tabela(self.tabela_clientes, [
            (nome, qtd_os, qtd_pag, moeda(total)) for nome, qtd_os, qtd_pag, total in ativos
        ])
        self.blocos["Clientes ativos"] = [
            cabecalho_periodo,
            ("Clientes ativos", ["Cliente", "Pedidos (OS)", "Pagamentos", "Total faturado"],
             [[nome, qtd_os, qtd_pag, relatorios.valor_csv(total)] for nome, qtd_os, qtd_pag, total in ativos]),
        ]

    def _pedidos(self, inicio, fim, moeda, cabecalho_periodo):
        ordens = relatorio.os_do_periodo(inicio, fim)
        etiquetas_por_situacao = {"Pago": "pago", "Pendente": "pendente", "Atrasado": "atrasado"}
        linhas, etiquetas, csv_linhas = [], [], []
        com = sem = 0
        total_com = total_sem = 0.0
        for os_id, nome, data, itens, total, pagamento_id, vencimento, pago in ordens:
            total = round(total, 2)
            situacao = relatorios.situacao_da_os(pagamento_id, vencimento, pago)
            if pagamento_id:
                com += 1
                total_com += total
            else:
                sem += 1
                total_sem += total
            linhas.append((f"{os_id:04d}", nome, vencimentos.iso_para_br(data), itens, moeda(total), situacao))
            etiquetas.append(etiquetas_por_situacao.get(situacao))
            csv_linhas.append([f"{os_id:04d}", nome, vencimentos.iso_para_br(data), itens,
                               relatorios.valor_csv(total), situacao])
        (v1, d1), (v2, d2), (v3, d3) = self.cartoes_os
        v1.configure(text=str(len(ordens)))
        d1.configure(text=moeda(round(total_com + total_sem, 2)))
        v2.configure(text=str(sem))
        d2.configure(text=moeda(round(total_sem, 2)))
        v3.configure(text=str(com))
        d3.configure(text=moeda(round(total_com, 2)))
        self._preencher_tabela(self.tabela_os, linhas, etiquetas)
        self.blocos["Pedidos (OS)"] = [
            cabecalho_periodo,
            ("Pedidos (OS)", ["OS", "Cliente", "Data", "Itens", "Total", "Pagamento"], csv_linhas),
        ]

    def _vencimentos(self, inicio, fim, cabecalho_periodo):
        inicio_data, fim_data = date.fromisoformat(inicio), date.fromisoformat(fim)
        achados = []
        for (_, nome, telefone, tipo, descricao, capacidade, serie,
             referencia) in equipamento.listar_com_contato():
            venc = vencimentos.calcular_vencimento(referencia)
            if inicio_data <= venc <= fim_data:
                achados.append((venc, nome, telefone or "", _texto_equipamento(tipo, descricao, capacidade),
                                serie or "", vencimentos.situacao(venc)))
        achados.sort(key=lambda a: (a[0], a[1].lower()))
        ja_vencidos = sum(1 for a in achados if a[5] == "Vencido")
        (v1, d1), (v2, d2) = self.cartoes_venc
        v1.configure(text=str(len(achados)))
        d1.configure(text="equipamentos com vencimento no período")
        v2.configure(text=str(ja_vencidos))
        d2.configure(text="ainda sem renovação")
        etiquetas = [{"Vencido": "vencido", "Vence em breve": "breve"}.get(a[5]) for a in achados]
        linhas = [(a[1], a[2], a[3], a[4], a[0].strftime("%d/%m/%Y"), a[5]) for a in achados]
        self._preencher_tabela(self.tabela_venc, linhas, etiquetas)
        self.blocos["Vencimentos"] = [
            cabecalho_periodo,
            ("Vencimentos no período",
             ["Cliente", "Telefone", "Equipamento", "Nº de série", "Vencimento", "Situação"],
             [list(linha) for linha in linhas]),
        ]

    # ---------- Exportar ----------
    def _exportar(self):
        if self.periodo is None:
            return
        aba = self.abas.get()
        inicio, fim = self.periodo
        sugestao = (
            f"relatorio-{aba.lower().replace(' ', '-').replace('(', '').replace(')', '')}"
            f"-{inicio}-a-{fim}.csv"
        )
        caminho = filedialog.asksaveasfilename(
            title="Exportar relatório", defaultextension=".csv", initialfile=sugestao,
            filetypes=[("Planilha CSV", "*.csv")],
        )
        if not caminho:
            return
        try:
            relatorios.escrever_csv(caminho, self.blocos[aba])
        except OSError as erro:
            messagebox.showerror("Erro", f"Não foi possível salvar o arquivo:\n{erro}")
            return
        messagebox.showinfo("Exportado", f"Relatório salvo em:\n{caminho}")