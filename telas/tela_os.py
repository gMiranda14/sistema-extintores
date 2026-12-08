import unicodedata
from datetime import date
from tkinter import ttk, messagebox
import customtkinter as ctk
from modelos import cliente, equipamento, ordem_servico
from regras import financeiro, validadores, vencimentos
from telas.tela_equipamentos import SeletorCliente

TIPOS = {"Extintor": "extintor", "Mangueira": "mangueira"}
SERVICOS_POR_TIPO = {
    "Extintor": {"Venda": "venda_extintor", "Manutenção": "manutencao"},
    "Mangueira": {
        "Venda": "venda_mangueira", "Teste": "teste_mangueira", "Manutenção": "manutencao",
    },
}
NOMES_SERVICO = {
    "venda_extintor": "Venda de extintor",
    "venda_mangueira": "Venda de mangueira",
    "teste_mangueira": "Teste de mangueira",
    "manutencao": "Manutenção",
}
NOMES_TIPO = {"extintor": "Extintor", "mangueira": "Mangueira"}


def _normalizar(texto):
    decomposto = unicodedata.normalize("NFD", texto)
    sem_acento = "".join(c for c in decomposto if unicodedata.category(c) != "Mn")
    return sem_acento.lower()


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


class JanelaOS(ctk.CTkToplevel):
    """Janela para criar uma ordem de serviço com vários equipamentos de uma vez."""

    def __init__(self, master):
        super().__init__(master)
        self.withdraw()  # fica escondida: só aparece quando for aberta
        self.ao_concluir = None
        self.id_os = None  # com um número, a janela está editando essa OS
        self.cliente_fixo = None
        self.itens = []
        self.rotulo_para_id = {}
        self.valor_sugerido = ""

        self.title("Nova ordem de serviço")
        self.geometry("980x760")
        self.transient(master.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.fechar)

        self._montar_dados()
        self._montar_itens()
        self._montar_rodape()
        self._tipo_mudou("Extintor")

    def abrir(self, ao_concluir, id_os=None):
        """Mostra a janela, vazia (OS nova) ou com os dados de uma OS (edição).

        A janela é montada uma vez só e reaproveitada: abrir fica instantâneo."""
        self.ao_concluir = ao_concluir
        self.id_os = id_os
        self.cliente_fixo = None
        self.itens = []
        self.valor_sugerido = ""
        self._limpar_campos()
        self._carregar_clientes()  # sempre, para os clientes novos aparecerem
        if id_os is None:
            self.title("Nova ordem de serviço")
            self.titulo_cliente.configure(text="Cliente *")
            self.rotulo_cliente.grid_remove()
            self.campo_cliente.grid()
            self.botao_salvar.configure(text="Salvar OS")
            self.campo_data.insert(0, date.today().strftime("%d/%m/%Y"))
        else:
            self.titulo_cliente.configure(text="Cliente (não pode ser trocado)")
            self.campo_cliente.grid_remove()
            self.rotulo_cliente.grid()
            self.botao_salvar.configure(text="Salvar alterações")
            self._carregar_da_os()
        self._tipo_mudou("Extintor")
        self._atualizar_itens()
        self.deiconify()
        self.lift()
        self.after(100, self._focar)

    def fechar(self):
        self.grab_release()
        self.withdraw()

    def _limpar_campos(self):
        self.campo_cliente.set("")
        for campo in (self.campo_data, self.campo_obs, self.campo_descricao, self.campo_capacidade,
                      self.campo_serie, self.campo_manutencao, self.campo_valor):
            campo.delete(0, "end")
        self.campo_tipo.set("Extintor")
        self.dica.configure(text="")

    def _focar(self):
        if self.winfo_exists():
            self.lift()
            self.focus()
            self.grab_set()

    # ---------- Montagem ----------
    def _rotulo(self, pai, texto, linha, coluna, largura=1):
        ctk.CTkLabel(pai, text=texto).grid(
            row=linha, column=coluna, columnspan=largura,
            sticky="w", padx=5, pady=(8, 0),
        )

    def _montar_dados(self):
        quadro = ctk.CTkFrame(self, fg_color="transparent")
        quadro.pack(fill="x", padx=15, pady=(15, 0))
        quadro.columnconfigure((0, 1, 2, 3), weight=1, uniform="col")

        self.titulo_cliente = ctk.CTkLabel(quadro, text="Cliente *")
        self.titulo_cliente.grid(row=0, column=0, columnspan=3, sticky="w", padx=5, pady=(8, 0))
        self.campo_cliente = SeletorCliente(quadro)
        self.campo_cliente.grid(row=1, column=0, columnspan=3, sticky="ew", padx=5)
        self.rotulo_cliente = ctk.CTkLabel(quadro, text="", anchor="w", font=("Arial", 14, "bold"))
        self.rotulo_cliente.grid(row=1, column=0, columnspan=3, sticky="ew", padx=5)
        self.rotulo_cliente.grid_remove()

        self._rotulo(quadro, "Data da OS *", 0, 3)
        self.campo_data = ctk.CTkEntry(quadro, placeholder_text="dd/mm/aaaa")
        self.campo_data.grid(row=1, column=3, sticky="ew", padx=5)
        _ligar_mascara_data(self.campo_data)

        self._rotulo(quadro, "Observação (opcional)", 2, 0, 4)
        self.campo_obs = ctk.CTkEntry(quadro)
        self.campo_obs.grid(row=3, column=0, columnspan=4, sticky="ew", padx=5)

    def _montar_itens(self):
        ctk.CTkLabel(
            self, text="Equipamentos desta OS", font=("Arial", 16, "bold")
        ).pack(anchor="w", padx=15, pady=(18, 0))

        linha = ctk.CTkFrame(self, fg_color="transparent")
        linha.pack(fill="x", padx=15)
        linha.columnconfigure((0, 1, 2, 3), weight=1, uniform="col")

        self._rotulo(linha, "Tipo", 0, 0)
        self.campo_tipo = ctk.CTkComboBox(
            linha, values=list(TIPOS), state="readonly", command=self._tipo_mudou
        )
        self.campo_tipo.set("Extintor")
        self.campo_tipo.grid(row=1, column=0, sticky="ew", padx=5)

        self._rotulo(linha, "Serviço", 0, 1)
        self.campo_servico = ctk.CTkComboBox(
            linha, values=[], state="readonly", command=lambda valor: self._sugerir_valor()
        )
        self.campo_servico.grid(row=1, column=1, sticky="ew", padx=5)

        self._rotulo(linha, "Descrição (ex.: pó químico ABC)", 0, 2)
        self.campo_descricao = ctk.CTkEntry(linha)
        self.campo_descricao.grid(row=1, column=2, sticky="ew", padx=5)
        self.campo_descricao.bind("<FocusOut>", lambda evento: self._sugerir_valor())

        self._rotulo(linha, "Capacidade (ex.: 6 kg)", 0, 3)
        self.campo_capacidade = ctk.CTkEntry(linha)
        self.campo_capacidade.grid(row=1, column=3, sticky="ew", padx=5)
        self.campo_capacidade.bind("<FocusOut>", lambda evento: self._sugerir_valor())

        self._rotulo(linha, "Nº de série * (único)", 2, 0)
        self.campo_serie = ctk.CTkEntry(linha)
        self.campo_serie.grid(row=3, column=0, sticky="ew", padx=5)
        self.campo_serie.bind("<FocusOut>", lambda evento: self._preencher_pela_serie())

        self._rotulo(linha, "Última manutenção (vazio = data da OS)", 2, 1)
        self.campo_manutencao = ctk.CTkEntry(linha, placeholder_text="dd/mm/aaaa")
        self.campo_manutencao.grid(row=3, column=1, sticky="ew", padx=5)
        _ligar_mascara_data(self.campo_manutencao)

        self._rotulo(linha, "Valor unitário", 2, 2)
        self.campo_valor = ctk.CTkEntry(linha, placeholder_text="0,00")
        self.campo_valor.grid(row=3, column=2, sticky="ew", padx=5)

        ctk.CTkButton(linha, text="Adicionar", command=self._adicionar_item).grid(
            row=3, column=3, sticky="ew", padx=5
        )
        for campo in (self.campo_serie, self.campo_manutencao, self.campo_valor):
            campo.bind("<Return>", lambda evento: self._adicionar_item())

        self.dica = ctk.CTkLabel(linha, text="", text_color="gray", anchor="w")
        self.dica.grid(row=4, column=0, columnspan=4, sticky="w", padx=5, pady=(4, 0))

        quadro = ctk.CTkFrame(self)
        quadro.pack(fill="both", expand=True, padx=15, pady=(10, 0))
        colunas = {
            "servico": ("Serviço", 150, "w"),
            "equipamento": ("Equipamento", 330, "w"),
            "serie": ("Nº de série", 120, "w"),
            "manutencao": ("Última manutenção", 140, "center"),
            "valor": ("Valor", 110, "e"),
        }
        self.tabela_itens = ttk.Treeview(
            quadro, columns=list(colunas), show="headings", height=6, selectmode="browse"
        )
        for chave, (texto, largura, ancora) in colunas.items():
            self.tabela_itens.heading(chave, text=texto)
            self.tabela_itens.column(chave, width=largura, minwidth=50, anchor=ancora)
        barra = ttk.Scrollbar(quadro, orient="vertical", command=self.tabela_itens.yview)
        self.tabela_itens.configure(yscrollcommand=barra.set)
        self.tabela_itens.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

    def _montar_rodape(self):
        faixa = ctk.CTkFrame(self, fg_color="transparent")
        faixa.pack(fill="x", padx=15, pady=(10, 0))
        ctk.CTkButton(
            faixa, text="Editar item selecionado", fg_color="gray",
            command=self._editar_item,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            faixa, text="Remover item selecionado", fg_color="gray",
            command=self._remover_item,
        ).pack(side="left")
        self.total = ctk.CTkLabel(faixa, text="Total: R$ 0,00", font=("Arial", 18, "bold"))
        self.total.pack(side="right")

        botoes = ctk.CTkFrame(self, fg_color="transparent")
        botoes.pack(fill="x", padx=15, pady=15)
        self.botao_salvar = ctk.CTkButton(botoes, text="Salvar OS", command=self._salvar)
        self.botao_salvar.pack(side="left", padx=(0, 10))
        ctk.CTkButton(botoes, text="Cancelar", fg_color="gray", command=self.fechar).pack(side="left")

    # ---------- Cliente, tipo e serviço ----------
    def _carregar_clientes(self):
        self.rotulo_para_id = {}
        clientes = cliente.listar_para_selecao()
        rotulos = [f"{nome} - {doc}" if doc else nome for _, nome, doc in clientes]
        itens = []
        for (id_, nome, doc), rotulo in zip(clientes, rotulos):
            if rotulos.count(rotulo) > 1:
                rotulo = f"{rotulo} (nº {id_})"
            self.rotulo_para_id[rotulo] = id_
            itens.append((rotulo, nome, doc or ""))
        self.campo_cliente.carregar(itens)

    def _cliente_escolhido(self):
        if self.cliente_fixo is not None:
            return self.cliente_fixo
        return self.rotulo_para_id.get(self.campo_cliente.get())

    def _carregar_da_os(self):
        """Edição: traz para a janela os dados e os itens da OS."""
        cliente_id, nome, data, observacao, itens = ordem_servico.buscar(self.id_os)
        self.cliente_fixo = cliente_id
        self.rotulo_cliente.configure(text=nome)
        self.campo_data.insert(0, vencimentos.iso_para_br(data))
        if observacao:
            self.campo_obs.insert(0, observacao)
        self.itens = itens
        self._atualizar_itens()
        self.title(f"Editar OS {self.id_os:04d}")

    def _tipo_mudou(self, tipo_nome):
        servicos = list(SERVICOS_POR_TIPO[tipo_nome])
        self.campo_servico.configure(values=servicos)
        self.campo_servico.set(servicos[0])
        self._sugerir_valor()

    def _tipo_servico(self):
        return SERVICOS_POR_TIPO[self.campo_tipo.get()].get(self.campo_servico.get())

    # ---------- Equipamento que já existe ----------
    def _preencher_pela_serie(self):
        """Em manutenção ou teste, o nº de série de um equipamento do cliente traz os dados dele."""
        serie = self.campo_serie.get().strip()
        cliente_id = self._cliente_escolhido()
        tipo_servico = self._tipo_servico()
        if not serie or cliente_id is None or tipo_servico is None:
            return
        if tipo_servico.startswith("venda"):
            return
        existente = equipamento.buscar_por_serie(TIPOS[self.campo_tipo.get()], serie)
        if existente is None or existente[1] != cliente_id:
            return
        _, _, _, descricao, capacidade = existente
        for campo, texto in ((self.campo_descricao, descricao), (self.campo_capacidade, capacidade)):
            campo.delete(0, "end")
            campo.insert(0, texto or "")
        self._sugerir_valor()
        if not self.dica.cget("text"):
            self.dica.configure(
                text="Equipamento já cadastrado: descrição e capacidade preenchidas."
            )

    # ---------- Valor sugerido pelo histórico do cliente ----------
    def _sugerir_valor(self):
        atual = self.campo_valor.get().strip()
        if atual and atual != self.valor_sugerido:
            return  # o valor foi digitado por você: não mexe
        cliente_id = self._cliente_escolhido()
        descricao = self.campo_descricao.get().strip()
        tipo_servico = self._tipo_servico()
        valor = None
        if cliente_id is not None and descricao and tipo_servico is not None:
            valor = ordem_servico.ultimo_valor(
                cliente_id, tipo_servico, TIPOS[self.campo_tipo.get()],
                descricao, self.campo_capacidade.get().strip(),
            )
        self.campo_valor.delete(0, "end")
        if valor is None:
            self.valor_sugerido = ""
            self.dica.configure(text="")
            return
        self.valor_sugerido = f"{valor:.2f}".replace(".", ",")
        self.campo_valor.insert(0, self.valor_sugerido)
        self.dica.configure(
            text="Valor sugerido: o último preço cobrado deste cliente neste produto. Pode alterar."
        )

    # ---------- Itens ----------
    def _aviso(self, texto):
        messagebox.showwarning("Atenção", texto, parent=self)

    def _adicionar_item(self):
        if self._cliente_escolhido() is None:
            self._aviso("Escolha o cliente antes de adicionar equipamentos.")
            return
        descricao = self.campo_descricao.get().strip()
        if not descricao:
            self._aviso("Informe a descrição do equipamento, por exemplo pó químico ABC.")
            return
        serie = self.campo_serie.get().strip()
        tipo = TIPOS[self.campo_tipo.get()]
        if serie and any(
            i["tipo"] == tipo and i["numero_serie"].casefold() == serie.casefold()
            for i in self.itens
        ):
            self._aviso(f"O número de série {serie} já foi adicionado nesta OS.")
            return
        erro = ordem_servico.validar_item(self._cliente_escolhido(), {
            "tipo_servico": self._tipo_servico(), "tipo": tipo, "descricao": descricao,
            "capacidade": self.campo_capacidade.get().strip(), "numero_serie": serie,
        }, self.id_os)
        if erro:
            self._aviso(erro)
            return

        texto_data = self.campo_manutencao.get().strip() or self.campo_data.get().strip()
        data_iso = vencimentos.br_para_iso(texto_data)
        if data_iso is None:
            self._aviso("A data da última manutenção é inválida. Use o formato dd/mm/aaaa.")
            return
        if date.fromisoformat(data_iso) > date.today():
            self._aviso("A data da última manutenção não pode estar no futuro.")
            return

        valor = financeiro.converter_valor(self.campo_valor.get().strip())
        if valor is None:
            self._aviso("Informe o valor unitário, por exemplo 80,00.")
            return

        self.itens.append({
            "tipo_servico": self._tipo_servico(),
            "tipo": tipo,
            "descricao": descricao,
            "capacidade": self.campo_capacidade.get().strip(),
            "numero_serie": serie,
            "data_ultima_manutencao": data_iso,
            "valor_unitario": valor,
        })
        # Para cadastrar vários iguais: só o número de série e a data voltam a ficar vazios
        self.campo_serie.delete(0, "end")
        self.campo_manutencao.delete(0, "end")
        self.campo_serie.focus_set()
        self._atualizar_itens()

    def _editar_item(self):
        """Tira o item da lista e leva os dados dele de volta para os campos, para corrigir."""
        selecao = self.tabela_itens.selection()
        if not selecao:
            self._aviso("Selecione um equipamento na lista.")
            return
        item = self.itens.pop(int(selecao[0]))
        tipo_nome = next(nome for nome, valor in TIPOS.items() if valor == item["tipo"])
        self.campo_tipo.set(tipo_nome)
        self._tipo_mudou(tipo_nome)
        servico_nome = next(
            nome for nome, valor in SERVICOS_POR_TIPO[tipo_nome].items()
            if valor == item["tipo_servico"]
        )
        self.campo_servico.set(servico_nome)
        textos = (
            (self.campo_descricao, item["descricao"] or ""),
            (self.campo_capacidade, item["capacidade"] or ""),
            (self.campo_serie, item["numero_serie"] or ""),
            (self.campo_manutencao, vencimentos.iso_para_br(item["data_ultima_manutencao"])),
            (self.campo_valor, f"{item['valor_unitario']:.2f}".replace(".", ",")),
        )
        for campo, texto in textos:
            campo.delete(0, "end")
            campo.insert(0, texto)
        self.valor_sugerido = ""  # o valor veio do item, não de uma sugestão
        self.dica.configure(text="Item de volta nos campos: corrija e clique em Adicionar.")
        self._atualizar_itens()

    def _remover_item(self):
        selecao = self.tabela_itens.selection()
        if not selecao:
            self._aviso("Selecione um equipamento na lista.")
            return
        del self.itens[int(selecao[0])]
        self._atualizar_itens()

    def _atualizar_itens(self):
        for linha in self.tabela_itens.get_children():
            self.tabela_itens.delete(linha)
        total = 0.0
        for posicao, item in enumerate(self.itens):
            total += item["valor_unitario"]
            self.tabela_itens.insert(
                "", "end", iid=str(posicao),
                values=(
                    NOMES_SERVICO.get(item["tipo_servico"], item["tipo_servico"]),
                    _texto_equipamento(item["tipo"], item["descricao"], item["capacidade"]),
                    item["numero_serie"],
                    vencimentos.iso_para_br(item["data_ultima_manutencao"]),
                    financeiro.formatar_moeda(item["valor_unitario"]),
                ),
            )
        self.total.configure(text=f"Total: {financeiro.formatar_moeda(round(total, 2))}")

    # ---------- Salvar ----------
    def _salvar(self):
        cliente_id = self._cliente_escolhido()
        if cliente_id is None:
            self._aviso("Escolha o cliente na lista.")
            return
        data_iso = vencimentos.br_para_iso(self.campo_data.get().strip())
        if data_iso is None:
            self._aviso("A data da OS é inválida. Use o formato dd/mm/aaaa.")
            return
        if date.fromisoformat(data_iso) > date.today():
            self._aviso("A data da OS não pode estar no futuro.")
            return
        if not self.itens:
            self._aviso("Adicione pelo menos um equipamento à OS.")
            return

        observacao = self.campo_obs.get().strip() or None
        try:
            if self.id_os is None:
                os_id = ordem_servico.criar(cliente_id, data_iso, observacao, self.itens)
            else:
                ordem_servico.atualizar(self.id_os, data_iso, observacao, self.itens)
                os_id = self.id_os
        except ValueError as erro:
            self._aviso(str(erro))
            return
        self.fechar()
        self.ao_concluir(os_id)


