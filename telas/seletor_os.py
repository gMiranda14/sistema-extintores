import customtkinter as ctk
from modelos import ordem_servico
from regras import financeiro, vencimentos


class SeletorOS(ctk.CTkFrame):
    """Escolha do pedido (OS) do cliente, para trazer os itens dele para o pagamento."""

    def __init__(self, master, ao_importar, ao_desfazer):
        super().__init__(master, fg_color="transparent")
        self.ao_importar = ao_importar
        self.ao_desfazer = ao_desfazer
        self.opcoes = {}
        self.columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text="Pedido (OS) do cliente - opcional", anchor="w").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        self.campo = ctk.CTkComboBox(self, values=[], state="readonly")
        self.campo.set("")
        self.campo.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        self.botao = ctk.CTkButton(
            self, text="Importar itens da OS", width=170, command=self._importar
        )
        self.botao.grid(row=1, column=1, padx=(8, 0), pady=(2, 0))
        self.botao_desfazer = ctk.CTkButton(
            self, text="Desfazer", width=100, fg_color="gray", command=self.ao_desfazer
        )
        self.aviso = ctk.CTkLabel(self, text="", text_color="gray", anchor="w")
        self.aviso.grid(row=2, column=0, columnspan=3, sticky="w", pady=(2, 0))
        self.recarregar(None)

    def recarregar(self, cliente_id):
        """Lista as OS do cliente que ainda não têm pagamento."""
        self.opcoes = {}
        self.botao_desfazer.grid_remove()
        self.campo.configure(state="readonly")
        self.botao.configure(state="normal")
        if cliente_id is not None:
            for os_id, data, quantidade, total in ordem_servico.livres_do_cliente(cliente_id):
                rotulo = (
                    f"OS {os_id:04d} - {vencimentos.iso_para_br(data)} - "
                    f"{quantidade} item(ns) - {financeiro.formatar_moeda(total)}"
                )
                self.opcoes[rotulo] = os_id
        self.campo.configure(values=list(self.opcoes))
        self.campo.set("")
        if cliente_id is None:
            self.aviso.configure(text="Escolha o cliente para ver os pedidos dele.")
        elif not self.opcoes:
            self.aviso.configure(text="Este cliente não tem pedido (OS) sem pagamento.")
        else:
            self.aviso.configure(text="Escolha um pedido para trazer os equipamentos e os valores.")

    def _importar(self):
        os_id = self.opcoes.get(self.campo.get())
        if os_id is None:
            self.aviso.configure(text="Escolha um pedido na lista antes de importar.")
            return
        self.ao_importar(os_id)

    def mostrar_vinculo(self, os_id):
        """Depois de importar: trava a escolha e oferece o botão Desfazer."""
        self.campo.configure(state="disabled")
        self.botao.configure(state="disabled")
        self.botao_desfazer.grid(row=1, column=2, padx=(8, 0), pady=(2, 0))
        self.aviso.configure(
            text=f"Itens importados da OS {os_id:04d}. "
                 "Você ainda pode remover itens ou acrescentar outros."
        )

    def somente_leitura(self, os_id):
        """Na edição de um pagamento já salvo, o pedido não pode ser trocado."""
        self.campo.configure(state="disabled")
        self.botao.configure(state="disabled")
        self.botao_desfazer.grid_remove()
        self.aviso.configure(
            text=f"Pagamento ligado à OS {os_id:04d}." if os_id else "Pagamento sem pedido (OS)."
        )