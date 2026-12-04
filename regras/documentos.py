"""Monta o conteúdo dos relatórios e o desenha em PDF ou em texto (para a visualização).

Cada relatório é uma lista de elementos simples (tuplas). O mesmo conteúdo serve para o
PDF e para a janela de visualização, então os dois sempre mostram a mesma coisa."""
from regras import financeiro, pdf, vencimentos

NOMES_SERVICO = {
    "manutencao": "Manutenção",
    "teste_mangueira": "Teste de mangueira",
    "venda_extintor": "Venda de extintor",
    "venda_mangueira": "Venda de mangueira",
}
NOMES_TIPO = {"extintor": "Extintor", "mangueira": "Mangueira"}

COLUNAS_ITENS = ["Serviço", "Equipamento", "Nº de série", "Últ. manutenção", "Valor"]
PESOS_ITENS = [2.4, 5, 2, 2.4, 2]
ALINHAMENTOS_ITENS = ["e", "e", "e", "c", "d"]


def moeda(valor):
    return financeiro.formatar_moeda(round(valor, 2))


def nome_servico(chave):
    return NOMES_SERVICO.get(chave, chave)


def texto_equipamento(tipo, descricao, capacidade):
    partes = [p for p in (descricao, capacidade) if p]
    texto = NOMES_TIPO.get(tipo, tipo)
    if partes:
        texto += " - " + " ".join(partes)
    return texto


def _cabecalho(empresa):
    nome = (empresa.get("nome") or "").strip() or "Sistema de Extintores"
    linhas = []
    if (empresa.get("cnpj") or "").strip():
        linhas.append(f"CNPJ: {empresa['cnpj'].strip()}")
    contato = " - ".join(p.strip() for p in (empresa.get("telefone") or "", empresa.get("endereco") or "") if p.strip())
    if contato:
        linhas.append(contato)
    return ("empresa", nome, linhas)


def _carimbo(emissor, agora):
    return ("emissao", f"Emitido por {emissor} em {agora:%d/%m/%Y} às {agora:%H:%M:%S}")


def _ou_traco(valor):
    return (valor or "").strip() or "-"

def _texto_equipamentos(cliente):
    """Ex.: 'Equipamentos: 3 (2 extintores e 1 mangueira)'."""
    extintores, mangueiras = cliente["extintores"], cliente["mangueiras"]
    total = extintores + mangueiras
    if total == 0:
        return "Equipamentos: 0"
    partes = []
    if extintores:
        partes.append(f"{extintores} extintor" + ("es" if extintores != 1 else ""))
    if mangueiras:
        partes.append(f"{mangueiras} mangueira" + ("s" if mangueiras != 1 else ""))
    return f"Equipamentos: {total} ({' e '.join(partes)})"


def documento_cliente(empresa, emissor, agora, cliente, inicio_iso, fim_iso, ordens):
    """ordens = lista de dicionários: id, data, observacao, situacao, itens, total.

    Cada item = (tipo_servico, tipo, descricao, capacidade, numero_serie, ultima_manutencao, valor)."""
    total_geral = round(sum(o["total"] for o in ordens), 2)
    equipamentos = sum(len(o["itens"]) for o in ordens)
    elementos = [
        _cabecalho(empresa),
        ("titulo", "RELATÓRIO DE PEDIDOS (OS) POR CLIENTE"),
        ("caixas", [
            ("Dados do Cliente", [
                f"Nome: {cliente['nome']}",
                f"CPF/CNPJ: {_ou_traco(cliente['cpf_cnpj'])}",
                f"Contato: {_ou_traco(cliente['telefone'])}",
                f"Endereço: {_ou_traco(cliente['endereco'])}",
                f"E-mail: {_ou_traco(cliente['email'])}",
                _texto_equipamentos(cliente),
            ]),
            ("Período do relatório", [
                f"De: {vencimentos.iso_para_br(inicio_iso)}",
                f"Até: {vencimentos.iso_para_br(fim_iso)}",
                f"Pedidos (OS): {len(ordens)}",
                f"Equipamentos atendidos: {equipamentos}",
                f"Valor total: {moeda(total_geral)}",
            ]),
        ]),
        ("texto", f"Total de Ordens de Serviço: {len(ordens)}", True),
    ]
    if not ordens:
        elementos.append(("texto", "Este cliente não tem pedido (OS) no período.", False))
    for ordem in ordens:
        linhas = []
        if (ordem["observacao"] or "").strip():
            linhas.append(f"Descrição: {ordem['observacao'].strip()}")
        linhas.append(f"Status do pagamento: {ordem['situacao']}")
        tabela = [
            [nome_servico(tipo_servico), texto_equipamento(tipo, descricao, capacidade),
             serie or "", vencimentos.iso_para_br(manutencao), moeda(valor)]
            for tipo_servico, tipo, descricao, capacidade, serie, manutencao, valor in ordem["itens"]
        ]
        elementos.append((
            "bloco", f"{vencimentos.iso_para_br(ordem['data'])} - OS nº {ordem['id']:04d}", linhas,
            COLUNAS_ITENS, tabela, PESOS_ITENS, ALINHAMENTOS_ITENS,
            f"Valor da OS: {moeda(ordem['total'])}",
        ))
    if ordens:
        elementos.append(("total", f"Somatório total: {moeda(total_geral)}"))
    elementos.append(_carimbo(emissor, agora))
    return elementos


