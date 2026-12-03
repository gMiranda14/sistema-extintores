import calendar
import csv
from datetime import date, timedelta

from regras import financeiro


def periodo_este_mes(hoje=None):
    hoje = hoje or date.today()
    ultimo_dia = calendar.monthrange(hoje.year, hoje.month)[1]
    return date(hoje.year, hoje.month, 1), date(hoje.year, hoje.month, ultimo_dia)


def periodo_mes_anterior(hoje=None):
    hoje = hoje or date.today()
    ultimo_dia = date(hoje.year, hoje.month, 1) - timedelta(days=1)
    return date(ultimo_dia.year, ultimo_dia.month, 1), ultimo_dia


def periodo_este_ano(hoje=None):
    hoje = hoje or date.today()
    return date(hoje.year, 1, 1), date(hoje.year, 12, 31)


def resumir_faturamento(pagamentos, hoje=None):
    """Recebe as linhas de modelos.relatorio.pagamentos_do_periodo.

    Devolve (faturado, em_aberto, em_atraso, quantidade_de_atrasados)."""
    faturado = em_aberto = em_atraso = 0.0
    atrasados = 0
    for _, _, _, vencimento, pago, total in pagamentos:
        total = round(total, 2)
        faturado += total
        situacao = financeiro.status_pagamento(vencimento, pago, hoje)
        if situacao != "Pago":
            em_aberto += total
            if situacao == "Atrasado":
                em_atraso += total
                atrasados += 1
    return round(faturado, 2), round(em_aberto, 2), round(em_atraso, 2), atrasados


def situacao_da_os(pagamento_id, vencimento, pago, hoje=None):
    """Sem pagamento, Pendente, Atrasado ou Pago, para a OS de um relatório."""
    if not pagamento_id:
        return "Sem pagamento"
    return financeiro.status_pagamento(vencimento, pago, hoje)


def valor_csv(valor):
    """Número no formato que o Excel brasileiro entende: 1234,50."""
    return f"{valor:.2f}".replace(".", ",")


def _celula_segura(valor):
    # Texto que começa com = + - @ pode ser lido como fórmula pelo Excel
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valor
    return valor


def escrever_csv(caminho, blocos):
    """Grava um CSV pronto para abrir no Excel (UTF-8 com BOM, separador ponto e vírgula).

    blocos = lista de (título, cabeçalho, linhas); cada bloco é separado por uma linha vazia."""
    with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        for titulo, cabecalho, linhas in blocos:
            escritor.writerow([_celula_segura(titulo)])
            escritor.writerow([_celula_segura(c) for c in cabecalho])
            for linha in linhas:
                escritor.writerow([_celula_segura(c) for c in linha])
            escritor.writerow([])
