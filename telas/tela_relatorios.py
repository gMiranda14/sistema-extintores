import os
from datetime import date, datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk
from modelos import relatorio
from regras import documentos, financeiro, preferencias, relatorios, validadores, vencimentos

# Cores de situação: (modo claro, modo escuro)
COR_VENCIDO = ("#c0392b", "#ff6b6b")
COR_BREVE = ("#b35c00", "#ffb347")
COR_PAGO = ("#2e7d4f", "#6bcb77")
COR_CABECALHO = ("#6b7280", "#9ca3af")
COR_LINHA = ("#d9dde3", "#3a3f45")
COR_SITUACAO = {
    "Vencido": COR_VENCIDO, "Atrasado": COR_VENCIDO,
    "Vence em breve": COR_BREVE, "Pendente": COR_BREVE,
    "Em dia": COR_PAGO, "Pago": COR_PAGO,
}

TIPOS = ["Clientes", "Faturamento", "Vencimentos", "Equipamentos"]
PERIODOS = ["Este mês", "Mês anterior", "Este ano", "Personalizado"]
POR_PAGINA = ["10", "25", "50", "100"]
# Tipos de relatório que têm PDF e visualização por linha
COM_ACOES = {"Clientes", "Equipamentos"}
ANCORAS = {"w": "w", "center": "center", "e": "e"}


def _ligar_mascara_data(entrada):
    def mascarar(evento=None):
        texto = entrada.get()
        novo = validadores.mascarar_data(texto)
        if novo != texto:
            entrada.delete(0, "end")
            entrada.insert(0, novo)
            entrada.icursor("end")

    entrada.bind("<KeyRelease>", mascarar)