def documento_equipamento(empresa, emissor, agora, cliente, equipamento, historico):
    """historico = lista de (data_iso, origem, tipo_servico, situacao_do_pagamento, valor)."""
    total = round(sum(h[4] for h in historico), 2)
    elementos = [
        _cabecalho(empresa),
        ("titulo", "RELATÓRIO DE SERVIÇOS POR EQUIPAMENTO"),
        ("caixas", [
            ("Dados do Cliente", [
                f"Nome: {cliente['nome']}",
                f"CPF/CNPJ: {_ou_traco(cliente['cpf_cnpj'])}",
                f"Contato: {_ou_traco(cliente['telefone'])}",
                f"Endereço: {_ou_traco(cliente['endereco'])}",
            ]),
            ("Dados do Equipamento", [
                f"Tipo: {NOMES_TIPO.get(equipamento['tipo'], equipamento['tipo'])}",
                f"Descrição: {_ou_traco(equipamento['descricao'])}",
                f"Capacidade: {_ou_traco(equipamento['capacidade'])}",
                f"Nº de série: {_ou_traco(equipamento['numero_serie'])}",
                f"Última manutenção: {vencimentos.iso_para_br(equipamento['referencia_iso']) or '-'}",
                f"Vencimento: {vencimentos.iso_para_br(equipamento['vencimento_iso']) or '-'} ({equipamento['situacao']})",
            ]),
        ]),
        ("texto", f"Total de serviços registrados: {len(historico)}", True),
    ]
    if historico:
        elementos.append(("tabela",
            ["Data", "Origem", "Serviço", "Pagamento", "Valor"],
            [[vencimentos.iso_para_br(data), origem, nome_servico(tipo_servico), situacao, moeda(valor)]
             for data, origem, tipo_servico, situacao, valor in historico],
            [2, 2.6, 3.4, 2.4, 2], ["c", "e", "e", "c", "d"]))
        elementos.append(("total", f"Somatório total: {moeda(total)}"))
    else:
        elementos.append(("texto", "Nenhum serviço registrado para este equipamento em pedidos (OS) ou pagamentos.", False))
    elementos.append(_carimbo(emissor, agora))
    return elementos


def documento_lista(empresa, emissor, agora, titulo, subtitulos, colunas, linhas, pesos,
                    alinhamentos, resumos, extras=()):
    """Relatório de uma lista inteira (a que está na tela).

    extras = tabelas a mais, como (subtítulo, colunas, linhas, pesos, alinhamentos)."""
    elementos = [_cabecalho(empresa), ("titulo", titulo.upper())]
    for linha in subtitulos:
        elementos.append(("texto", linha, False))
    elementos.append(("espaco", 4))
    if linhas:
        elementos.append(("tabela", colunas, linhas, pesos, alinhamentos))
    else:
        elementos.append(("texto", "Nenhum registro encontrado.", False))
    for resumo in resumos:
        elementos.append(("total", resumo))
    for subtitulo, colunas_extra, linhas_extra, pesos_extra, alinhamentos_extra in extras:
        if linhas_extra:
            elementos.append(("subtitulo", subtitulo))
            elementos.append(("tabela", colunas_extra, linhas_extra, pesos_extra, alinhamentos_extra))
    elementos.append(_carimbo(emissor, agora))
    return elementos


