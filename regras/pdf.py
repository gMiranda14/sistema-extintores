"""Gerador de PDF simples, sem bibliotecas externas.

Usa as fontes padrão do PDF (Helvetica), que todo leitor de PDF já tem: o arquivo fica
pequeno e abre em qualquer lugar. O texto é gravado em Windows-1252 (os acentos do português)."""
from datetime import datetime

LARGURA = 595.28  # página A4, em pontos
ALTURA = 841.89
MARGEM_X = 42.0
MARGEM_TOPO = 50.0
MARGEM_BASE = 58.0
LARGURA_UTIL = LARGURA - 2 * MARGEM_X

PRETO = (0, 0, 0)
CINZA_TEXTO = (0.38, 0.38, 0.38)
CINZA_LINHA = (0.80, 0.80, 0.80)
CINZA_FUNDO = (0.93, 0.93, 0.93)

# Largura de cada caractere (de 32 a 255, em milésimos do tamanho da letra)
_LARGURAS_REGULAR = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584, 761,
    556, 556, 222, 556, 333, 1000, 556, 556, 333, 1000, 667, 333, 1000, 556, 611, 556,
    556, 222, 222, 333, 333, 350, 556, 1000, 333, 1000, 500, 333, 944, 556, 500, 667,
    278, 333, 556, 556, 556, 556, 260, 556, 333, 737, 370, 556, 584, 333, 737, 333,
    400, 584, 333, 333, 333, 556, 537, 278, 333, 333, 365, 556, 834, 834, 834, 611,
    667, 667, 667, 667, 667, 667, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278,
    722, 722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611,
    556, 556, 556, 556, 556, 556, 889, 500, 556, 556, 556, 556, 278, 278, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 584, 611, 556, 556, 556, 556, 500, 556, 500,
)

_LARGURAS_NEGRITO = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
    975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
    333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
    611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584, 761,
    556, 556, 278, 556, 500, 1000, 556, 556, 333, 1000, 667, 333, 1000, 556, 611, 556,
    556, 278, 278, 500, 500, 350, 556, 1000, 333, 1000, 556, 333, 944, 556, 500, 667,
    278, 333, 556, 556, 556, 556, 280, 556, 333, 737, 370, 556, 584, 333, 737, 333,
    400, 584, 333, 333, 333, 611, 556, 278, 333, 333, 365, 556, 834, 834, 834, 611,
    722, 722, 722, 722, 722, 722, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278,
    722, 722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611,
    556, 556, 556, 556, 556, 556, 889, 556, 556, 556, 556, 556, 278, 278, 278, 278,
    611, 611, 611, 611, 611, 611, 611, 584, 611, 611, 611, 611, 611, 556, 611, 556,
)


def _codigo(caractere):
    try:
        return caractere.encode("cp1252")[0]
    except UnicodeEncodeError:
        return 63  # "?"


def largura_texto(texto, tamanho, negrito=False):
    """Largura que o texto ocupa na página, em pontos."""
    tabela = _LARGURAS_NEGRITO if negrito else _LARGURAS_REGULAR
    total = 0
    for caractere in str(texto):
        codigo = _codigo(caractere)
        if codigo >= 32:
            total += tabela[codigo - 32]
    return total * tamanho / 1000.0


def quebrar_texto(texto, largura, tamanho, negrito=False):
    """Divide o texto em linhas que cabem na largura. Palavras longas demais são cortadas."""
    linhas = []
    for paragrafo in str(texto).split("\n"):
        atual = ""
        for palavra in paragrafo.split(" "):
            candidato = palavra if not atual else atual + " " + palavra
            if largura_texto(candidato, tamanho, negrito) <= largura:
                atual = candidato
                continue
            if atual:
                linhas.append(atual)
                atual = ""
            while largura_texto(palavra, tamanho, negrito) > largura and len(palavra) > 1:
                corte = len(palavra) - 1
                while corte > 1 and largura_texto(palavra[:corte], tamanho, negrito) > largura:
                    corte -= 1
                linhas.append(palavra[:corte])
                palavra = palavra[corte:]
            atual = palavra
        linhas.append(atual)
    return linhas


def _cor(cor, preencher):
    r, g, b = cor
    return f"{r:.3f} {g:.3f} {b:.3f} {'rg' if preencher else 'RG'}"


