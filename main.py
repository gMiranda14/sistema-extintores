import ctypes
import sys
from contextlib import contextmanager
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk
from banco.conexao import assinatura, criar_tabelas
from regras import backup, preferencias
from telas import estilo
from telas.tela_backup import TelaBackup
from telas.tela_clientes import TelaClientes
from telas.tela_equipamentos import TelaEquipamentos
from telas.tela_login import JanelaAlterarSenha, JanelaLogin
from telas.tela_os import TelaOrdens
from telas.tela_pagamentos import TelaPagamentos
from telas.tela_relatorios import TelaRelatorios
from telas.tela_vencimentos import TelaVencimentos

COR_ATIVA = "#1f6aa5"
TEXTO_MENU = ("#1a1a1a", "#DCE4EE")
HOVER_MENU = ("#cfe0f3", "#2d4f6e")
ICONE = Path(__file__).parent / "assets" / "logo.ico"

ORDEM_DAS_TELAS = [
    "Vencimentos", "Clientes", "Pedidos (OS)", "Equipamentos", "Pagamentos", "Relatórios", "Backup",
]
SEMPRE_ATUALIZAR = {"Backup"}

TRAVAR_REPINTURA = True
ESPERA_REDIMENSIONAR = 120

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("sistema.extintores.app")
except Exception:
    pass


@contextmanager
def _sem_repintar(widget):
    """Congela o desenho apenas do widget alvo (ex: self.area) durante a troca."""
    travou = False
    if TRAVAR_REPINTURA and sys.platform == "win32":
        try:
            travou = bool(ctypes.windll.user32.LockWindowUpdate(widget.winfo_id()))
        except Exception:
            travou = False
    try:
        yield
    finally:
        if travou:
            try:
                ctypes.windll.user32.LockWindowUpdate(0)
            except Exception:
                pass