# ---------- PDF ----------
def gravar_pdf(elementos, caminho, titulo):
    escritor = pdf.Escritor(titulo)
    for elemento in elementos:
        _desenhar(escritor, elemento)
    escritor.gravar(caminho)


def _desenhar(e, elemento):
    tipo = elemento[0]
    if tipo == "empresa":
        _, nome, linhas = elemento
        e.paragrafo(nome, 16, True)
        for linha in linhas:
            e.paragrafo(linha, 9, cor=pdf.CINZA_TEXTO)
        e.divisoria()
    elif tipo == "titulo":
        e.espaco(8)
        e.paragrafo(elemento[1], 13, True)
        e.espaco(6)
    elif tipo == "subtitulo":
        e.espaco(10)
        e.paragrafo(elemento[1], 11, True)
        e.espaco(3)
    elif tipo == "texto":
        e.paragrafo(elemento[1], 10, elemento[2])
        e.espaco(2)
    elif tipo == "caixas":
        e.caixas(elemento[1])
        e.espaco(10)
    elif tipo == "bloco":
        _, titulo, linhas, colunas, tabela, pesos, alinhamentos, total = elemento
        estimada = (10.5 + 9.5 * len(linhas) + 4) * 1.35 + (len(tabela) + 1) * 19 + 34
        if e.espaco_restante() < estimada <= e.altura_util():
            e.nova_pagina()
        e.espaco(8)
        e.paragrafo(titulo, 10.5, True)
        for linha in linhas:
            e.paragrafo(linha, 9.5)
        e.espaco(3)
        e.tabela(colunas, tabela, pesos, alinhamentos)
        e.espaco(3)
        e.paragrafo(total, 10, True, alinhamento="d")
    elif tipo == "tabela":
        _, colunas, linhas, pesos, alinhamentos = elemento
        e.tabela(colunas, linhas, pesos, alinhamentos)
        e.espaco(4)
    elif tipo == "total":
        e.espaco(4)
        e.paragrafo(elemento[1], 11, True, alinhamento="d")
    elif tipo == "espaco":
        e.espaco(elemento[1])
    elif tipo == "emissao":
        e.espaco(16)
        e.paragrafo(elemento[1], 8.5, cor=pdf.CINZA_TEXTO)


# ---------- Texto (janela de visualização) ----------
def para_texto(elementos, largura=100):
    saida = []
    for elemento in elementos:
        tipo = elemento[0]
        if tipo == "empresa":
            saida.append(elemento[1].upper())
            saida.extend(elemento[2])
            saida.append("=" * largura)
        elif tipo == "titulo":
            saida += ["", elemento[1], ""]
        elif tipo == "subtitulo":
            saida += ["", elemento[1], "-" * len(elemento[1])]
        elif tipo == "texto":
            saida.append(elemento[1])
        elif tipo == "caixas":
            for titulo, linhas in elemento[1]:
                saida.append(titulo + ":")
                saida.extend("  " + linha for linha in linhas)
                saida.append("")
        elif tipo == "bloco":
            _, titulo, linhas, colunas, tabela, pesos, alinhamentos, total = elemento
            saida += ["", titulo] + linhas
            saida.extend(_tabela_em_texto(colunas, tabela, pesos, alinhamentos, largura))
            saida.append(total.rjust(largura))
        elif tipo == "tabela":
            saida.extend(_tabela_em_texto(*elemento[1:], largura))
        elif tipo == "total":
            saida.append(elemento[1].rjust(largura))
        elif tipo == "emissao":
            saida += ["", elemento[1]]
    return "\n".join(saida)


def _tabela_em_texto(colunas, linhas, pesos, alinhamentos, largura):
    total = float(sum(pesos))
    larguras = [max(4, int((largura - 3 * (len(pesos) - 1)) * p / total)) for p in pesos]

    def formatar(celulas):
        partes = []
        for celula, tamanho, alinhamento in zip(celulas, larguras, alinhamentos):
            texto = str(celula)
            if len(texto) > tamanho:
                texto = texto[: tamanho - 1] + "…"
            if alinhamento == "d":
                partes.append(texto.rjust(tamanho))
            elif alinhamento == "c":
                partes.append(texto.center(tamanho))
            else:
                partes.append(texto.ljust(tamanho))
        return " | ".join(partes)

    saida = [formatar(colunas), "-+-".join("-" * t for t in larguras)]
    saida.extend(formatar(linha) for linha in linhas)
    return saida