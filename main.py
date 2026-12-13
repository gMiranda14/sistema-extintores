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
TEXTO_MENU = ("#1a1a1a", "#DCE4EE")  # (modo claro, modo escuro)
HOVER_MENU = ("#cfe0f3", "#2d4f6e")
ICONE = Path(__file__).parent / "assets" / "logo.ico"

ORDEM_DAS_TELAS = [
    "Vencimentos", "Clientes", "Pedidos (OS)", "Equipamentos", "Pagamentos", "Relatórios", "Backup",
]
# Telas que não dependem só do banco (olham pastas e cópias de segurança): sempre recarregam
SEMPRE_ATUALIZAR = {"Backup"}

# No Windows, segura o desenho da janela durante a troca de tela e solta tudo de uma vez, para
# a tela nova não aparecer sendo pintada aos pedaços. Se algo ficar estranho, mude para False.
TRAVAR_REPINTURA = True
# Ao mudar o tamanho da janela (maximizar, arrastar a borda), a área das telas fica escondida
# até a janela parar de mudar: assim o desenho é refeito uma vez só, em vez de a cada passo.
# Valor em milissegundos. Com 0, essa função fica desligada.
ESPERA_REDIMENSIONAR = 150

# Faz a barra de tarefas mostrar o ícone do sistema, e não o do Python
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("sistema.extintores.app")
except Exception:
    pass


@contextmanager
def _sem_repintar(janela):
    """Enquanto o bloco roda, o Windows não desenha a janela; ao terminar, desenha tudo junto."""
    travou = False
    if TRAVAR_REPINTURA and sys.platform == "win32":
        try:
            travou = bool(ctypes.windll.user32.LockWindowUpdate(janela.winfo_id()))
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
        self.withdraw()  # a janela principal só aparece depois do login
        self.title("Sistema de Extintores")
        self.geometry("1150x720")
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)
        if ICONE.exists():
            self.after(250, lambda: self.iconbitmap(str(ICONE)))
        self.usuario = None
        self.interface_pronta = False
        self.tela_cheia = False
        self.telas = {}
        self.assinaturas = {}  # como estava o banco quando cada tela foi carregada
        self.atual = None  # nome da tela que está aparecendo
        self.destacado = None  # botão do menu que está em destaque
        self._tamanho = None  # último tamanho da janela, para saber se ela só mudou de lugar
        self._espera_tamanho = None
        self.bind("<Configure>", self._ao_mudar_tamanho, add="+")  # "+" preserva o do CustomTkinter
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
            self.state("zoomed")  # Windows
        except Exception:
            try:
                self.attributes("-zoomed", True)  # Linux
            except Exception:
                pass

    def _alternar_tela_cheia(self, evento=None):
        """F11: alterna entre janela maximizada e tela cheia de verdade."""
        self.tela_cheia = not self.tela_cheia
        self.attributes("-fullscreen", self.tela_cheia)
        if not self.tela_cheia:
            self._maximizar()
        return "break"

    def _sair_da_tela_cheia(self, evento=None):
        if self.tela_cheia:
            self._alternar_tela_cheia()

    def _ao_mudar_tamanho(self, evento):
        """Enquanto a janela muda de tamanho, esconde a área das telas; quando para, mostra."""
        if ESPERA_REDIMENSIONAR <= 0 or evento.widget is not self:
            return  # desligado, ou o evento é de algum componente de dentro da janela
        tamanho = (evento.width, evento.height)
        if tamanho == self._tamanho:
            return  # a janela só foi arrastada para outro lugar
        self._tamanho = tamanho
        if not self.interface_pronta:
            return
        primeira_vez = self._espera_tamanho is None
        if not primeira_vez:
            self.after_cancel(self._espera_tamanho)
        # agenda a volta antes de esconder: a área nunca fica escondida sem ter hora para voltar
        self._espera_tamanho = self.after(ESPERA_REDIMENSIONAR, self._fim_do_redimensionamento)
        if primeira_vez:
            self.area.grid_remove()

    def _fim_do_redimensionamento(self):
        self._espera_tamanho = None
        self.area.grid()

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

        # parte de baixo do menu: usuário, alterar senha e bloquear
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

        # As telas só são montadas quando precisam: a primeira aparece logo, e as outras
        # são preparadas em segundo plano, uma de cada vez, enquanto você já usa o sistema.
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
        self.after(500, self._pre_carregar)

    def _obter_tela(self, nome):
        """Devolve a tela, montando-a se for a primeira vez.

        As telas ficam empilhadas no mesmo lugar; a que aparece é a que está por cima."""
        if nome not in self.telas:
            tela = self.fabricas[nome]()
            tela.grid(row=0, column=0, sticky="nsew")
            tela.lower()  # nasce por baixo: a tela que você está vendo continua à frente
            tela.update_idletasks()  # calcula o layout agora, com a tela por baixo
            self.telas[nome] = tela
            estilo.aplicar_estilo_tabelas(self)
        return self.telas[nome]

    def _pre_carregar(self):
        """Monta, uma por vez, as telas que ainda não foram abertas."""
        for nome in ORDEM_DAS_TELAS:
            if nome not in self.telas:
                self._obter_tela(nome)
                self.after(150, self._pre_carregar)
                return

    def _recarregar_tela(self, evento=None):
        """F5: obriga a tela atual a ler tudo de novo."""
        if self.atual:
            self.assinaturas.pop(self.atual, None)
            self.mostrar(self.atual)
        return "break"

    def _marcar_menu(self, nome):
        """Destaca o botão da tela atual. Só mexe nos dois botões que mudam."""
        if self.destacado == nome:
            return
        if self.destacado in self.botoes:
            self.botoes[self.destacado].configure(fg_color="transparent", text_color=TEXTO_MENU)
        self.botoes[nome].configure(fg_color=COR_ATIVA, text_color="white")
        self.destacado = nome

    def mostrar(self, nome):
        self.atual = nome
        tela = self._obter_tela(nome)
        # Só lê tudo de novo se o banco mudou desde a última vez (ou se o dia virou)
        estado = assinatura()
        if nome in SEMPRE_ATUALIZAR or self.assinaturas.get(nome) != estado:
            if hasattr(tela, "atualizar"):
                tela.atualizar()
            self.assinaturas[nome] = estado
        # A troca em si acontece de uma vez só, sem a tela nova ser desenhada aos pedaços
        with _sem_repintar(self):
            self._marcar_menu(nome)
            tela.tkraise()
            self.update_idletasks()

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
    estilo.usar_barras_modernas()  # antes de criar as telas
    Aplicativo().mainloop()


if __name__ == "__main__":
    principal()