class JanelaConfiguracao(ctk.CTkToplevel):
    """Dados da empresa que aparecem no alto de todos os PDFs."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Configurar relatório")
        self.geometry("460x420")
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        ctk.CTkLabel(self, text="Dados da empresa nos relatórios", font=("Arial", 16, "bold")).pack(
            anchor="w", padx=25, pady=(22, 0)
        )
        ctk.CTkLabel(
            self, text="Aparecem no alto do PDF. Ficam só neste computador.",
            text_color="gray", anchor="w",
        ).pack(anchor="w", padx=25)
        dados = preferencias.obter("empresa", {}) or {}
        self.campos = {}
        for chave, rotulo in (("nome", "Nome da empresa"), ("cnpj", "CNPJ"),
                              ("telefone", "Telefone"), ("endereco", "Endereço")):
            ctk.CTkLabel(self, text=rotulo, anchor="w").pack(fill="x", padx=25, pady=(10, 0))
            campo = ctk.CTkEntry(self)
            campo.pack(fill="x", padx=25)
            campo.insert(0, dados.get(chave, ""))
            self.campos[chave] = campo
        botoes = ctk.CTkFrame(self, fg_color="transparent")
        botoes.pack(fill="x", padx=25, pady=22)
        ctk.CTkButton(botoes, text="Salvar", command=self._salvar).pack(side="left", padx=(0, 10))
        ctk.CTkButton(botoes, text="Cancelar", fg_color="gray", command=self.destroy).pack(side="left")
        self.after(150, self._focar)

    def _focar(self):
        if self.winfo_exists():
            self.lift()
            self.grab_set()
            self.campos["nome"].focus_set()

    def _salvar(self):
        preferencias.definir("empresa", {c: e.get().strip() for c, e in self.campos.items()})
        self.destroy()


class JanelaVisualizacao(ctk.CTkToplevel):
    """Mostra o relatório na tela, com o mesmo conteúdo do PDF."""

    def __init__(self, master, titulo, texto, ao_gerar_pdf):
        super().__init__(master)
        self.title(titulo)
        self.geometry("980x700")
        self.transient(master.winfo_toplevel())
        caixa = ctk.CTkTextbox(self, font=("Consolas", 12), wrap="none")
        caixa.pack(fill="both", expand=True, padx=15, pady=(15, 0))
        caixa.insert("1.0", texto)
        caixa.configure(state="disabled")
        botoes = ctk.CTkFrame(self, fg_color="transparent")
        botoes.pack(fill="x", padx=15, pady=12)
        ctk.CTkButton(botoes, text="Gerar PDF", command=ao_gerar_pdf).pack(side="left", padx=(0, 10))
        ctk.CTkButton(botoes, text="Fechar", fg_color="gray", command=self.destroy).pack(side="left")
        self.after(150, lambda: self.winfo_exists() and self.lift())


class TelaRelatorios(ctk.CTkFrame):
    """Relatórios em lista: escolha o tipo, busque e gere o PDF da lista ou de uma linha."""

    def __init__(self, master, obter_usuario=lambda: "sistema"):
        super().__init__(master)
        self.obter_usuario = obter_usuario
        self.colunas = []
        self.linhas = []
        self.filtradas = []
        self.extras = {}
        self.periodo = None
        self.pagina = 0
        self._montar_cabecalho()
        self._montar_filtros()
        self._montar_lista()
        self._montar_rodape()
        self._escolher_periodo("Este mês")

    def atualizar(self):
        """Chamada pelo menu sempre que a tela é aberta."""
        self._carregar(silencioso=True)

    # ---------- Montagem ----------
    def _montar_cabecalho(self):
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=15, pady=(15, 5))
        ctk.CTkLabel(topo, text="Relatórios", font=("Arial", 20, "bold")).pack(side="left")
        ctk.CTkButton(topo, text="Configurar relatório", command=self._configurar).pack(side="right")

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=15, pady=(0, 5))
        self.seletor = ctk.CTkSegmentedButton(barra, values=PERIODOS, command=self._escolher_periodo)
        self.seletor.pack(side="left")
        ctk.CTkLabel(barra, text="De").pack(side="left", padx=(15, 4))
        self.campo_de = ctk.CTkEntry(barra, width=105, placeholder_text="dd/mm/aaaa")
        self.campo_de.pack(side="left")
        _ligar_mascara_data(self.campo_de)
        ctk.CTkLabel(barra, text="até").pack(side="left", padx=(10, 4))
        self.campo_ate = ctk.CTkEntry(barra, width=105, placeholder_text="dd/mm/aaaa")
        self.campo_ate.pack(side="left")
        _ligar_mascara_data(self.campo_ate)
        ctk.CTkButton(barra, text="Gerar", width=80, command=self._carregar).pack(side="left", padx=(10, 0))

    def _montar_filtros(self):
        quadro = ctk.CTkFrame(self)
        quadro.pack(fill="x", padx=15, pady=(8, 5))
        self.tipo = ctk.CTkComboBox(quadro, values=TIPOS, state="readonly", width=170,
                                    command=lambda valor: self._carregar())
        self.tipo.set("Clientes")
        self.tipo.pack(side="left", padx=12, pady=12)
        self.busca = ctk.CTkEntry(quadro, placeholder_text="Buscar...")
        self.busca.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.busca.bind("<Return>", lambda evento: self._filtrar())
        ctk.CTkButton(quadro, text="Buscar", width=90, command=self._filtrar).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(quadro, text="Exibição:").pack(side="left", padx=(10, 4))
        self.por_pagina = ctk.CTkComboBox(quadro, values=POR_PAGINA, state="readonly", width=75,
                                          command=lambda valor: self._filtrar(manter_busca=True))
        self.por_pagina.set("25")
        self.por_pagina.pack(side="left", padx=(0, 10))
        ctk.CTkButton(quadro, text="PDF da lista", width=110, command=self._pdf_da_lista).pack(
            side="left", padx=(0, 12)
        )
        self.resumo = ctk.CTkLabel(self, text="", text_color="gray", anchor="w")
        self.resumo.pack(fill="x", padx=20, pady=(0, 2))

    def _montar_lista(self):
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.area.pack(fill="both", expand=True, padx=15, pady=(0, 5))
        self._layout = None  # tipo e colunas que a lista está mostrando agora
        self._pool = []  # linhas já criadas, reaproveitadas a cada busca ou troca de página
        self._mensagem_vazia = None

    def _montar_rodape(self):
        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.pack(fill="x", padx=15, pady=(0, 12))
        self.botao_anterior = ctk.CTkButton(rodape, text="Anterior", width=90, fg_color="gray",
                                            command=lambda: self._mudar_pagina(-1))
        self.botao_anterior.pack(side="left")
        self.indicador = ctk.CTkLabel(rodape, text="", text_color="gray")
        self.indicador.pack(side="left", padx=15)
        self.botao_proxima = ctk.CTkButton(rodape, text="Próxima", width=90, fg_color="gray",
                                           command=lambda: self._mudar_pagina(1))
        self.botao_proxima.pack(side="left")

    # ---------- Período ----------
    def _escolher_periodo(self, nome):
        self.seletor.set(nome)
        if nome == "Personalizado":
            return
        if nome == "Este mês":
            inicio, fim = relatorios.periodo_este_mes()
        elif nome == "Mês anterior":
            inicio, fim = relatorios.periodo_mes_anterior()
        else:
            inicio, fim = relatorios.periodo_este_ano()
        for campo, data in ((self.campo_de, inicio), (self.campo_ate, fim)):
            campo.delete(0, "end")
            campo.insert(0, data.strftime("%d/%m/%Y"))
        self._carregar()

    def _ler_periodo(self, silencioso=False):
        inicio = vencimentos.br_para_iso(self.campo_de.get().strip())
        fim = vencimentos.br_para_iso(self.campo_ate.get().strip())
        if inicio is None or fim is None:
            if not silencioso:
                messagebox.showwarning("Atenção", "Informe as duas datas do período no formato dd/mm/aaaa.")
            return None
        if fim < inicio:
            if not silencioso:
                messagebox.showwarning("Atenção", "A data final não pode ser anterior à data inicial.")
            return None
        return inicio, fim

    # ---------- Carga dos dados ----------
    def _carregar(self, silencioso=False):
        periodo = self._ler_periodo(silencioso)
        if periodo is None:
            return
        self.periodo = periodo
        tipo = self.tipo.get()
        carregar = {"Clientes": self._dados_clientes, "Faturamento": self._dados_faturamento,
                    "Vencimentos": self._dados_vencimentos, "Equipamentos": self._dados_equipamentos}[tipo]
        self.colunas, self.linhas, self.resumo_base, self.extras = carregar(*periodo)
        self.pagina = 0
        self._filtrar()

    def _dados_clientes(self, inicio, fim):
        ativos = relatorio.clientes_atendidos(inicio, fim)
        colunas = [("Cliente", 4, "w"), ("Equipamentos", 2, "center"), ("Pedidos (OS)", 2, "center"),
                   ("Pagamentos", 2, "center"), ("Total faturado", 2, "e")]
        linhas = [
            {"id": cid, "celulas": [nome, qeq, qos, qpag, documentos.moeda(total)], "cores": {}}
            for cid, nome, qos, qpag, total, qeq in ativos
        ]
        total = round(sum(a[4] for a in ativos), 2)
        equipamentos = sum(a[5] for a in ativos)
        resumo = (f"{len(ativos)} cliente(s) ativo(s) de {relatorio.total_clientes()} cadastrados "
                  f"(com pedido ou pagamento no período)  ·  faturado: {documentos.moeda(total)}")
        extras = {"resumos": [f"Clientes ativos: {len(ativos)}",
                              f"Equipamentos desses clientes: {equipamentos}",
                              f"Total faturado: {documentos.moeda(total)}"],
                  "tabelas": []}
        return colunas, linhas, resumo, extras

    def _dados_faturamento(self, inicio, fim):
        pagamentos = relatorio.pagamentos_do_periodo(inicio, fim)
        faturado, em_aberto, em_atraso, atrasados = relatorios.resumir_faturamento(pagamentos)
        por_forma = relatorio.recebido_por_forma(inicio, fim)
        recebido = round(sum(l[2] for l in por_forma), 2)
        por_servico = relatorio.faturado_por_servico(inicio, fim)
        sem_pagamento, total_sem_pagamento = relatorio.os_sem_pagamento(inicio, fim)
        colunas = [("Cliente", 4, "w"), ("Forma", 2, "w"), ("Serviço em", 2, "center"),
                   ("Vencimento", 2, "center"), ("Pago em", 2, "center"),
                   ("Situação", 2, "center"), ("Total", 2, "e")]
        linhas = []
        for pid, nome, forma, data_servico, venc, pago, total in pagamentos:
            situacao = financeiro.status_pagamento(venc, pago)
            linhas.append({"id": pid, "cores": {5: COR_SITUACAO[situacao]}, "celulas": [
                nome, forma or "-", vencimentos.iso_para_br(data_servico), vencimentos.iso_para_br(venc) or "-",
                vencimentos.iso_para_br(pago) or "-", situacao, documentos.moeda(total)]})
        moeda = documentos.moeda
        resumo = (f"Faturado: {moeda(faturado)}  ·  Recebido: {moeda(recebido)}  ·  "
                  f"Em aberto: {moeda(em_aberto)} ({atrasados} em atraso)  ·  "
                  f"OS sem pagamento: {moeda(total_sem_pagamento)} ({sem_pagamento})")
        extras = {
            "resumos": [f"Faturado no período: {moeda(faturado)}", f"Recebido no período: {moeda(recebido)}",
                        f"Em aberto: {moeda(em_aberto)} (em atraso: {moeda(em_atraso)})",
                        f"Pedidos (OS) sem pagamento: {moeda(total_sem_pagamento)} ({sem_pagamento} OS)"],
            "tabelas": [
                ("Recebido por forma de pagamento", ["Forma", "Pagamentos", "Total"],
                 [[forma or "Sem forma", qtd, moeda(total)] for forma, qtd, total in por_forma],
                 [4, 2, 2.5], ["e", "c", "d"]),
                ("Faturado por serviço", ["Serviço", "Itens", "Total"],
                 [[documentos.nome_servico(t), itens, moeda(total)] for t, itens, total in por_servico],
                 [4, 2, 2.5], ["e", "c", "d"]),
            ],
        }
        return colunas, linhas, resumo, extras

    def _dados_vencimentos(self, inicio, fim):
        inicio_data, fim_data = date.fromisoformat(inicio), date.fromisoformat(fim)
        achados = []
        for (_, _, nome, telefone, tipo, descricao, capacidade, serie, referencia) in relatorio.equipamentos():
            if not referencia:
                continue
            venc = vencimentos.calcular_vencimento(referencia)
            if inicio_data <= venc <= fim_data:
                achados.append((venc, nome, telefone or "", documentos.texto_equipamento(tipo, descricao, capacidade),
                                serie or "", vencimentos.situacao(venc)))
        achados.sort(key=lambda a: (a[0], a[1].lower()))
        colunas = [("Cliente", 3, "w"), ("Telefone", 2, "w"), ("Equipamento", 4, "w"),
                   ("Nº de série", 2, "w"), ("Vencimento", 2, "center"), ("Situação", 2, "center")]
        linhas = [{"id": None, "cores": {5: COR_SITUACAO[a[5]]}, "celulas": [
            a[1], a[2] or "-", a[3], a[4] or "-", a[0].strftime("%d/%m/%Y"), a[5]]} for a in achados]
        ja_vencidos = sum(1 for a in achados if a[5] == "Vencido")
        resumo = f"{len(achados)} equipamento(s) com vencimento no período, {ja_vencidos} já vencido(s)"
        extras = {"resumos": [f"Equipamentos que vencem no período: {len(achados)}",
                              f"Já vencidos, sem renovação: {ja_vencidos}"], "tabelas": []}
        return colunas, linhas, resumo, extras

    def _dados_equipamentos(self, inicio, fim):
        todos = relatorio.equipamentos()
        colunas = [("Nº de série", 2, "w"), ("Tipo", 2, "w"), ("Descrição", 4, "w"),
                   ("Cliente", 4, "w"), ("Vencimento", 2, "center"), ("Situação", 2, "center")]
        linhas = []
        for eid, _, nome, _, tipo, descricao, capacidade, serie, referencia in todos:
            if referencia:
                venc = vencimentos.calcular_vencimento(referencia)
                situacao, texto_venc = vencimentos.situacao(venc), venc.strftime("%d/%m/%Y")
            else:
                situacao, texto_venc = "Sem data", "-"
            linhas.append({"id": eid, "cores": {5: COR_SITUACAO.get(situacao, COR_CABECALHO)}, "celulas": [
                serie or "-", documentos.NOMES_TIPO.get(tipo, tipo),
                " ".join(p for p in (descricao, capacidade) if p) or "-", nome, texto_venc, situacao]})
        resumo = f"{len(todos)} equipamento(s) cadastrado(s)  ·  o período não se aplica a esta lista"
        extras = {"resumos": [f"Equipamentos cadastrados: {len(todos)}"], "tabelas": []}
        return colunas, linhas, resumo, extras

    # ---------- Busca, paginação e desenho da lista ----------
    def _filtrar(self, manter_busca=False):
        termo = relatorios.normalizar(self.busca.get().strip())
        if termo:
            self.filtradas = [l for l in self.linhas
                              if termo in relatorios.normalizar(" ".join(str(c) for c in l["celulas"]))]
        else:
            self.filtradas = list(self.linhas)
        if not manter_busca:
            self.pagina = 0
        self._desenhar()

    def _mudar_pagina(self, passo):
        self.pagina += passo
        self._desenhar()

    def _desenhar(self):
        por_pagina = int(self.por_pagina.get())
        paginas = max(1, -(-len(self.filtradas) // por_pagina))
        self.pagina = max(0, min(self.pagina, paginas - 1))
        inicio = self.pagina * por_pagina
        visiveis = self.filtradas[inicio:inicio + por_pagina]

        tipo = self.tipo.get()
        com_acoes = tipo in COM_ACOES
        layout = (tipo, tuple(c[0] for c in self.colunas))
        if layout != self._layout:  # mudou o tipo de relatório: monta cabeçalho e linhas de novo
            self._montar_cabecalho_da_lista(com_acoes)
            self._layout = layout

        # Só cria linhas que ainda faltam; as que já existem são reaproveitadas
        while len(self._pool) < len(visiveis):
            self._pool.append(self._criar_linha(len(self._pool), com_acoes))
        for numero, linha_widgets in enumerate(self._pool):
            if numero < len(visiveis):
                self._preencher_linha(linha_widgets, visiveis[numero])
                for widget in linha_widgets["todos"]:
                    widget.grid()
            else:
                for widget in linha_widgets["todos"]:
                    widget.grid_remove()
        if self.filtradas:
            self._mensagem_vazia.grid_remove()
        else:
            self._mensagem_vazia.grid()

        complemento = f"  ·  {len(self.filtradas)} na busca" if len(self.filtradas) != len(self.linhas) else ""
        self.resumo.configure(text=self.resumo_base + complemento)
        primeiro = inicio + 1 if self.filtradas else 0
        self.indicador.configure(
            text=f"Mostrando {primeiro}-{inicio + len(visiveis)} de {len(self.filtradas)}  ·  página {self.pagina + 1} de {paginas}")
        self.botao_anterior.configure(state="normal" if self.pagina > 0 else "disabled")
        self.botao_proxima.configure(state="normal" if self.pagina < paginas - 1 else "disabled")

    def _montar_cabecalho_da_lista(self, com_acoes):
        for widget in self.area.winfo_children():
            widget.destroy()
        self._pool = []
        total_colunas = len(self.colunas) + (1 if com_acoes else 0)
        for posicao, (titulo, peso, alinhamento) in enumerate(self.colunas):
            self.area.columnconfigure(posicao, weight=peso)
            ctk.CTkLabel(self.area, text=titulo.upper(), font=("Arial", 11, "bold"),
                         text_color=COR_CABECALHO, anchor=ANCORAS[alinhamento]).grid(
                row=0, column=posicao, sticky="ew", padx=8, pady=(8, 8))
        if com_acoes:
            self.area.columnconfigure(len(self.colunas), weight=0)
            ctk.CTkLabel(self.area, text="AÇÕES", font=("Arial", 11, "bold"),
                         text_color=COR_CABECALHO).grid(row=0, column=len(self.colunas), padx=8, pady=(8, 8))
        self._divisoria(1, total_colunas)
        self._mensagem_vazia = ctk.CTkLabel(self.area, text="Nenhum registro encontrado.", text_color="gray")
        self._mensagem_vazia.grid(row=2, column=0, columnspan=total_colunas, pady=30)
        self._mensagem_vazia.grid_remove()

    def _criar_linha(self, numero, com_acoes):
        """Cria os componentes de uma linha da lista. Eles serão reaproveitados."""
        linha_grade = 3 + numero * 2  # a linha 2 é da mensagem de lista vazia
        celulas = []
        for posicao in range(len(self.colunas)):
            rotulo = ctk.CTkLabel(
                self.area, text="", anchor=ANCORAS[self.colunas[posicao][2]], justify="left",
                font=("Arial", 13, "bold" if posicao == 0 else "normal"))
            rotulo.grid(row=linha_grade, column=posicao, sticky="ew", padx=8, pady=11)
            celulas.append(rotulo)
        todos = list(celulas)
        botao_pdf = botao_ver = None
        if com_acoes:
            acoes = ctk.CTkFrame(self.area, fg_color="transparent")
            acoes.grid(row=linha_grade, column=len(self.colunas), padx=8)
            botao_pdf = ctk.CTkButton(acoes, text="PDF", width=52, height=30)
            botao_pdf.pack(side="left", padx=(0, 6))
            botao_ver = ctk.CTkButton(acoes, text="Ver", width=52, height=30, fg_color="transparent",
                                      border_width=1, text_color=("#1a1a1a", "#f2f2f2"))
            botao_ver.pack(side="left")
            todos.append(acoes)
        divisoria = self._divisoria(linha_grade + 1, len(self.colunas) + (1 if com_acoes else 0))
        todos.append(divisoria)
        return {"celulas": celulas, "pdf": botao_pdf, "ver": botao_ver, "todos": todos}

    @staticmethod
    def _cor_da_celula(linha, posicao):
        return linha["cores"].get(posicao, ("#1a1a1a", "#f2f2f2"))

    def _preencher_linha(self, widgets, linha):
        for posicao, (rotulo, celula) in enumerate(zip(widgets["celulas"], linha["celulas"])):
            rotulo.configure(text=str(celula), text_color=self._cor_da_celula(linha, posicao))
        if widgets["pdf"] is not None:
            identificador = linha["id"]
            widgets["pdf"].configure(command=lambda i=identificador: self._pdf_da_linha(i))
            widgets["ver"].configure(command=lambda i=identificador: self._ver_linha(i))

    def _divisoria(self, linha, colunas):
        divisoria = ctk.CTkFrame(self.area, height=1, fg_color=COR_LINHA, corner_radius=0)
        divisoria.grid(row=linha, column=0, columnspan=colunas, sticky="ew")
        return divisoria

    # ---------- Montagem dos documentos ----------
    def _empresa(self):
        return preferencias.obter("empresa", {}) or {}

    def _documento_da_lista(self):
        tipo = self.tipo.get()
        inicio, fim = self.periodo
        subtitulos = []
        if tipo != "Equipamentos":
            subtitulos.append(f"Período: {vencimentos.iso_para_br(inicio)} a {vencimentos.iso_para_br(fim)}")
        if self.busca.get().strip():
            subtitulos.append(f"Busca: {self.busca.get().strip()}")
        pesos = [peso for _, peso, _ in self.colunas]
        alinhamentos = [{"w": "e", "center": "c", "e": "d"}[a] for _, _, a in self.colunas]
        elementos = documentos.documento_lista(
            self._empresa(), self.obter_usuario(), datetime.now(), f"Relatório de {tipo.lower()}",
            subtitulos, [t for t, _, _ in self.colunas], [l["celulas"] for l in self.filtradas],
            pesos, alinhamentos, self.extras["resumos"], self.extras["tabelas"])
        return elementos, f"relatorio-{relatorios.nome_de_arquivo(tipo)}"

    def _documento_da_linha(self, identificador):
        tipo = self.tipo.get()
        inicio, fim = self.periodo
        if tipo == "Clientes":
            cliente = relatorio.dados_do_cliente(identificador)
            ordens = []
            for ordem in relatorio.ordens_do_cliente(identificador, inicio, fim):
                ordem["situacao"] = relatorios.situacao_da_os(ordem["pagamento_id"], ordem["vencimento"], ordem["pago"])
                ordem["total"] = round(sum(i[6] for i in ordem["itens"]), 2)
                ordens.append(ordem)
            elementos = documentos.documento_cliente(
                self._empresa(), self.obter_usuario(), datetime.now(), cliente, inicio, fim, ordens)
            return elementos, f"relatorio-os-{relatorios.nome_de_arquivo(cliente['nome'])}"
        equipamento = relatorio.dados_do_equipamento(identificador)
        cliente = relatorio.dados_do_cliente(equipamento["cliente_id"])
        if equipamento["referencia_iso"]:
            venc = vencimentos.calcular_vencimento(equipamento["referencia_iso"])
            equipamento["vencimento_iso"], equipamento["situacao"] = venc.isoformat(), vencimentos.situacao(venc)
        else:
            equipamento["vencimento_iso"], equipamento["situacao"] = None, "Sem data"
        historico = [
            (data, origem, tipo_servico, relatorios.situacao_da_os(pid, venc_p, pago), valor)
            for data, origem, tipo_servico, valor, pid, venc_p, pago in relatorio.historico_do_equipamento(identificador)
        ]
        elementos = documentos.documento_equipamento(
            self._empresa(), self.obter_usuario(), datetime.now(), cliente, equipamento, historico)
        return elementos, f"relatorio-equipamento-{relatorios.nome_de_arquivo(equipamento['numero_serie'] or str(identificador))}"

    # ---------- Ações ----------
    def _configurar(self):
        JanelaConfiguracao(self)

    def _pdf_da_lista(self):
        if self.periodo is None:
            return
        elementos, nome = self._documento_da_lista()
        self._salvar_pdf(elementos, nome, f"Relatório de {self.tipo.get().lower()}")

    def _pdf_da_linha(self, identificador):
        elementos, nome = self._documento_da_linha(identificador)
        self._salvar_pdf(elementos, nome, nome.replace("-", " "))

    def _ver_linha(self, identificador):
        elementos, nome = self._documento_da_linha(identificador)
        JanelaVisualizacao(self, "Visualizar relatório", documentos.para_texto(elementos),
                           lambda: self._salvar_pdf(elementos, nome, nome.replace("-", " ")))

    def _salvar_pdf(self, elementos, nome, titulo):
        inicio, fim = self.periodo
        sugestao = f"{nome}-{inicio}-a-{fim}.pdf" if self.tipo.get() != "Equipamentos" else f"{nome}.pdf"
        caminho = filedialog.asksaveasfilename(
            title="Salvar relatório em PDF", defaultextension=".pdf", initialfile=sugestao,
            filetypes=[("Arquivo PDF", "*.pdf")])
        if not caminho:
            return
        try:
            documentos.gravar_pdf(elementos, caminho, titulo)
        except OSError as erro:
            messagebox.showerror("Erro", f"Não foi possível salvar o arquivo:\n{erro}")
            return
        if messagebox.askyesno("PDF gerado", f"Relatório salvo em:\n{caminho}\n\nAbrir o PDF agora?"):
            try:
                os.startfile(caminho)  # só existe no Windows
            except (AttributeError, OSError):
                pass