class Aplicativo(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        self.title("Sistema de Extintores")
        self.geometry("1150x720")
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)
        if ICONE.exists():
            self.after(250, lambda: self.iconbitmap(str(ICONE)))

        self.usuario = None
        self.interface_pronta = False
        self.tela_cheia = False
        self.telas = {}
        self.assinaturas = {}
        self.atual = None
        self.visivel = None
        self.destacado = None
        self._tamanho = None
        self._espera_tamanho = None
        self._redimensionando = False

        self.bind("<Configure>", self._ao_mudar_tamanho, add="+")
        self.bind("<F5>", self._recarregar_tela)
        self.bind("<F11>", self._alternar_tela_cheia)
        self.bind("<Escape>", self._sair_da_tela_cheia)
        self.after(100, self._pedir_login)

    # ---------- Acesso ----------
    def _pedir_login(self):
        self.withdraw()
        JanelaLogin(self, ao_entrar=self._entrou, ao_cancelar=self._ao_fechar)

    def _entrou(self, usuario):
        self.usuario = usuario
        if not self.interface_pronta:
            self._montar_interface()
            self.interface_pronta = True
        self.rotulo_usuario.configure(text=f"Usuário: {usuario['nome']}")
        self.mostrar("Vencimentos")
        self.deiconify()
        if not self.tela_cheia:
            self._maximizar()
            self.after(150, self._maximizar)
        self.lift()
        self.focus_force()

    # ---------- Tamanho da janela ----------
    def _maximizar(self):
        try:
            self.state("zoomed")
        except Exception:
            try:
                self.attributes("-zoomed", True)
            except Exception:
                pass

    def _alternar_tela_cheia(self, evento=None):
        self.tela_cheia = not self.tela_cheia
        self.attributes("-fullscreen", self.tela_cheia)
        if not self.tela_cheia:
            self._maximizar()
        return "break"

    def _sair_da_tela_cheia(self, evento=None):
        if self.tela_cheia:
            self._alternar_tela_cheia()

    def _ao_mudar_tamanho(self, evento):
        """Esconde a área de conteúdo APENAS enquanto a borda da janela está sendo arrastada."""
        if ESPERA_REDIMENSIONAR <= 0 or evento.widget is not self:
            return
        tamanho = (evento.width, evento.height)
        if tamanho == self._tamanho:
            return
        self._tamanho = tamanho
        if self.visivel is None:
            return

        if not self._redimensionando:
            self._redimensionando = True
            self.area.grid_remove()

        if self._espera_tamanho is not None:
            self.after_cancel(self._espera_tamanho)
        self._espera_tamanho = self.after(ESPERA_REDIMENSIONAR, self._fim_do_redimensionamento)

    def _fim_do_redimensionamento(self):
        self._espera_tamanho = None
        self._redimensionando = False
        if self.visivel is not None:
            with _sem_repintar(self.area):
                self.area.grid()
                self.update_idletasks()

    def _bloquear(self):
        self._pedir_login()

    def _alterar_senha(self):
        JanelaAlterarSenha(self, self.usuario["nome"])

    # ---------- Interface ----------
    def _montar_interface(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        menu = ctk.CTkFrame(self, width=180, corner_radius=0)
        menu.grid(row=0, column=0, sticky="ns")
        ctk.CTkLabel(menu, text="Extintores", font=("Arial", 20, "bold")).pack(
            padx=20, pady=(20, 25)
        )

        ctk.CTkButton(
            menu, text="Bloquear", width=150, fg_color="gray", command=self._bloquear
        ).pack(side="bottom", padx=15, pady=(4, 15))
        ctk.CTkButton(
            menu, text="Alterar senha", width=150, fg_color="transparent",
            text_color=TEXTO_MENU, border_width=1, command=self._alterar_senha,
        ).pack(side="bottom", padx=15, pady=4)
        self.rotulo_usuario = ctk.CTkLabel(menu, text="", text_color="gray")
        self.rotulo_usuario.pack(side="bottom", pady=(0, 6))

        self.area = ctk.CTkFrame(self, fg_color="transparent")
        self.area.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.area.columnconfigure(0, weight=1)
        self.area.rowconfigure(0, weight=1)

        self.fabricas = {
            "Vencimentos": lambda: TelaVencimentos(self.area),
            "Clientes": lambda: TelaClientes(self.area),
            "Pedidos (OS)": lambda: TelaOrdens(self.area),
            "Equipamentos": lambda: TelaEquipamentos(self.area),
            "Pagamentos": lambda: TelaPagamentos(self.area),
            "Relatórios": lambda: TelaRelatorios(self.area, lambda: self.usuario["nome"]),
            "Backup": lambda: TelaBackup(self.area),
        }
        self.botoes = {}
        for nome in ORDEM_DAS_TELAS:
            botao = ctk.CTkButton(
                menu, text=nome, anchor="w", width=150,
                fg_color="transparent", hover_color=HOVER_MENU, text_color=TEXTO_MENU,
                command=lambda n=nome: self.mostrar(n),
            )
            botao.pack(padx=15, pady=4)
            self.botoes[nome] = botao

        # Começa o pré-carregamento silencioso após a tela inicial estabilizar
        self.after(300, self._pre_carregar)

    def _obter_tela(self, nome):
        """Monta a tela uma única vez e a mantém pronta na pilha de camadas (sem grid_remove)."""
        if nome not in self.telas:
            tela = self.fabricas[nome]()
            tela.grid(row=0, column=0, sticky="nsew")
            tela.lower()
            self.telas[nome] = tela
            estilo.aplicar_estilo_tabelas(self)
            tela.update_idletasks()
        return self.telas[nome]

    def _pre_carregar(self):
        """Pré-carrega uma tela por vez em segundo plano sem travar o usuário."""
        for nome in ORDEM_DAS_TELAS:
            if nome not in self.telas:
                self._obter_tela(nome)
                # Pré-popula os dados das telas em segundo plano para a primeira abertura ser instantânea
                tela = self.telas[nome]
                if hasattr(tela, "atualizar"):
                    tela.atualizar()
                    self.assinaturas[nome] = assinatura()
                self.after(120, self._pre_carregar)
                return

    def _recarregar_tela(self, evento=None):
        if self.atual:
            self.assinaturas.pop(self.atual, None)
            self.mostrar(self.atual)
        return "break"

    def _marcar_menu(self, nome):
        if self.destacado == nome:
            return
        if self.destacado in self.botoes:
            self.botoes[self.destacado].configure(fg_color="transparent", text_color=TEXTO_MENU)
        self.botoes[nome].configure(fg_color=COR_ATIVA, text_color="white")
        self.destacado = nome

    def _atualizar_se_necessario(self, nome, tela):
        """Executa a leitura do banco logo após a troca visual estar concluída."""
        if self.atual != nome:
            return  # usuário já clicou em outra aba
        estado = assinatura()
        if nome in SEMPRE_ATUALIZAR or self.assinaturas.get(nome) != estado:
            if hasattr(tela, "atualizar"):
                tela.atualizar()
            self.assinaturas[nome] = estado

    def mostrar(self, nome):
        if self.atual == nome and self.visivel is not None:
            self._atualizar_se_necessario(nome, self.visivel)
            return

        self.atual = nome
        tela = self._obter_tela(nome)

        # 1. Troca visual imediata (0 recálculo de layout, apenas troca de camada Z)
        with _sem_repintar(self.area):
            self._marcar_menu(nome)
            tela.tkraise()
            self.visivel = tela

        # 2. Atualiza dados do banco no próximo ciclo do loop, sem travar o feedback do clique
        self.after(10, lambda: self._atualizar_se_necessario(nome, tela))

    def _ao_fechar(self):
        try:
            erro = backup.backup_automatico()
        except Exception as falha:
            erro = str(falha)
        if erro:
            messagebox.showwarning(
                "Backup automático",
                f"Não foi possível fazer o backup automático:\n{erro}\n\n"
                "O programa será fechado mesmo assim.",
            )
        self.destroy()


def principal():
    criar_tabelas()
    estilo.definir_modo(preferencias.obter("modo", "escuro"), salvar=False)
    estilo.usar_barras_modernas()
    Aplicativo().mainloop()


if __name__ == "__main__":
    principal()