def _escapar(texto):
    limpo = "".join(c if c >= " " else " " for c in str(texto))
    return limpo.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class Escritor:
    """Monta as páginas, de cima para baixo, e grava o arquivo PDF."""

    def __init__(self, titulo=""):
        self.titulo = titulo
        self.paginas = []
        self.nova_pagina()

    # ---------- Páginas ----------
    def nova_pagina(self):
        self.operacoes = []
        self.paginas.append(self.operacoes)
        self.y = ALTURA - MARGEM_TOPO  # topo livre da próxima linha

    def espaco_restante(self):
        return self.y - MARGEM_BASE

    def garantir(self, altura):
        """Abre uma página nova se a altura pedida não couber no que sobrou."""
        if altura > self.espaco_restante():
            self.nova_pagina()
            return True
        return False

    @staticmethod
    def altura_util():
        return ALTURA - MARGEM_TOPO - MARGEM_BASE

    # ---------- Desenho básico ----------
    def texto(self, x, y, texto, tamanho=10, negrito=False, cor=PRETO):
        fonte = "F2" if negrito else "F1"
        self.operacoes.append(
            f"BT {_cor(cor, True)} /{fonte} {tamanho} Tf {x:.2f} {y:.2f} Td ({_escapar(texto)}) Tj ET"
        )

    def linha(self, x1, y1, x2, y2, cor=CINZA_LINHA, espessura=0.6):
        self.operacoes.append(f"{_cor(cor, False)} {espessura} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def retangulo(self, x, y, largura, altura, preenchimento=None, borda=None, espessura=0.6):
        partes = []
        if preenchimento:
            partes.append(_cor(preenchimento, True))
        if borda:
            partes.append(_cor(borda, False))
            partes.append(f"{espessura} w")
        modo = "B" if preenchimento and borda else ("f" if preenchimento else "S")
        partes.append(f"{x:.2f} {y:.2f} {largura:.2f} {altura:.2f} re {modo}")
        self.operacoes.append(" ".join(partes))

    # ---------- Blocos ----------
    def espaco(self, pontos):
        self.y -= pontos

    def paragrafo(self, texto, tamanho=10, negrito=False, cor=PRETO, alinhamento="e", entrelinha=1.35):
        altura_linha = tamanho * entrelinha
        for linha in quebrar_texto(texto, LARGURA_UTIL, tamanho, negrito):
            self.garantir(altura_linha)
            largura = largura_texto(linha, tamanho, negrito)
            if alinhamento == "d":
                x = MARGEM_X + LARGURA_UTIL - largura
            elif alinhamento == "c":
                x = MARGEM_X + (LARGURA_UTIL - largura) / 2
            else:
                x = MARGEM_X
            self.texto(x, self.y - tamanho * 0.92, linha, tamanho, negrito, cor)
            self.y -= altura_linha

    def divisoria(self, cor=CINZA_LINHA):
        self.garantir(6)
        self.linha(MARGEM_X, self.y - 3, MARGEM_X + LARGURA_UTIL, self.y - 3, cor)
        self.y -= 6

    def caixas(self, definicoes, tamanho=9.5):
        """Caixas lado a lado, cada uma com um título e linhas de texto."""
        quantidade = len(definicoes)
        folga = 12
        largura_caixa = (LARGURA_UTIL - folga * (quantidade - 1)) / quantidade
        margem = 8
        entrelinha = tamanho * 1.4
        conteudos = []
        for titulo, linhas in definicoes:
            todas = []
            for texto, negrito in [(titulo, True)] + [(l, False) for l in linhas]:
                for parte in quebrar_texto(texto, largura_caixa - 2 * margem, tamanho, negrito):
                    todas.append((parte, negrito))
            conteudos.append(todas)
        altura = max(len(c) for c in conteudos) * entrelinha + 2 * margem
        self.garantir(altura)
        topo = self.y
        for posicao, todas in enumerate(conteudos):
            x = MARGEM_X + posicao * (largura_caixa + folga)
            self.retangulo(x, topo - altura, largura_caixa, altura, borda=CINZA_LINHA)
            for k, (parte, negrito) in enumerate(todas):
                self.texto(x + margem, topo - margem - tamanho * 0.92 - k * entrelinha, parte, tamanho, negrito)
        self.y = topo - altura

    def tabela(self, colunas, linhas, pesos, alinhamentos=None, tamanho=9):
        """Tabela com cabeçalho cinza que se repete em cada página.

        pesos = largura relativa de cada coluna; alinhamentos = 'e', 'c' ou 'd' por coluna."""
        total = float(sum(pesos))
        larguras = [LARGURA_UTIL * p / total for p in pesos]
        alinhamentos = alinhamentos or ["e"] * len(colunas)
        margem = 4
        entrelinha = tamanho * 1.25

        def altura_da(celulas, negrito):
            quantidade = max(
                len(quebrar_texto(c, larguras[i] - 2 * margem, tamanho, negrito))
                for i, c in enumerate(celulas)
            )
            return quantidade * entrelinha + 2 * margem

        def desenhar(celulas, negrito=False, fundo=None):
            altura = altura_da(celulas, negrito)
            topo = self.y
            if fundo:
                self.retangulo(MARGEM_X, topo - altura, LARGURA_UTIL, altura, preenchimento=fundo)
            x = MARGEM_X
            for i, celula in enumerate(celulas):
                for k, parte in enumerate(quebrar_texto(celula, larguras[i] - 2 * margem, tamanho, negrito)):
                    largura = largura_texto(parte, tamanho, negrito)
                    if alinhamentos[i] == "d":
                        posicao = x + larguras[i] - margem - largura
                    elif alinhamentos[i] == "c":
                        posicao = x + (larguras[i] - largura) / 2
                    else:
                        posicao = x + margem
                    self.texto(posicao, topo - margem - tamanho * 0.92 - k * entrelinha, parte, tamanho, negrito)
                x += larguras[i]
            self.y = topo - altura
            self.linha(MARGEM_X, self.y, MARGEM_X + LARGURA_UTIL, self.y)

        primeira = altura_da(linhas[0], False) if linhas else 0
        self.garantir(altura_da(colunas, True) + primeira)
        desenhar(colunas, True, CINZA_FUNDO)
        for linha in linhas:
            if altura_da(linha, False) > self.espaco_restante():
                self.nova_pagina()
                desenhar(colunas, True, CINZA_FUNDO)
            desenhar(linha)

    # ---------- Gravação ----------
    def gravar(self, caminho):
        total = len(self.paginas)
        for numero, operacoes in enumerate(self.paginas, 1):
            rodape = f"Página {numero} de {total}"
            x = (LARGURA - largura_texto(rodape, 8)) / 2
            operacoes.append(
                f"BT {_cor(CINZA_TEXTO, True)} /F1 8 Tf {x:.2f} 30.00 Td ({_escapar(rodape)}) Tj ET"
            )

        saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        posicoes = {}

        def objeto(numero, corpo):
            posicoes[numero] = len(saida)
            saida.extend(f"{numero} 0 obj\n".encode("ascii"))
            saida.extend(corpo)
            saida.extend(b"\nendobj\n")

        primeira_pagina = 6
        numeros_paginas = [primeira_pagina + 2 * i for i in range(total)]
        objeto(1, b"<< /Type /Catalog /Pages 2 0 R >>")
        objeto(2, ("<< /Type /Pages /Kids [" + " ".join(f"{n} 0 R" for n in numeros_paginas)
                   + f"] /Count {total} >>").encode("ascii"))
        objeto(3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        objeto(4, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        titulo = _escapar(self.titulo).encode("latin-1", "replace")
        data = datetime.now().strftime("D:%Y%m%d%H%M%S")
        objeto(5, b"<< /Title (" + titulo + b") /Producer (Sistema de Extintores) /CreationDate ("
               + data.encode("ascii") + b") >>")
        for numero, operacoes in zip(numeros_paginas, self.paginas):
            conteudo = "\n".join(operacoes).encode("cp1252", "replace")
            objeto(numero, (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {LARGURA} {ALTURA}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {numero + 1} 0 R >>"
            ).encode("ascii"))
            objeto(numero + 1, f"<< /Length {len(conteudo)} >>\nstream\n".encode("ascii")
                   + conteudo + b"\nendstream")

        quantidade = 5 + 2 * total
        inicio_xref = len(saida)
        saida.extend(f"xref\n0 {quantidade + 1}\n".encode("ascii"))
        saida.extend(b"0000000000 65535 f \n")
        for numero in range(1, quantidade + 1):
            saida.extend(f"{posicoes[numero]:010d} 00000 n \n".encode("ascii"))
        saida.extend(
            f"trailer\n<< /Size {quantidade + 1} /Root 1 0 R /Info 5 0 R >>\n"
            f"startxref\n{inicio_xref}\n%%EOF\n".encode("ascii")
        )
        with open(caminho, "wb") as arquivo:
            arquivo.write(saida)