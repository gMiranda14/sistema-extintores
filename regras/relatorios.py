import calendar
import unicodedata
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
    for _, _, _, _, vencimento, pago, total in pagamentos:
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


def normalizar(texto):
    """Minúsculas e sem acento, para a busca não depender disso."""
    decomposto = unicodedata.normalize("NFD", str(texto))
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn").lower()


def nome_de_arquivo(texto):
    """Transforma um texto em algo seguro para nome de arquivo."""
    limpo = "".join(c if c.isalnum() else "-" for c in normalizar(texto))
    while "--" in limpo:
        limpo = limpo.replace("--", "-")
    return limpo.strip("-") or "relatorio"