class TelaOrdens(ctk.CTkFrame):
    """Pedidos (OS) agrupados por cliente: cliente > OS > equipamentos."""

    def __init__(self, master):
        super().__init__(master)
        self.janela = None
        self._montar_cabecalho()
        self._montar_acoes()
        self._montar_arvore()
        self.carregar_lista()
        self.after(900, self._preparar_janela)  # monta a janela escondida, para abrir já pronta

    def atualizar(self):
        """Chamada pelo menu sempre que a tela é aberta."""
        self.carregar_lista()

    def _montar_cabecalho(self):
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=15, pady=(15, 0))
        ctk.CTkLabel(topo, text="Pedidos (Ordens de Serviço)", font=("Arial", 20, "bold")).pack(
            side="left"
        )
        ctk.CTkButton(topo, text="+ Nova OS", command=self._nova).pack(side="right")
        self.resumo = ctk.CTkLabel(self, text="", text_color="gray", anchor="w")
        self.resumo.pack(anchor="w", padx=20, pady=(4, 0))
        self.busca = ctk.CTkEntry(
            self, placeholder_text="Buscar por cliente, nº da OS ou nº de série..."
        )
        self.busca.pack(fill="x", padx=15, pady=(8, 5))
        self.busca.bind("<KeyRelease>", lambda evento: self.carregar_lista())

    def _montar_acoes(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(side="bottom", fill="x", padx=15, pady=(0, 15))
        ctk.CTkButton(
            barra, text="Expandir tudo", fg_color="gray",
            command=lambda: self._definir_abertos(True),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            barra, text="Recolher tudo", fg_color="gray",
            command=lambda: self._definir_abertos(False),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            barra, text="Editar OS selecionada", command=self._editar,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            barra, text="Excluir OS selecionada", fg_color="#b33a3a",
            hover_color="#8f2d2d", command=self._excluir,
        ).pack(side="left")

    def _montar_arvore(self):
        quadro = ctk.CTkFrame(self)
        quadro.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        colunas = {
            "data": ("Data", 120, "center"),
            "itens": ("Itens", 80, "center"),
            "total": ("Total", 130, "e"),
            "pagamento": ("Pagamento", 140, "center"),
        }
        self.arvore = ttk.Treeview(
            quadro, columns=list(colunas), show="tree headings", selectmode="browse"
        )
        self.arvore.heading("#0", text="Cliente / OS / Equipamento")
        self.arvore.column("#0", width=440, minwidth=200)
        for chave, (texto, largura, ancora) in colunas.items():
            self.arvore.heading(chave, text=texto)
            self.arvore.column(chave, width=largura, minwidth=60, anchor=ancora)
        barra = ttk.Scrollbar(quadro, orient="vertical", command=self.arvore.yview)
        self.arvore.configure(yscrollcommand=barra.set)
        self.arvore.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

    def carregar_lista(self):
        busca = _normalizar(self.busca.get().strip())
        etiquetas = {"Pago": "pago", "Pendente": "pendente", "Atrasado": "atrasado"}
        itens_por_os = {}
        for linha in ordem_servico.todos_os_itens():
            itens_por_os.setdefault(linha[0], []).append(linha)

        for no in self.arvore.get_children():
            self.arvore.delete(no)

        grupos = {}  # cliente_id -> {"nome": ..., "ordens": [...]}
        for (os_id, cliente_id, nome, data, _, total,
             pagamento_id, vencimento, pago) in ordem_servico.listar():
            itens = itens_por_os.get(os_id, [])
            if busca:
                texto = " ".join(
                    [nome, f"os {os_id} os {os_id:04d}"]
                    + [f"{i[3]} {i[5] or ''}" for i in itens]
                )
                if busca not in _normalizar(texto):
                    continue
            situacao = (
                financeiro.status_pagamento(vencimento, pago) if pagamento_id else "Sem pagamento"
            )
            grupo = grupos.setdefault(cliente_id, {"nome": nome, "ordens": []})
            grupo["ordens"].append((os_id, data, itens, round(total, 2), situacao))

        quantidade_os = 0
        total_geral = 0.0
        for cliente_id, grupo in grupos.items():
            ordens = grupo["ordens"]
            total_cliente = round(sum(o[3] for o in ordens), 2)
            total_geral += total_cliente
            quantidade_os += len(ordens)
            no_cliente = self.arvore.insert(
                "", "end", iid=f"c{cliente_id}", open=True,
                text=f"{grupo['nome']}  ({len(ordens)} OS)",
                values=(
                    "", sum(len(o[2]) for o in ordens),
                    financeiro.formatar_moeda(total_cliente), "",
                ),
            )
            for os_id, data, itens, total, situacao in ordens:
                etiqueta = etiquetas.get(situacao)
                no_os = self.arvore.insert(
                    no_cliente, "end", iid=f"o{os_id}", open=False,
                    text=f"OS {os_id:04d}", tags=(etiqueta,) if etiqueta else (),
                    values=(
                        vencimentos.iso_para_br(data), len(itens),
                        financeiro.formatar_moeda(total), situacao,
                    ),
                )
                for (_, tipo_servico, tipo, descricao, capacidade, serie,
                     manutencao, valor) in itens:
                    texto_item = (
                        f"{NOMES_SERVICO.get(tipo_servico, tipo_servico)}: "
                        f"{_texto_equipamento(tipo, descricao, capacidade)}"
                    )
                    if serie:
                        texto_item += f" [{serie}]"
                    self.arvore.insert(
                        no_os, "end", text=texto_item,
                        values=(
                            vencimentos.iso_para_br(manutencao), "",
                            financeiro.formatar_moeda(valor), "",
                        ),
                    )

        if grupos:
            plural = "s" if len(grupos) != 1 else ""
            self.resumo.configure(
                text=f"{quantidade_os} OS de {len(grupos)} cliente{plural}  ·  "
                     f"{financeiro.formatar_moeda(round(total_geral, 2))}"
            )
        elif busca:
            self.resumo.configure(text="Nenhuma OS encontrada com essa busca.")
        else:
            self.resumo.configure(text="Nenhuma OS cadastrada. Clique em + Nova OS.")

    def _definir_abertos(self, aberto):
        for no_cliente in self.arvore.get_children():
            self.arvore.item(no_cliente, open=aberto)
            for no_os in self.arvore.get_children(no_cliente):
                self.arvore.item(no_os, open=aberto)

    def _janela_os(self):
        """A janela de OS é montada uma vez (escondida) e reaproveitada nas aberturas seguintes."""
        if self.janela is None or not self.janela.winfo_exists():
            self.janela = JanelaOS(self)
        return self.janela

    def _preparar_janela(self):
        if self.winfo_exists():
            self._janela_os()

    def _nova(self):
        janela = self._janela_os()
        if not janela.winfo_viewable():
            janela.abrir(self._os_criada)

    def _os_criada(self, os_id):
        self.carregar_lista()
        no = f"o{os_id}"
        if self.arvore.exists(no):
            self.arvore.item(self.arvore.parent(no), open=True)
            self.arvore.item(no, open=True)
            self.arvore.selection_set(no)
            self.arvore.see(no)
        messagebox.showinfo(
            "OS criada",
            f"OS {os_id:04d} criada. Os equipamentos foram cadastrados ou atualizados, "
            "e já aparecem em Equipamentos e em Vencimentos.",
        )

    def _editar(self):
        selecao = self.arvore.selection()
        if not selecao or not selecao[0].startswith("o"):
            messagebox.showwarning(
                "Atenção", "Selecione uma OS (a linha que começa com “OS”) para editar."
            )
            return
        os_id = int(selecao[0][1:])
        if ordem_servico.tem_pagamento(os_id):
            messagebox.showwarning(
                "Atenção",
                "Esta OS já tem pagamento registrado. Para alterá-la, exclua o pagamento "
                "primeiro (em Pagamentos): a OS volta a ficar livre para editar.",
            )
            return
        janela = self._janela_os()
        if not janela.winfo_viewable():
            janela.abrir(self._os_editada, os_id)

    def _os_editada(self, os_id):
        self.carregar_lista()
        no = f"o{os_id}"
        if self.arvore.exists(no):
            self.arvore.item(self.arvore.parent(no), open=True)
            self.arvore.item(no, open=True)
            self.arvore.selection_set(no)
            self.arvore.see(no)
        messagebox.showinfo(
            "OS atualizada",
            f"OS {os_id:04d} atualizada. Os equipamentos que ela cadastrou foram acertados "
            "em Equipamentos e em Vencimentos.",
        )

    def _excluir(self):
        selecao = self.arvore.selection()
        if not selecao or not selecao[0].startswith("o"):
            messagebox.showwarning(
                "Atenção", "Selecione uma OS (a linha que começa com “OS”) para excluir."
            )
            return
        os_id = int(selecao[0][1:])
        pergunta = (
            f"Excluir a OS {os_id:04d}?\n\nOs equipamentos que ela cadastrou e que não são "
            "usados em outro pedido também serão removidos de Equipamentos."
        )
        if messagebox.askyesno("Confirmar", pergunta):
            try:
                ordem_servico.excluir(os_id)
            except ValueError as erro:
                messagebox.showwarning("Atenção", str(erro))
                return
            self.carregar_lista()